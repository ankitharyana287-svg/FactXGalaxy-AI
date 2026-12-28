#!/usr/bin/env python3
"""Build one queued short, or a clearly labelled unverified research preview."""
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
    ap.add_argument("--drafts", default="research-drafts")
    args = ap.parse_args()

    queue_file = None
    review_only = False
    if args.brief:
        brief_path = Path(args.brief)
    else:
        pending = []
        for path in sorted(Path(args.queue).glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("queue_status", "pending") == "pending":
                pending.append(path)
        if pending:
            queue_file = pending[0]
            brief_path = queue_file
        else:
            # Research drafts may be rendered as review previews, never production-approved.
            drafts = []
            for path in sorted(Path(args.drafts).glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
                if data.get("queue_status") == "draft_only" and data.get("fact_status", "").startswith("UNVERIFIED"):
                    drafts.append(path)
            if not drafts:
                raise SystemExit("No pending briefs or eligible research drafts. Nothing to render today.")
            brief_path = drafts[0]
            review_only = True
            print("No approved queue item; rendering an UNVERIFIED review preview only:", brief_path)

    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    if review_only:
        brief["fact_status"] = "UNVERIFIED — HUMAN SOURCE REVIEW REQUIRED"
        brief["queue_status"] = "draft_only"
        brief["publication_allowed"] = False
        brief["review_notice"] = "Preview only. Verify every claim against the cited source before approval or publication."
    slug = "".join(c.lower() if c.isalnum() else "-" for c in brief.get("title", "short")).strip("-")[:48] or "short"
    output = Path("output")
    output.mkdir(exist_ok=True)
    working_brief = output / "selected-brief.json"
    working_brief.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    video = output / f"{slug}.mp4"
    audio = output / "voiceover.mp3"

    run([sys.executable, "tools/quality_check.py", str(working_brief),
         "--output", str(output / "preflight-report.md")])
    run([sys.executable, "tools/ai_team.py", str(working_brief),
         "--output", str(output / "ai-team-review.md")])
    run([sys.executable, "tools/generate_voiceover.py", str(working_brief),
         "--output", str(audio)])
    # If Flow exports exist for this brief, use them for the final visuals.
    # Folder name is the queue/draft JSON filename without its extension.
    flow_dir = Path("flow-clips") / brief_path.stem
    flow_required = brief.get("visual_source") == "google_flow"
    if flow_required and not flow_dir.is_dir():
        raise SystemExit(
            f"This brief requires Google Flow footage, but {flow_dir} is missing. "
            "Export every storyboard scene as scene-01.mp4, scene-02.mp4, etc. "
            "and add them to the matching flow-clips folder before building."
        )
    if flow_dir.is_dir():
        print(f"Using Google Flow scene exports from: {flow_dir}")
        run([sys.executable, "tools/render_flow_short.py", str(working_brief),
             "--clips-dir", str(flow_dir), "--audio", str(audio), "--output", str(video)])
    else:
        print("No Flow export folder found; using the built-in motion-graphics renderer.")
        run([sys.executable, "tools/render_short.py", str(working_brief),
             "--audio", str(audio), "--output", str(video)])
    run([sys.executable, "tools/quality_check.py", str(working_brief),
         "--video", str(video), "--output", str(output / "quality-report.md")])

    if queue_file:
        brief["queue_status"] = "generated"
        brief["generated_video"] = str(video)
        queue_file.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Marked queue item generated: {queue_file}")
    elif review_only:
        print("Research draft remains draft_only; it was NOT promoted to the production queue.")
    print(f"REVIEW VIDEO: {video}")


if __name__ == "__main__":
    main()
