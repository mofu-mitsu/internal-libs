# -*- coding: utf-8 -*-
"""Bluesky ワンショット投稿スクリプト。

GitHub Actions の workflow_dispatch から手動実行して、1回だけ投稿する。
文面を差し替える場合は、下の POST_MESSAGE 定数を書き換えるか、
環境変数 POST_MESSAGE に文面を渡す（環境変数が優先）。
投稿方法（facets / OGP embed）は test_post.py を踏襲。
"""
import os
import re
import unicodedata
from pathlib import Path

import requests
from atproto import Client
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(".") / ".env")

HANDLE = os.getenv("HANDLE")
APP_PASSWORD = os.getenv("APP_PASSWORD")

# ★ 文面はここを差し替える（環境変数 POST_MESSAGE があればそちらが優先）
POST_MESSAGE = """みりん、Instagramはじめちゃった…♡🐈‍⬛🎀

黒猫みりんてゃの日常とか、かわいい写真を置いていく場所だよ🥹💕

フォローして会いに来てくれたら嬉しいな♡

https://www.instagram.com/mirin_chuu

#みりんてゃ #Instagram"""


def generate_embed_from_url(client, url):
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200:
            return None
        soup = BeautifulSoup(response.text, "html.parser")
        title = soup.find("meta", property="og:title") or soup.find("title")
        description = soup.find("meta", property="og:description")
        image = soup.find("meta", property="og:image")

        title = (
            (title["content"] if title and "content" in title.attrs else title.string)
            if title
            else "もふみつ工房♡"
        )
        description = description["content"] if description else "ふわもこツールで遊んでみて♡"
        image_url = image["content"] if image else None

        thumb_blob = None
        if image_url:
            try:
                img_res = requests.get(image_url, timeout=10)
                if img_res.status_code == 200 and len(img_res.content) < 1000000:
                    thumb_blob = client.com.atproto.repo.upload_blob(img_res.content).blob
            except Exception:
                pass

        external = {"uri": url, "title": title[:300], "description": description[:300]}
        if thumb_blob:
            external["thumb"] = thumb_blob
        return {"$type": "app.bsky.embed.external", "external": external}
    except Exception:
        return None


def generate_facets_from_text(text, hashtags):
    text_bytes = text.encode("utf-8")
    facets = []
    for tag in hashtags:
        tag_bytes = tag.encode("utf-8")
        start = text_bytes.find(tag_bytes)
        if start != -1:
            facets.append(
                {
                    "index": {"byteStart": start, "byteEnd": start + len(tag_bytes)},
                    "features": [
                        {"$type": "app.bsky.richtext.facet#tag", "tag": tag.lstrip("#")}
                    ],
                }
            )
    url_pattern = r"(https?://[^\s]+)"
    for match in re.finditer(url_pattern, text):
        url = match.group(0)
        url_bytes = url.encode("utf-8")
        start = text_bytes.find(url_bytes)
        if start != -1:
            facets.append(
                {
                    "index": {"byteStart": start, "byteEnd": start + len(url_bytes)},
                    "features": [
                        {"$type": "app.bsky.richtext.facet#link", "uri": url}
                    ],
                }
            )
    return facets


def normalize_text(text):
    return unicodedata.normalize("NFKC", text).strip()


def main():
    message = normalize_text(os.getenv("POST_MESSAGE") or POST_MESSAGE)
    client = Client()
    client.login(HANDLE, APP_PASSWORD)

    embed = None
    url_match = re.search(r"(https?://[^\s]+)", message)
    if url_match:
        embed = generate_embed_from_url(client, url_match.group(0))

    hashtags = [word for word in message.split() if word.startswith("#")]
    facets = generate_facets_from_text(message, hashtags)

    client.send_post(text=message, facets=facets if facets else None, embed=embed)
    print("posted")


if __name__ == "__main__":
    main()
