#!/usr/bin/env python3
"""Build a ready-to-edit Fact.xGalaxy Shorts project from a local JSON brief.

No API keys, paid services, or network calls are used.
Usage: python tools/build_short.py examples/dna-short.json
"""
import json
import re
import sys
from pathlib import Path
from datetime import date

def slugify(value):
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower()).strip("-")
    return value[:48] or "short"

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python tools/build_short.py <brief.json>")
    brief_path = Path(sys.argv[1])
    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    required = ["title", "hook", "voiceover", "key_points", "sources", "scenes"]
    missing = [key for key in required if not brief.get(key)]
    if missing:
        raise SystemExit("Missing required fields: " + ", ".join(missing))
    if not isinstance(brief["sources"], list) or not brief["sources"]:
        raise SystemExit("Add at least one source URL or reference before building.")
    if not isinstance(brief["scenes"], list) or not brief["scenes"]:
        raise SystemExit("Add at least one scene to the storyboard.")

    folder = Path("output") / f"{date.today().isoformat()}-{slugify(brief['title'])}"
    folder.mkdir(parents=True, exist_ok=True)
    points = "\n".join(f"- {item}" for item in brief["key_points"])
    sources = "\n".join(f"- {item}" for item in brief["sources"])
    scenes = "\n".join(
        f"### Scene {i}\n**Visual:** {scene.get('visual','')}\n"
        f"**On-screen text:** {scene.get('text','')}\n"
        f"**Duration:** {scene.get('duration_seconds', 5)} sec\n"
        for i, scene in enumerate(brief["scenes"], 1)
    )
    files = {
        "script.md": f"# {brief['title']}\n\n## Hook\n{brief['hook']}\n\n## Key points\n{points}\n\n## Full voiceover\n{brief['voiceover']}\n",
        "voiceover.txt": brief["voiceover"].strip() + "\n",
        "storyboard.md": f"# Storyboard — {brief['title']}\n\nFormat: vertical 9:16\n\n{scenes}",
        "upload-metadata.md": f"# Upload metadata\n\n**Title:** {brief['title']}\n\n**Description:** {brief.get('description', brief['title'])}\n\n**Tags:** {', '.join(brief.get('tags', []))}\n\n**Hashtags:** {' '.join(brief.get('hashtags', []))}\n",
        "research.md": f"# Research notes\n\n**Fact status:** {brief.get('fact_status','Needs human verification')}\n\n**Important caveat:** {brief.get('caveat','Review every factual claim before publishing.')}\n\n## Key points\n{points}\n\n## Sources to read\n{sources}\n",
        "approval.md": "# Human approval checklist\n\n- [ ] I opened and read every source.\n- [ ] Every factual claim is supported and accurately worded.\n- [ ] Voiceover matches the approved script.\n- [ ] Video is 9:16 and audio is audible.\n- [ ] Captions, spelling, and visuals are checked.\n- [ ] Title, description, and tags are correct.\n- [ ] I approve this exact final video for upload.\n\n**Final video file/link:**\n\n**Approved by:**\n\n**Approval date:**\n"
    }
    for name, content in files.items():
        (folder / name).write_text(content, encoding="utf-8")
    print(f"Created project: {folder}")
    print("Next: read research.md, record/generate voiceover.txt, edit storyboard.md, then complete approval.md.")

if __name__ == "__main__":
    main()
