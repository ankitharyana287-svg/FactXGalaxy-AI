#!/usr/bin/env python3
"""Structural and media checks for Fact.xGalaxy. This is not factual verification."""
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("brief")
    ap.add_argument("--video")
    ap.add_argument("--output", default="output/quality-report.md")
    args = ap.parse_args()
    brief = json.loads(Path(args.brief).read_text(encoding="utf-8"))
    checks = []
    def check(label, ok, detail):
        checks.append((label, bool(ok), detail))

    check("Title", isinstance(brief.get("title"), str) and 4 <= len(brief["title"].strip()) <= 100,
          "Must be 4–100 characters.")
    check("Hook", bool(str(brief.get("hook", "")).strip()), "A clear opening hook is required.")
    check("Voiceover", len(str(brief.get("voiceover", "")).split()) >= 25,
          "Voiceover should contain at least 25 words.")
    scenes = brief.get("scenes")
    check("Storyboard", isinstance(scenes, list) and 2 <= len(scenes) <= 12,
          "Provide 2–12 scenes.")
    if isinstance(scenes, list) and scenes:
        durations = [int(s.get("duration_seconds", 0)) for s in scenes]
        check("Scene durations", all(3 <= d <= 15 for d in durations),
              "Each scene should be 3–15 seconds.")
        check("Scene captions", all(str(s.get("caption", s.get("text", ""))).strip() for s in scenes),
              "Every scene needs a caption or on-screen text.")
        total = sum(durations)
        check("Short duration", 15 <= total <= 90, f"Storyboard total: {total} seconds (target 15–90).")
    sources = brief.get("sources")
    valid_sources = [u for u in sources if isinstance(u, str) and urlparse(u).scheme in ("http", "https") and urlparse(u).netloc] if isinstance(sources, list) else []
    check("Source links", bool(valid_sources), "At least one valid HTTP(S) source URL is required.")
    check("Metadata", bool(brief.get("description")) and bool(brief.get("hashtags")),
          "Description and hashtags are required.")

    if args.video:
        video = Path(args.video)
        check("Video file", video.is_file() and video.stat().st_size > 100_000,
              "Rendered MP4 must exist and be larger than 100 KB.")
        ffprobe = shutil.which("ffprobe")
        if video.is_file() and ffprobe:
            probe = subprocess.run(
                [ffprobe, "-v", "error", "-show_entries",
                 "stream=codec_type,width,height,duration:format=duration",
                 "-of", "json", str(video)], capture_output=True, text=True, check=True
            )
            media = json.loads(probe.stdout)
            streams = media.get("streams", [])
            v = next((s for s in streams if s.get("codec_type") == "video"), {})
            a = next((s for s in streams if s.get("codec_type") == "audio"), {})
            check("Vertical format", v.get("width") == 1080 and v.get("height") == 1920,
                  f"Detected {v.get('width')}x{v.get('height')}; target 1080x1920.")
            check("Audio track", bool(a), "A narration/audio stream is required.")
            try:
                video_seconds = float(media.get("format", {}).get("duration", 0))
                audio_seconds = float(a.get("duration", 0))
                check("Audio/video duration match",
                      bool(audio_seconds) and abs(video_seconds-audio_seconds) <= 1.25,
                      f"Video {video_seconds:.2f}s; audio {audio_seconds:.2f}s; maximum difference 1.25s.")
            except (TypeError, ValueError):
                check("Audio/video duration match", False,
                      "Could not read video and audio stream durations.")
        elif args.video:
            check("ffprobe", False, "ffprobe not installed; media streams could not be checked.")

    passed = sum(ok for _, ok, _ in checks)
    lines = [
        "# Fact.xGalaxy — automated quality report", "",
        f"**Structural/media checks:** {passed}/{len(checks)} passed", "",
        "> This report does NOT verify whether facts are true, sources support the script, captions are typo-free, or rights are cleared. A human must read the sources and watch/listen to the full video before approval.", ""
    ]
    for label, ok, detail in checks:
        lines.append(f"- [{'x' if ok else ' '}] **{label}:** {detail}")
    lines += ["", "## Human approval still required", "",
              "- [ ] Open and read every source; match each claim to the source.",
              "- [ ] Listen to the full narration and check pronunciation/synchronization.",
              "- [ ] Watch the full video; inspect Hindi spelling, visuals and transitions.",
              "- [ ] Confirm music/visual rights and platform policy.",
              "- [ ] Approve this exact MP4 before public upload."]
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Quality report: {passed}/{len(checks)} checks passed; human approval is still required.")
    if passed != len(checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
