#!/usr/bin/env python3
"""Fetch @himart.official media via the Instagram Graph API and merge into feed.json.

Runs in GitHub Actions. The access token comes from the IG_ACCESS_TOKEN
repository secret. Preserves curated titles and updates generated titles from Instagram captions. Exits non-zero on API failure so the run is visible.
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
DEFAULT_TITLE = "롯데하이마트 경주점 인스타그램 게시물"
DEFAULT_SUMMARY = "새 게시물 — 자세한 내용은 원본 인스타그램 게시물에서 확인하세요."


def caption_title(caption):
    if not isinstance(caption, str):
        return DEFAULT_TITLE
    for raw_line in caption.splitlines():
        line = " ".join(raw_line.split())
        meaningful = any(
            ch.isalnum()
            for word in line.split()
            if not word.startswith(("#", "@", "http://", "https://"))
            for ch in word
        )
        if meaningful:
            return line if len(line) <= 100 else line[:99].rstrip() + "…"
    return DEFAULT_TITLE


def publication_date(timestamp):
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return ""
        return parsed.astimezone(KST).strftime("%Y-%m-%d %H:%M:%S")
    except (AttributeError, TypeError, ValueError):
        return ""


def merge_posts(items, existing):
    merged = {}
    for it in items:
        pid = str(it.get("id") or "")
        if not pid or pid in merged:
            continue
        saved = existing.get(pid)
        if saved and saved.get("title_source") != "caption" and saved.get("title") not in (None, "", DEFAULT_TITLE):
            merged[pid] = saved
            continue
        title = caption_title(it.get("caption"))
        media_type = (it.get("media_type") or "").lower()
        merged[pid] = {
            **(saved or {}),
            "post_id": pid,
            "date": publication_date(it.get("timestamp")) or (saved or {}).get("date", ""),
            "media_type": "video" if media_type == "video" else "image",
            "title": title,
            "title_source": "caption",
            "summary": DEFAULT_SUMMARY if title == DEFAULT_TITLE else "",
            "thumbnail_url": it.get("thumbnail_url") or it.get("media_url") or (saved or {}).get("thumbnail_url", ""),
            "post_url": it.get("permalink") or (saved or {}).get("post_url", ""),
            "likes": (saved or {}).get("likes", 0),
            "comments": (saved or {}).get("comments", 0),
        }
    return sorted(merged.values(), key=lambda x: x.get("date", ""), reverse=True)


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
    merged = merge_posts(items, existing)
    feed = {
        "account": ACCOUNT,
        "updated_at": datetime.now(KST).isoformat(timespec="milliseconds"),
        "source": "GitHub Actions: Instagram Graph API",
        "note": "Generated titles use the first meaningful caption line. Thumbnail URLs may expire.",
        "posts": merged,
    }
    with open(FEED, "w", encoding="utf-8") as f:
        json.dump(feed, f, ensure_ascii=False, indent=2)
    print(f"TOTAL_POSTS={len(merged)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
