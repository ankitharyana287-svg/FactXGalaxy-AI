#!/usr/bin/env python3
"""Order research drafts by explicit evidence-review priority before recency."""
import json
from pathlib import Path


def priority_key(path):
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        score = int(data.get("research_priority", 0) or 0)
        forced = 1 if data.get("force_research_review") else 0
    except Exception:
        score, forced = 0, 0
    try:
        modified = path.stat().st_mtime
    except OSError:
        modified = 0
    return score, forced, modified, str(path)


def prioritize(paths):
    """Sort highest explicit research_priority first, then forced review, then recency."""
    return sorted(paths, key=priority_key, reverse=True)
