#!/usr/bin/env python3
"""Build one pending Fact.xGalaxy content-queue item into a review-ready MP4.

The queue entry is marked generated only after the video and media checks succeed.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def run(command):
    print("+", " ".join(map(str, command)), flush=True)
    subprocess.run(command, check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--brief", help="Use a specific JSON brief instead of the pending queue.")
    ap.add_argument("--queue", default="content-queue")
    args = ap.parse_args()

    queue_file = None
    if args.brief:
        brief_path = Path(args.brief)
    else:
        pending = []
        for path in sorted(Path(args.queue).glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("queue_status", "pending") == "pending":
                pending.append(path)
        if not pending:
            raise SystemExit("No pending topic briefs. Add a new JSON brief to content-queue/ with queue_status='pending'.")
        queue_file = pending[0]
        brief_path = queue_file

    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    slug = "".join(c.lower() if c.isalnum() else "-" for c in brief.get("title", "short")).strip("-")[:48] or "short"
    output = Path("output")
    output.mkdir(exist_ok=True)
    working_brief = output / "selected-brief.json"
    working_brief.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    video = output / f"{slug}.mp4"
    audio = output / "voiceover.mp3"

    run([sys.executable, "tools/quality_check.py", str(working_brief),
         "--output", str(output / "preflight-report.md")])
    # Each provider is optional; the renderer must remain usable without paid API keys.
    run([sys.executable, "tools/ai_team.py", str(working_brief),
         "--output", str(output / "ai-team-review.md")])
    run([sys.executable, "tools/generate_voiceover.py", str(working_brief),
         "--output", str(audio)])
    run([sys.executable, "tools/render_short.py", str(working_brief),
         "--audio", str(audio), "--output", str(video)])
    run([sys.executable, "tools/quality_check.py", str(working_brief),
         "--video", str(video), "--output", str(output / "quality-report.md")])

    if queue_file:
        brief["queue_status"] = "generated"
        brief["generated_video"] = str(video)
        queue_file.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Marked queue item generated: {queue_file}")
    print(f"REVIEW VIDEO: {video}")


if __name__ == "__main__":
    main()
