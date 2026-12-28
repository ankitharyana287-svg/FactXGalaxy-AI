#!/usr/bin/env python3
"""Fact.xGalaxy's first-party growth manager: public channel stats + trend-based weekly plan.

This deliberately uses public YouTube video statistics only. CTR, retention and
private comments require YouTube Analytics/API scopes and are not fabricated.
"""
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://www.googleapis.com/youtube/v3"
TOKEN_URL = "https://oauth2.googleapis.com/token"
CHANNEL_ID = os.getenv("FACTXGALAXY_CHANNEL_ID", "UCBaf6aV6yOTuagQ04X4cmGg")
OUT = Path("growth-reports")


def get_json(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {},
                                 method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def token():
    names = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    missing = [name for name in names if not os.getenv(name)]
    if missing:
        raise RuntimeError("Missing YouTube OAuth secrets: " + ", ".join(missing))
    body = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode()
    result = get_json(TOKEN_URL, body, {"Content-Type": "application/x-www-form-urlencoded"})
    if not result.get("access_token"):
        raise RuntimeError("YouTube OAuth did not return an access token")
    return result["access_token"]


def api(path, access, params):
    url = API + path + "?" + urllib.parse.urlencode(params)
    return get_json(url, headers={"Authorization": "Bearer " + access})


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    access = token()
    channel = api("/channels", access, {
        "part": "snippet,contentDetails,statistics", "id": CHANNEL_ID
    }).get("items", [])
    if not channel:
        raise RuntimeError("Could not read the configured Fact.xGalaxy channel")
    channel = channel[0]
    uploads = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    playlist = api("/playlistItems", access, {
        "part": "contentDetails,snippet", "playlistId": uploads, "maxResults": 20
    }).get("items", [])
    ids = [x.get("contentDetails", {}).get("videoId") for x in playlist]
    ids = [x for x in ids if x]
    videos = []
    for start in range(0, len(ids), 50):
        batch = api("/videos", access, {
            "part": "snippet,statistics", "id": ",".join(ids[start:start + 50])
        }).get("items", [])
        for item in batch:
            stats = item.get("statistics", {})
            videos.append({
                "video_id": item["id"],
                "title": item.get("snippet", {}).get("title", ""),
                "published_at": item.get("snippet", {}).get("publishedAt", ""),
                "url": "https://www.youtube.com/watch?v=" + item["id"],
                "views": int(stats.get("viewCount", 0) or 0),
                "likes": int(stats.get("likeCount", 0) or 0),
                "comments": int(stats.get("commentCount", 0) or 0),
            })
    videos.sort(key=lambda x: x["published_at"], reverse=True)
    trend_path = Path("trend-inbox/latest-report.md")
    trend_text = trend_path.read_text(encoding="utf-8") if trend_path.exists() else ""
    trend_rows = []
    for line in trend_text.splitlines():
        if line.startswith("|") and "http" in line and not line.startswith("|---"):
            trend_rows.append(line)
    trend_rows = trend_rows[:10]

    report = [
        "# Fact.xGalaxy — Growth Manager Report", "",
        f"- Generated: {datetime.now(timezone.utc).isoformat()}",
        f"- Channel: {channel.get('snippet', {}).get('title', 'Fact.xGalaxy')}",
        f"- Subscribers: {channel.get('statistics', {}).get('subscriberCount', 'hidden')}",
        f"- Total channel views: {channel.get('statistics', {}).get('viewCount', 'unavailable')}",
        f"- Videos reviewed: {len(videos)} (latest public uploads)",
        "",
        "## Latest videos — public metrics only", "",
        "| Video | Views | Likes | Comments |",
        "|---|---:|---:|---:|",
    ]
    for v in videos:
        title = v["title"].replace("|", "\\|")
        report.append(f"| [{title}]({v['url']}) | {v['views']:,} | {v['likes']:,} | {v['comments']:,} |")
    report += [
        "", "## Weekly content direction", "",
        "Use these trend leads as topic inspiration, not as proof that a claim is true.",
        "Create one original short per day; independently verify every factual claim before approval.",
        "Suggested mix: 3 science/space facts, 2 practical AI/tech explainers, 1 history fact, 1 audience-question response.",
        "", "## Trend candidates", "",
    ]
    report += trend_rows or ["Trend report not available in this run."]
    report += [
        "", "## What this manager cannot measure yet", "",
        "- CTR and audience retention: require YouTube Analytics read access and an approved analytics scope.",
        "- Private comment text: requires the appropriate YouTube comments permission; no comments or replies are invented.",
        "- This report uses public view/like/comment counts, which are not a substitute for Studio analytics.",
        "", "## Next actions", "",
        "1. Compare recent public view counts and keep testing topics, hooks and pacing.",
        "2. Check YouTube Studio for CTR and retention before changing titles.",
        "3. Review every proposed reply and every final video before anything is posted.",
        "4. Do not publish, schedule or reply publicly without explicit approval.",
    ]
    (OUT / "latest-report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (OUT / "latest-report.json").write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "channel_id": CHANNEL_ID, "videos": videos,
        "metrics_scope": "public_only",
        "analytics_private_metrics_available": False,
        "comments_text_available": False,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Growth Manager report saved: {OUT}/latest-report.md")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Growth Manager report unavailable:", type(exc).__name__, str(exc)[:400])
        raise
