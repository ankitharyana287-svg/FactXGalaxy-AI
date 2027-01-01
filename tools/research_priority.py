#!/usr/bin/env python3
"""Order and select research drafts for fair, bounded evidence review."""
import json
from pathlib import Path


def _data(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}


def review_passed(data):
    review = data.get("cross_source_review") or {}
    if review.get("status") != "CORROBORATED":
        return False
    if review.get("all_claims_corroborated_by_two_domains") is False:
        return False
    claims = data.get("claims_to_check") or data.get("key_points") or []
    claims = {str(x).strip() for x in claims if str(x).strip()} if isinstance(claims, list) else set()
    checks = review.get("claim_checks", [])
    indexed = {str(x.get("claim", "")).strip(): x for x in checks if isinstance(x, dict)}
    return bool(claims) and set(indexed) == claims and all(
        row.get("status") == "supported" and row.get("corroborated_by_two_domains", True) is not False
        for row in indexed.values()
    )


def priority_key(path):
    path = Path(path)
    data = _data(path)
    score = int(data.get("research_priority", 0) or 0)
    forced = 1 if data.get("force_research_review") else 0
    try:
        modified = path.stat().st_mtime
    except OSError:
        modified = 0
    return score, forced, modified, str(path)


def prioritize(paths):
    """Sort highest explicit research_priority first, then forced review, then recency."""
    return sorted(paths, key=priority_key, reverse=True)


def select_review_candidates(paths, limit=2):
    """Exclude completed passes; never-reviewed drafts outrank previously failed reviews."""
    eligible = []
    for path in paths:
        data = _data(path)
        if review_passed(data):
            continue
        review = data.get("cross_source_review")
        never_reviewed = not isinstance(review, dict) or not review.get("checked_at")
        eligible.append((0 if never_reviewed else 1, priority_key(path), Path(path)))
    eligible.sort(key=lambda row: (row[0], tuple(-v if isinstance(v, (int, float)) else v for v in row[1][:3])))
    # Re-sort each review-status group by the established priority order.
    never = prioritize(row[2] for row in eligible if row[0] == 0)
    retried = prioritize(row[2] for row in eligible if row[0] == 1)
    return (never + retried)[:max(0, int(limit))]
