#!/usr/bin/env python3
"""Publish an already human-approved Fact.xGalaxy short to configured platforms."""
import hashlib, json, os, sys, time
from pathlib import Path

brief_path = Path(os.environ["BRIEF_PATH"])
video_path = None
brief = json.loads(brief_path.read_text(encoding="utf-8"))
slug = "".join(c.lower() if c.isalnum() else "-" for c in brief.get("title", "short")).strip("-")[:48] or "short"
video_path = Path("output") / (slug + ".mp4")
if brief.get("human_approved") is not True or brief.get("queue_status") != "publishing":
    raise SystemExit("BLOCKED: brief must be chat-approved and claimed for publishing.")
if not brief.get("sources") or not brief.get("title"):
    raise SystemExit("BLOCKED: title and source URLs are required.")
if not video_path.is_file() or video_path.stat().st_size < 100_000:
    raise SystemExit("BLOCKED: rendered video missing or unexpectedly small.")
actual_video_sha256 = hashlib.sha256(video_path.read_bytes()).hexdigest()
approved_video_sha256 = brief.get("approved_video_sha256")
if not approved_video_sha256 or actual_video_sha256 != approved_video_sha256:
    raise SystemExit("BLOCKED: this MP4 does not match the exact video approved by the user.")

platforms = []
if os.getenv("YOUTUBE_CLIENT_ID") and os.getenv("YOUTUBE_CLIENT_SECRET") and os.getenv("YOUTUBE_REFRESH_TOKEN"):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=creds)
    title = str(brief["title"])[:100]
    desc = str(brief.get("description", ""))[:4500] + "\n\nSources:\n" + "\n".join(brief["sources"])
    body = {"snippet":{"title":title,"description":desc,"tags":[str(x).lstrip("#") for x in brief.get("hashtags",[])][:15],"categoryId":"27"},
            "status":{"privacyStatus":"public","selfDeclaredMadeForKids":False}}
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    result = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
    platforms.append("YouTube: https://www.youtube.com/watch?v="+result["id"])
else:
    print("YouTube skipped: OAuth client ID, client secret and refresh token are not all configured.")

ig_token=os.getenv("INSTAGRAM_ACCESS_TOKEN")
ig_user=os.getenv("INSTAGRAM_USER_ID")
ig_url=os.getenv("INSTAGRAM_PUBLIC_VIDEO_URL")
if ig_token and ig_user and ig_url:
    import requests
    caption=(str(brief.get("description",""))+"\n"+" ".join(brief.get("hashtags",[])))[:2200]
    base="https://graph.facebook.com/vXX.X/"
    # API version is configured rather than silently guessing a retired version.
    version=os.getenv("META_GRAPH_VERSION")
    if not version:
        raise SystemExit("Set META_GRAPH_VERSION to a currently supported Meta Graph API version.")
    base="https://graph.facebook.com/"+version+"/"
    r=requests.post(base+ig_user+"/media",data={"media_type":"REELS","video_url":ig_url,"caption":caption,"access_token":ig_token},timeout=60)
    r.raise_for_status(); container_id=r.json()["id"]
    for _ in range(30):
        s=requests.get(base+container_id,params={"fields":"status_code","access_token":ig_token},timeout=30)
        s.raise_for_status()
        status=s.json().get("status_code")
        if status=="FINISHED": break
        if status in ("ERROR","EXPIRED"): raise SystemExit("Instagram media processing failed: "+str(s.json()))
        time.sleep(10)
    else: raise SystemExit("Instagram processing timed out; no publish was attempted.")
    p=requests.post(base+ig_user+"/media_publish",data={"creation_id":container_id,"access_token":ig_token},timeout=60)
    p.raise_for_status()
    platforms.append("Instagram Reel published; media ID: "+p.json().get("id","unknown"))
else:
    print("Instagram skipped: requires Instagram access token, Instagram user ID and a publicly reachable HTTPS video URL.")

if not platforms:
    raise SystemExit("No publishing platform was fully configured; nothing was posted.")
print("\n".join(platforms))
