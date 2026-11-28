#!/usr/bin/env python3
"""Collect one subreddit's posts and comments into a clean dataset.json.

Data source: Arctic Shift public archive (no login, no API key):
  https://arctic-shift.photon-reddit.com/api/{posts,comments}/search

Usage:
  python3 collect_reddit.py --subreddit example_sub --start 2026-09-01 --end 2026-11-28 --out ./work
  python3 collect_reddit.py --subreddit X --start 2026-09-01 --end 2026-09-03 --out ./test --max-pages 1

Outputs in --out:
  raw_posts.json      every post in range, including removed ones
  raw_comments.json   every comment in range (AutoModerator dropped)
  dataset.json        visible user posts only, with comments attached, sorted oldest first
  removed_posts.json  removed posts with their removed_by_category (for removal statistics)
  collection_stats.json  collection and exclusion counts

Exclusion rules (edit the constants or pass flags):
  - posts with removed_by_category set  -> removed_posts.json, never coded
  - posts by [deleted] authors           -> dropped
  - moderator-distinguished posts / announcement flair -> official, dropped
  - ads (is_created_from_ads_ui)         -> dropped
  - authors listed in --official-authors -> dropped (see references/coding-guide.md)
"""

import argparse
import collections
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://arctic-shift.photon-reddit.com/api"
PAGE = 100


def fetch(kind, sub, after, before, tries=4):
    # after/before must be integer unix seconds; floats are rejected with HTTP 400
    q = {"subreddit": sub, "after": int(after), "before": int(before), "limit": PAGE, "sort": "asc"}
    url = f"{BASE}/{kind}/search?" + urllib.parse.urlencode(q)
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "community-feedback-analysis/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.load(resp).get("data", [])
        except Exception as exc:  # network hiccup, rate limit, 5xx
            print(f"  retry {attempt + 1}/{tries}: {exc}", file=sys.stderr)
            time.sleep(3 * (attempt + 1))
    raise SystemExit(f"gave up on {url}")


def pull(kind, sub, start, end, max_pages=None):
    out, after, pages = [], start, 0
    while True:
        batch = fetch(kind, sub, after, end)
        if not batch:
            break
        out.extend(batch)
        pages += 1
        newest = max(b["created_utc"] for b in batch)
        print(f"  {kind}: {len(out)} items (page {pages}, newest {newest})", flush=True)
        if len(batch) < PAGE or newest <= after:
            break
        after = newest
        if max_pages and pages >= max_pages:
            print(f"  stopped at --max-pages {max_pages}", flush=True)
            break
        time.sleep(0.7)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--subreddit", required=True)
    ap.add_argument("--start", required=True, help="YYYY-MM-DD, local time")
    ap.add_argument("--end", required=True, help="YYYY-MM-DD, local time (inclusive day)")
    ap.add_argument("--tz-offset", type=float, default=8, help="hours from UTC for local dates, default 8 (Beijing)")
    ap.add_argument("--out", default="./work")
    ap.add_argument("--official-authors", default="", help="comma-separated official/staff usernames")
    ap.add_argument("--announcement-flair", default="Announcement")
    ap.add_argument("--max-pages", type=int, default=None, help="debug: stop after N pages per kind")
    args = ap.parse_args()

    tz = dt.timezone(dt.timedelta(hours=args.tz_offset))
    start = dt.datetime.fromisoformat(args.start).replace(tzinfo=tz).timestamp()
    end = (dt.datetime.fromisoformat(args.end) + dt.timedelta(days=1)).replace(tzinfo=tz).timestamp()
    os.makedirs(args.out, exist_ok=True)

    print(f"collecting r/{args.subreddit} {args.start}..{args.end} (UTC{args.tz_offset:+g})")
    posts = pull("posts", args.subreddit, start, end, args.max_pages)
    comments = pull("comments", args.subreddit, start, end, args.max_pages)
    json.dump(posts, open(os.path.join(args.out, "raw_posts.json"), "w"), ensure_ascii=False)
    json.dump(comments, open(os.path.join(args.out, "raw_comments.json"), "w"), ensure_ascii=False)

    official = {a.strip() for a in args.official_authors.split(",") if a.strip()}
    by_post = collections.defaultdict(list)
    for c in comments:
        body = (c.get("body") or "").strip()
        if not body or body in ("[removed]", "[deleted]") or c.get("author") in ("AutoModerator", None):
            continue
        by_post[c.get("link_id")].append(c)

    stats = {"subreddit": args.subreddit, "window": [args.start, args.end], "raw_posts": len(posts),
             "raw_comments": len(comments)}
    removed, official_posts, visible = [], [], []
    for p in posts:
        if p.get("removed_by_category"):
            removed.append({"id": p["id"], "title": p.get("title"), "author": p.get("author"),
                            "created_utc": p.get("created_utc"),
                            "date": dt.datetime.fromtimestamp(p["created_utc"], tz).strftime("%Y-%m-%d"),
                            "category": p["removed_by_category"]})
            continue
        if p.get("author") in (None, "[deleted]"):
            continue
        if p.get("distinguished") == "moderator" or p.get("link_flair_text") == args.announcement_flair \
                or p.get("author") in official:
            official_posts.append({"id": p["id"], "title": p.get("title"), "author": p.get("author")})
            continue
        if p.get("is_created_from_ads_ui"):
            stats["ads"] = stats.get("ads", 0) + 1
            continue
        visible.append(p)

    out = []
    for p in sorted(visible, key=lambda x: x["created_utc"]):
        cl = sorted(by_post.get("t3_" + p["id"], []), key=lambda c: -(c.get("score") or 0))
        out.append({
            "id": p["id"],
            "title": p.get("title") or "",
            "author": p.get("author"),
            "created_utc": p["created_utc"],
            "created_local": dt.datetime.fromtimestamp(p["created_utc"], tz).strftime("%Y-%m-%dT%H:%M:%S"),
            "date": dt.datetime.fromtimestamp(p["created_utc"], tz).strftime("%Y-%m-%d"),
            "score": p.get("score") or 0,
            "num_comments": p.get("num_comments") or 0,
            "flair": p.get("link_flair_text"),
            "selftext": p.get("selftext") or "",
            "is_self": bool(p.get("is_self")),
            "url": p.get("url"),
            "permalink": "https://www.reddit.com" + (p.get("permalink") or ""),
            "over_18": p.get("over_18"),
            "comments": [{"author": c.get("author"), "score": c.get("score") or 0,
                          "body": (c.get("body") or "").strip(),
                          "is_submitter": bool(c.get("is_submitter"))} for c in cl],
        })

    json.dump(out, open(os.path.join(args.out, "dataset.json"), "w"), ensure_ascii=False)
    json.dump(removed, open(os.path.join(args.out, "removed_posts.json"), "w"), ensure_ascii=False, indent=1)

    stats.update({
        "removed": len(removed),
        "removed_by_category": dict(collections.Counter(r["category"] for r in removed)),
        "official_posts_excluded": len(official_posts),
        "visible_user_posts": len(out),
        "posts_with_comments": sum(1 for p in out if p["comments"]),
        "comments_attached": sum(len(p["comments"]) for p in out),
    })
    json.dump(stats, open(os.path.join(args.out, "collection_stats.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False, indent=1))
    if stats["removed"]:
        rate = stats["removed"] / stats["raw_posts"] * 100
        print(f"removal rate {rate:.1f}% — report it as a statistic only, see references/report-guide.md")


if __name__ == "__main__":
    main()
