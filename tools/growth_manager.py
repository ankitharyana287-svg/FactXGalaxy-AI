#!/usr/bin/env python3
"""Fact.xGalaxy Growth Manager: public stats, YouTube Analytics and comment drafts."""
import json
import os
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta
from pathlib import Path

API = "https://www.googleapis.com/youtube/v3"
ANALYTICS_API = "https://youtubeanalytics.googleapis.com/v2/reports"
TOKEN_URL = "https://oauth2.googleapis.com/token"
CHANNEL_ID = os.getenv("FACTXGALAXY_CHANNEL_ID", "UCBaf6aV6yOTuagQ04X4cmGg")
OUT = Path("growth-reports")


def get_json(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {},
                                 method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:1200]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc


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


def optional_api(url, access):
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

    # YouTube Analytics: impressions CTR and average percentage viewed (retention proxy).
    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=28)
    analytics = []
    analytics_status = "available"
    params = {
        "ids": "channel==MINE",
        "startDate": start_date.isoformat(),
        "endDate": end_date.isoformat(),
        "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,impressions,impressionsClickThroughRate",
        "dimensions": "video",
        "sort": "-views",
        "maxResults": "20",
    }
    try:
        result = optional_api(ANALYTICS_API + "?" + urllib.parse.urlencode(params), access)
        headers = [h.get("name") for h in result.get("columnHeaders", [])]
        analytics = [dict(zip(headers, row)) for row in result.get("rows", [])]
    except Exception as exc:
        analytics_status = "unavailable: " + str(exc)[:260]

    # Latest channel comments, kept as drafts only; never post replies automatically.
    comments = []
    comments_status = "available"
    try:
        comment_data = api("/commentThreads", access, {
            "part": "snippet", "allThreadsRelatedToChannelId": CHANNEL_ID,
            "maxResults": 100, "order": "time", "textFormat": "plainText"
        }).get("items", [])
        for thread in comment_data:
            top = thread.get("snippet", {}).get("topLevelComment", {})
            sn = top.get("snippet", {})
            comments.append({
                "comment_id": top.get("id", ""),
                "author": sn.get("authorDisplayName", "Viewer"),
                "text": sn.get("textDisplay", ""),
                "video_id": thread.get("snippet", {}).get("videoId", ""),
                "published_at": sn.get("publishedAt", ""),
                "draft_reply": "Thanks for watching! 😊 Aapka support Fact.xGalaxy ke liye bahut valuable hai. ❤️",
            })
        comments = sorted(comments, key=lambda x: x["published_at"], reverse=True)[:20]
    except Exception as exc:
        comments_status = "unavailable: " + str(exc)[:260]

    analytics_by_video = {str(x.get("video")): x for x in analytics}
    report = [
        "# Fact.xGalaxy — Growth Manager Report", "",
        f"- Generated: {datetime.now(timezone.utc).isoformat()}",
        f"- Channel: {channel.get('snippet', {}).get('title', 'Fact.xGalaxy')}",
        f"- Subscribers: {channel.get('statistics', {}).get('subscriberCount', 'hidden')}",
        f"- Total channel views: {channel.get('statistics', {}).get('viewCount', 'unavailable')}",
        f"- Latest uploads reviewed: {len(videos)}",
        f"- Analytics period: {start_date.isoformat()} to {end_date.isoformat()}",
        "", "## Latest videos — public metrics", "",
        "| Video | Views | Likes | Comments |", "|---|---:|---:|---:|",
    ]
    for v in videos:
        title = v["title"].replace("|", "\\|")
        report.append(f"| [{title}]({v['url']}) | {v['views']:,} | {v['likes']:,} | {v['comments']:,} |")

    report += ["", "## CTR and audience retention", ""]
    if analytics:
        report += ["| Video ID | Views (28d) | Impressions CTR | Avg viewed | Avg view duration (sec) |",
                   "|---|---:|---:|---:|---:|"]
        for row in analytics:
            report.append("| {video} | {views} | {ctr} | {ret} | {duration} |".format(
                video=row.get("video", ""),
                views=row.get("views", 0),
                ctr=f"{float(row.get('impressionsClickThroughRate', 0)) * 100:.2f}%",
                ret=f"{float(row.get('averageViewPercentage', 0)):.1f}%",
                duration=f"{float(row.get('averageViewDuration', 0)):.1f}",
            ))
    else:
        report.append("Not available yet. Confirm the refresh token was created with youtube.readonly and yt-analytics.readonly scopes. " + analytics_status)

    report += ["", "## Latest comment reply drafts", ""]
    if comments:
        for c in comments:
            safe_text = c["text"].replace("\n", " ").replace("|", "\\|")
            report.append(f"- **{c['author']}** on [{c['video_id']}](https://www.youtube.com/watch?v={c['video_id']}): {safe_text}")
            report.append(f"  - Draft only: {c['draft_reply']}")
    else:
        report.append("No comments returned, or comment access is unavailable: " + comments_status)
    report += ["", "## 3 title-refresh ideas for low-view uploads", ""]
    low_view = sorted(videos, key=lambda x: x["views"])[:3]
    for v in low_view:
        title = v["title"].strip()
        suggestion = title if len(title) < 52 else title[:49].rstrip() + "..."
        report.append(f"- Current: **{title}** ({v['views']} views) → Test: **{suggestion} | ऐसा क्यों?**")
    if not low_view:
        report.append("No recent uploads found.")

    trend_path = Path("trend-inbox/latest-report.md")
    trend_text = trend_path.read_text(encoding="utf-8") if trend_path.exists() else ""
    trend_rows = [line for line in trend_text.splitlines()
                  if line.startswith("|") and "http" in line and not line.startswith("|---")][:10]
    report += ["", "## Trend candidates", ""]
    report += trend_rows or ["Trend report not available in this run."]
    report += [
        "", "## Weekly content direction", "",
        "Suggested mix: 3 science/space facts, 2 practical AI/tech explainers, 1 history fact, 1 audience-question response.",
        "Use trend leads for inspiration only; independently verify factual claims before approval.",
        "", "## Safety and publishing", "",
        "All comment replies and title changes are drafts. Nothing is posted or changed automatically.",
        "Review the exact video and approve before any public upload or reply.",
    ]
    (OUT / "latest-report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (OUT / "latest-report.json").write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "channel_id": CHANNEL_ID, "videos": videos,
        "analytics_28d": analytics, "analytics_status": analytics_status,
        "latest_comments": comments, "comments_status": comments_status,
        "metrics_scope": "public_plus_analytics_when_authorized",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Growth Manager report saved: {OUT}/latest-report.md")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Growth Manager report unavailable:", type(exc).__name__, str(exc)[:400])
        raise
