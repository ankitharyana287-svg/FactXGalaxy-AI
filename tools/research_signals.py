#!/usr/bin/env python3
"""Research signals: trend movement, language coverage, contradiction flags and review gating.

Trend movement is a relative discovery signal, never a virality guarantee.
Evidence readiness is not factual confidence; publication remains human-gated.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

TREND = Path("trend-inbox")
MEMORY = Path("research-memory")
REPORTS = Path("research-reports")
DRAFTS = Path("research-drafts")

def read_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return fallback

def language_hint(text):
    value = str(text or "")
    devanagari = len(re.findall(r"[\u0900-\u097f]", value))
    latin = len(re.findall(r"[A-Za-z]", value))
    if devanagari and devanagari >= latin * 0.35:
        return "Hindi_or_Devanagari"
    if latin:
        return "English_or_Latin"
    return "unknown"

def review_flags(draft):
    review = draft.get("cross_source_review") or {}
    flags = []
    status = str(review.get("status", "")).upper()
    if status == "CONFLICTING":
        flags.append("sources_conflict")
    checks = review.get("claim_checks", [])
    for item in checks if isinstance(checks, list) else []:
        if not isinstance(item, dict):
            continue
        if str(item.get("status", "")).lower() == "contradicted":
            flags.append("claim_contradicted")
            break
    claims = draft.get("claims_to_check") or draft.get("key_points") or []
    expected = {str(x).strip() for x in claims if str(x).strip()} if isinstance(claims, list) else set()
    checked = {str(x.get("claim", "")).strip() for x in checks if isinstance(x, dict)}
    if expected and expected != checked:
        flags.append("claims_missing_review")
    if not review.get("independent_sources") and not review.get("primary_sources_reviewed"):
        flags.append("no_fetched_independent_or_primary_evidence")
    return sorted(set(flags))

def main():
    MEMORY.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    snapshots_path = MEMORY / "trend-snapshots.json"
    history = read_json(snapshots_path, {"videos": {}})
    previous = history.get("videos", {}) if isinstance(history, dict) else {}
    trend_files = sorted(TREND.glob("20*.json"), reverse=True)
    trend = read_json(trend_files[0], {}) if trend_files else {}
    now = datetime.now(timezone.utc).isoformat()
    current, trend_rows = {}, []
    for item in trend.get("videos", []) if isinstance(trend, dict) else []:
        vid = str(item.get("video_id") or item.get("id") or item.get("video_url") or item.get("title") or "")
        if not vid:
            continue
        score = float(item.get("trend_score", 0) or 0)
        old = previous.get(vid, {})
        old_score = float(old.get("trend_score", score) or 0)
        delta = round(score - old_score, 3) if old else None
        current[vid] = {"trend_score": score, "seen_at": now, "title": item.get("title", "")}
        trend_rows.append({
            "title": item.get("title", ""), "video_url": item.get("video_url", ""),
            "trend_score": score, "previous_score": old_score if old else None,
            "score_change_since_previous_run": delta,
            "movement": "rising_signal" if delta is not None and delta > 0 else
                        "cooling_signal" if delta is not None and delta < 0 else
                        "first_seen_or_unchanged",
            "language_hint": language_hint(item.get("title", ""))
        })
    # Retain a bounded rolling history so a video can be compared if it reappears.
    merged = dict(previous)
    merged.update(current)
    history_out = {"updated_at": now, "videos": dict(list(merged.items())[-2000:]),
                   "note": "Score deltas compare successive workflow snapshots only; search-window changes and API sampling affect scores."}
    snapshots_path.write_text(json.dumps(history_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    draft_rows = []
    recent = sorted(DRAFTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:10]
    for path in recent:
        draft = read_json(path, {})
        if not isinstance(draft, dict):
            continue
        flags = review_flags(draft)
        review = draft.get("cross_source_review") or {}
        claims = draft.get("claims_to_check") or draft.get("key_points") or []
        checks = review.get("claim_checks", []) if isinstance(review.get("claim_checks"), list) else []
        expected = {str(x).strip() for x in claims if str(x).strip()} if isinstance(claims, list) else set()
        checked = {str(x.get("claim", "")).strip() for x in checks if isinstance(x, dict)}
        supported = {str(x.get("claim", "")).strip() for x in checks
                     if isinstance(x, dict) and str(x.get("status", "")).lower() == "supported"}
        coverage = round(100 * len(expected & supported) / len(expected)) if expected else 0
        # This is an evidence-coverage indicator only, not a probability that the story is true.
        ready = bool(expected) and expected == checked and expected == supported and not flags
        if "claim_contradicted" in flags or "sources_conflict" in flags:
            disposition = "REJECT_FOR_SCRIPTING_PENDING_RESOLUTION"
            hindi = "Sources mein takraav mila hai; is topic ko abhi script mein use na karein."
        elif not ready:
            disposition = "HOLD_FOR_MORE_EVIDENCE_AND_HUMAN_REVIEW"
            hindi = "Abhi sabhi claims ke liye poora source-evidence nahi mila; manual checking zaroori hai."
        else:
            disposition = "HUMAN_REVIEW_REQUIRED"
            hindi = "Claims ke liye evidence passages mile hain; publish karne se pehle original sources khud check karein."
        draft_rows.append({
            "file": path.name, "title": draft.get("title", ""),
            "language_hint": language_hint(draft.get("title", "") + " " + draft.get("voiceover", "")),
            "evidence_coverage_percent": coverage,
            "claims_expected": len(expected), "claims_reviewed": len(expected & checked),
            "claims_supported_by_ai_review": len(expected & supported),
            "risk_flags": flags, "disposition": disposition, "hindi_explanation": hindi,
            "publication_allowed": False
        })
    report = {
        "generated_at": now, "trend_candidates": trend_rows,
        "rising_signal_count": sum(x["movement"] == "rising_signal" for x in trend_rows),
        "cooling_signal_count": sum(x["movement"] == "cooling_signal" for x in trend_rows),
        "draft_reviews": draft_rows,
        "limits": [
            "Trend score deltas are relative discovery signals, not reliable virality predictions.",
            "Language detection is a simple script heuristic, not full language identification.",
            "Contradiction flags depend on the AI review's structured labels; they are not independent proof.",
            "Evidence coverage is not a factual confidence probability.",
            "Every draft remains blocked from public publishing until a person checks original sources and approves the exact video."
        ]
    }
    (REPORTS / "research-signals.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Research Signals", "", f"- Trend candidates: {len(trend_rows)}",
             f"- Rising score signals since previous run: {report['rising_signal_count']}",
             f"- Cooling score signals since previous run: {report['cooling_signal_count']}",
             "- Trend movement is not a virality prediction.", "",
             "## Draft evidence and risk review", ""]
    for row in draft_rows:
        lines += [f"### {row['title'] or row['file']}",
                  f"- Language hint: {row['language_hint']}",
                  f"- Evidence coverage: {row['evidence_coverage_percent']}% (not a truth probability)",
                  f"- Review disposition: {row['disposition']}",
                  f"- Risk flags: {', '.join(row['risk_flags']) or 'none detected'}",
                  f"- Hindi note: {row['hindi_explanation']}", ""]
    lines += ["## Limitations", *[f"- {x}" for x in report["limits"]]]
    (REPORTS / "research-signals.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Research signals saved: {len(trend_rows)} trend candidates; {len(draft_rows)} draft reviews.")

if __name__ == "__main__":
    main()
