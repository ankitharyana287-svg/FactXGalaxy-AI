#!/usr/bin/env python3
"""Discover fast-rising India/Hindi short-form YouTube videos for topic inspiration.

YouTube's API does not expose a definitive Shorts flag. This script searches
Shorts-oriented queries and keeps videos up to 180 seconds as short-form
candidates; the report clearly labels them as candidates, not verified Shorts.
"""
import json
import math
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://www.googleapis.com/youtube/v3"
TOKEN_URL = "https://oauth2.googleapis.com/token"
OUT = Path("trend-inbox")
WINDOW_HOURS = int(os.getenv("TREND_WINDOW_HOURS", "72"))
PER_QUERY = int(os.getenv("TREND_RESULTS_PER_QUERY", "25"))
MAX_DURATION_SECONDS = int(os.getenv("TREND_MAX_DURATION_SECONDS", "180"))
EXCLUDED_TITLE_TERMS = {
    "grenade", "bomb", "explosive", "explosives", "gun", "firearm", "weapon",
    "weapons", "knife", "knives", "shooting", "attack", "massacre", "terror",
    "terrorist", "detonator", "ammunition", "ammo"
}
QUERIES = [
    "viral facts shorts hindi",
    "amazing science facts shorts",
    "AI tools tutorial shorts hindi",
    "new AI technology shorts",
    "interesting technology facts shorts",
    "space facts shorts hindi",
    "tech hacks shorts India",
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


def duration_seconds(value):
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not match:
        return 0
    hours, minutes, seconds = (int(x or 0) for x in match.groups())
    return hours * 3600 + minutes * 60 + seconds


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
                    "video_url": "https://www.youtube.com/shorts/" + vid,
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
            seconds = duration_seconds(item.get("contentDetails", {}).get("duration", ""))
            if seconds > MAX_DURATION_SECONDS:
                row["excluded_reason"] = "longer_than_short_form_limit"
                continue
            try:
                published = datetime.fromisoformat(row["published_at"].replace("Z", "+00:00"))
                age_hours = max((now - published).total_seconds() / 3600, 0.5)
            except Exception:
                age_hours = WINDOW_HOURS
            vph = views / age_hours
            engagement = (likes + comments) / max(views, 1)
            row.update({
                "views": views, "likes": likes, "comments": comments,
                "duration_seconds": seconds,
                "age_hours": round(age_hours, 2),
                "views_per_hour_estimate": round(vph, 1),
                "engagement_rate_estimate": round(engagement, 5),
                "trend_score": round(math.log1p(vph) * 10 + min(engagement * 100, 10), 2),
                "signal_note": "Momentum estimate from public lifetime views and video age; not a verified viral ranking.",
            })

    safe_candidates = []
    excluded = 0
    for row in found.values():
        title_words = set(re.findall(r"[a-z]+", row.get("title", "").lower()))
        if title_words & EXCLUDED_TITLE_TERMS:
            excluded += 1
            continue
        if "views" in row:
            safe_candidates.append(row)
    ranked = sorted(
        safe_candidates,
        key=lambda x: (x.get("trend_score", 0), x.get("views_per_hour_estimate", 0)),
        reverse=True,
    )
    stamp = now.strftime("%Y-%m-%d")
    payload = {
        "generated_at": now.isoformat(),
        "window_hours": WINDOW_HOURS,
        "region": "IN",
        "language_hint": "Hindi/India search relevance",
        "query_count": len(QUERIES),
        "candidate_count": len(ranked),
        "excluded_safety_count": excluded,
        "max_duration_seconds": MAX_DURATION_SECONDS,
        "ranking_method": "Estimated views/hour plus capped likes-and-comments per view; not a guarantee of virality.",
        "shorts_detection_note": "YouTube Data API has no definitive Shorts flag. These are Shorts-oriented search results up to the configured duration and may include ordinary short videos.",
        "videos": ranked[:50],
    }
    (OUT / (stamp + ".json")).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Fact.xGalaxy — Viral Shorts Finder",
        "",
        f"- Scanned: {now.isoformat()}",
        "- Region: India | Search focus: Hindi/Hinglish Facts, AI Tools, Science and Tech",
        f"- Recent upload window: {WINDOW_HOURS} hours",
        f"- Maximum candidate duration: {MAX_DURATION_SECONDS} seconds",
        f"- Short-form candidates: {len(ranked)}",
        f"- Excluded safety-sensitive candidates: {excluded}",
        "",
        "Ranked by estimated views/hour plus a capped engagement signal. This is a discovery shortlist, not a guaranteed viral ranking. YouTube's API does not expose a definitive Shorts flag, so some ordinary short videos may appear.",
        "",
        "| Rank | Short-form candidate | Views | Est. views/hour | Engagement | Score |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for i, row in enumerate(ranked[:30], 1):
        title = row.get("title", "").replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {i} | [{title}]({row['video_url']}) — {row.get('channel_title','')} | {row.get('views',0):,} | {row.get('views_per_hour_estimate',0):,} | {row.get('engagement_rate_estimate',0):.2%} | {row.get('trend_score',0):.2f} |")
    lines += [
        "", "## How the factory uses these results", "",
        "Use winning topics and hook patterns as inspiration only. Write an original script, independently verify factual claims with reliable sources, and do not copy another creator's script, footage, voice, or distinctive presentation.",
        "",
    ]
    (OUT / "latest-report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Saved {len(ranked)} short-form trend candidates to {OUT}/{stamp}.json")
    print(f"Top candidates report: {OUT}/latest-report.md")
    if not ranked:
        print("No matching short-form candidates found in the selected window.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Viral Shorts scan unavailable:", type(exc).__name__, str(exc)[:500])
        sys.exit(0)
