#!/usr/bin/env python3
"""Fetch @himart.official media via the Instagram Graph API and merge into feed.json.

Runs in GitHub Actions. The access token comes from the IG_ACCESS_TOKEN
repository secret. Preserves existing curated entries; new posts get a
generic title/summary. Exits non-zero on API failure so the run is visible.
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

USER_ID = "17841415643848902"
ACCOUNT = {
    "username": "himart.official",
    "display_name": "롯데하이마트 경주점",
    "user_fbid": USER_ID,
    "profile_url": "https://www.instagram.com/himart.official/",
}
FEED = "feed.json"
KST = timezone(timedelta(hours=9))


def main():
    token = os.environ.get("IG_ACCESS_TOKEN", "")
    if not token:
        print("IG_ACCESS_TOKEN is not set", file=sys.stderr)
        return 1
    fields = "id,caption,media_type,media_url,thumbnail_url,timestamp,permalink"
    qs = urllib.parse.urlencode(
        {"fields": fields, "limit": 10, "access_token": token}
    )
    url = f"https://graph.facebook.com/v21.0/{USER_ID}/media?{qs}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "error" in data:
        print("Graph API error:", data["error"], file=sys.stderr)
        return 1
    items = data.get("data", [])
    existing = {}
    if os.path.exists(FEED):
        try:
            existing = {
                p["post_id"]: p
                for p in json.load(open(FEED, encoding="utf-8")).get("posts", [])
            }
        except Exception:
            existing = {}
    merged = []
    for it in items:
        pid = str(it.get("id"))
        if pid in existing:
            merged.append(existing[pid])
            continue
        ts = (it.get("timestamp") or "").replace("T", " ").split("+")[0]
        media_type = (it.get("media_type") or "").lower()
        thumb = it.get("thumbnail_url") or it.get("media_url") or ""
        merged.append(
            {
                "post_id": pid,
                "date": ts,
                "media_type": "video" if media_type == "video" else "image",
                "title": "롯데하이마트 경주점 인스타그램 게시물",
                "summary": "새 게시물 — 자세한 내용은 원본 인스타그램 게시물에서 확인하세요.",
                "thumbnail_url": thumb,
                "post_url": it.get("permalink", ""),
                "likes": 0,
                "comments": 0,
            }
        )
    merged.sort(key=lambda x: x.get("date", ""), reverse=True)
    feed = {
        "account": ACCOUNT,
        "updated_at": datetime.now(KST).isoformat(timespec="milliseconds"),
        "source": "GitHub Actions: Instagram Graph API",
        "note": "Summaries only; captions are not reproduced verbatim. Thumbnail URLs are Instagram CDN links and may expire.",
        "posts": merged,
    }
    with open(FEED, "w", encoding="utf-8") as f:
        json.dump(feed, f, ensure_ascii=False, indent=2)
    print(f"TOTAL_POSTS={len(merged)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
