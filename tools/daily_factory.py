#!/usr/bin/env python3
"""Build one queued short, or a clearly labelled unverified research preview."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def run(command):
    print("+", " ".join(map(str, command)), flush=True)
    subprocess.run(command, check=True)



def draft_priority(data, modified_time, path):
    """Focused evidence-audit drafts outrank generic trend previews."""
    try:
        research_priority = int(data.get("research_priority", 0) or 0)
    except (TypeError, ValueError):
        research_priority = 0
    return (
        research_priority,
        1 if data.get("force_research_review") else 0,
        1 if data.get("trend_reference_urls") else 0,
        modified_time,
        str(path),
    )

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
            draft_candidates = []
            for path in Path(args.drafts).glob("*.json"):
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
                if data.get("queue_status") == "draft_only" and data.get("fact_status", "").startswith("UNVERIFIED"):
                    # Explicit evidence-audit priority wins over generic trend recency.
                    draft_candidates.append((draft_priority(data, path.stat().st_mtime, path), path))
            drafts = [item[1] for item in sorted(draft_candidates, reverse=True)]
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
        print(
            "Google Flow footage is unavailable in free automatic mode. "
            "Falling back to the built-in animated renderer; no manual export is required."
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

    video_sha256 = hashlib.sha256(video.read_bytes()).hexdigest()
    brief["generated_video"] = str(video)
    brief["generated_video_sha256"] = video_sha256
    if queue_file:
        brief["queue_status"] = "generated"
        queue_file.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Marked queue item generated: {queue_file}")
    print(f"Exact review video SHA-256: {video_sha256}")
    if review_only:
        print("Research draft remains draft_only; it was NOT promoted to the production queue.")
    print(f"REVIEW VIDEO: {video}")


if __name__ == "__main__":
    main()
