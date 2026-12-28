#!/usr/bin/env python3
"""Find recent Hindi/India YouTube videos gaining views quickly.

Uses the repository's existing YouTube OAuth refresh-token secrets. Search
results are trend leads, not guarantees of virality and not factual sources.
"""
import json
import math
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://www.googleapis.com/youtube/v3"
TOKEN_URL = "https://oauth2.googleapis.com/token"
OUT = Path("trend-inbox")
WINDOW_HOURS = int(os.getenv("TREND_WINDOW_HOURS", "72"))
PER_QUERY = int(os.getenv("TREND_RESULTS_PER_QUERY", "20"))
QUERIES = [
    "science facts hindi shorts",
    "space facts hindi shorts",
    "amazing facts hindi shorts",
    "technology facts hindi shorts",
    "history facts hindi shorts",
]


def request_json(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def access_token():
    required = ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError("Missing existing YouTube OAuth secrets: " + ", ".join(missing))
    body = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode()
    result = request_json(TOKEN_URL, body, {"Content-Type": "application/x-www-form-urlencoded"})
    if not result.get("access_token"):
        raise RuntimeError("Google did not return an access token")
    return result["access_token"]


def api_get(path, token, params):
    url = API + path + "?" + urllib.parse.urlencode(params)
    return request_json(url, headers={"Authorization": "Bearer " + token})


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    token = access_token()
    now = datetime.now(timezone.utc)
    after = (now - timedelta(hours=WINDOW_HOURS)).isoformat(timespec="seconds").replace("+00:00", "Z")
    found = {}
    for query in QUERIES:
        try:
            page = api_get("/search", token, {
                "part": "snippet", "type": "video", "q": query,
                "publishedAfter": after, "order": "date", "regionCode": "IN",
                "relevanceLanguage": "hi", "videoDuration": "short",
                "maxResults": min(PER_QUERY, 50),
            })
            for item in page.get("items", []):
                vid = item.get("id", {}).get("videoId")
                if not vid:
                    continue
                entry = found.setdefault(vid, {
                    "video_id": vid,
                    "title": item.get("snippet", {}).get("title", ""),
                    "channel_title": item.get("snippet", {}).get("channelTitle", ""),
                    "published_at": item.get("snippet", {}).get("publishedAt", ""),
                    "matched_queries": [],
                    "video_url": "https://www.youtube.com/watch?v=" + vid,
                })
                entry["matched_queries"].append(query)
        except Exception as exc:
            print("Search query failed:", query, type(exc).__name__, str(exc)[:250])

    ids = list(found)
    for offset in range(0, len(ids), 50):
        chunk = ids[offset:offset + 50]
        if not chunk:
            continue
        stats = api_get("/videos", token, {"part": "statistics,contentDetails", "id": ",".join(chunk)})
        for item in stats.get("items", []):
            row = found[item["id"]]
            s = item.get("statistics", {})
            views = int(s.get("viewCount", 0) or 0)
            likes = int(s.get("likeCount", 0) or 0)
            comments = int(s.get("commentCount", 0) or 0)
            try:
                published = datetime.fromisoformat(row["published_at"].replace("Z", "+00:00"))
                age_hours = max((now - published).total_seconds() / 3600, 0.5)
            except Exception:
                age_hours = WINDOW_HOURS
            vph = views / age_hours
            engagement = (likes + comments) / max(views, 1)
            row.update({
                "views": views, "likes": likes, "comments": comments,
                "age_hours": round(age_hours, 2),
                "views_per_hour_estimate": round(vph, 1),
                "engagement_rate_estimate": round(engagement, 5),
                "duration": item.get("contentDetails", {}).get("duration", ""),
                "trend_score": round(math.log1p(vph) * 10 + min(engagement * 100, 10), 2),
                "signal_note": "Recent-video discovery signal only; not a prediction of future virality.",
            })

    ranked = sorted(found.values(), key=lambda x: (x.get("trend_score", 0), x.get("views_per_hour_estimate", 0)), reverse=True)
    stamp = now.strftime("%Y-%m-%d")
    payload = {
        "generated_at": now.isoformat(),
        "window_hours": WINDOW_HOURS,
        "region": "IN",
        "language_hint": "hi",
        "query_count": len(QUERIES),
        "video_count": len(ranked),
        "ranking_method": "Estimated views/hour plus a capped likes-and-comments per view signal; not a guaranteed viral predictor.",
        "videos": ranked[:50],
    }
    (OUT / (stamp + ".json")).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Fact.xGalaxy — YouTube trend leads",
        "",
        f"- Scanned: {now.isoformat()}",
        f"- Region/language: India / Hindi search hint",
        f"- Recent window: {WINDOW_HOURS} hours",
        f"- Unique videos: {len(ranked)}",
        "",
        "These are discovery candidates, not guaranteed viral picks. View velocity is an estimate from lifetime views divided by video age. YouTube search does not identify Shorts perfectly; short-duration results may include regular videos.",
        "",
        "| Rank | Video | Views | Est. views/hour | Engagement | Score |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for i, row in enumerate(ranked[:30], 1):
        title = row.get("title", "").replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {i} | [{title}]({row['video_url']}) — {row.get('channel_title','')} | {row.get('views',0):,} | {row.get('views_per_hour_estimate',0):,} | {row.get('engagement_rate_estimate',0):.2%} | {row.get('trend_score',0):.2f} |")
    lines += ["", "## Next step", "", "Use the topics as inspiration only. Research the underlying claims with reliable primary sources, then write an original script. Do not copy another creator's footage, script, or distinctive presentation."]
    (OUT / "latest-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved {len(ranked)} YouTube trend leads to {OUT}/{stamp}.json")
    print(f"Top candidates report: {OUT}/latest-report.md")
    if not ranked:
        print("No matching videos found in the selected window.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("YouTube trend scan unavailable:", type(exc).__name__, str(exc)[:500])
        sys.exit(0)
