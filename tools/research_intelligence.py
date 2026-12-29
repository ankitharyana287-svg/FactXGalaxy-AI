#!/usr/bin/env python3
"""Research intelligence: deduplicate topics and learn cautiously from channel outcomes.

Performance matching is title-token overlap only, so it is a weak editorial signal,
not causal evidence that a topic caused a video's performance.
"""
import json, re
from datetime import datetime, timezone
from pathlib import Path

MEMORY = Path("research-memory")
OUT = Path("research-intelligence")
TREND = Path("trend-inbox")
DRAFTS = Path("research-drafts")
GROWTH = Path("growth-reports/latest-report.json")

def tokens(value):
    return set(re.findall(r"[a-z0-9]{3,}", str(value or "").lower()))

def similarity(a, b):
    x, y = tokens(a), tokens(b)
    return len(x & y) / max(1, len(x | y))

def read_json(path, fallback):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except Exception: return fallback

def main():
    MEMORY.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    history_path = MEMORY / "topics.json"
    history = read_json(history_path, {"topics": []})
    topics = history.get("topics", []) if isinstance(history, dict) else []
    snapshots = sorted(TREND.glob("20*.json"), reverse=True)
    trend = read_json(snapshots[0], {}) if snapshots else {}
    growth = read_json(GROWTH, {})
    videos = growth.get("videos", []) if isinstance(growth, dict) else []
    drafts = []
    for path in DRAFTS.glob("*.json"):
        item = read_json(path, {})
        if item.get("title"): drafts.append({"title": item["title"], "file": path.name})
    now = datetime.now(timezone.utc).isoformat()
    candidates, additions = [], []
    for item in trend.get("videos", []):
        title = item.get("title", "").strip()
        if not title: continue
        best_old = max((similarity(title, old.get("title", "")) for old in topics), default=0)
        best_draft = max((similarity(title, d["title"]) for d in drafts), default=0)
        duplicate = max(best_old, best_draft) >= 0.72
        # Match the candidate's topic to published video titles using token overlap.
        matches = sorted(
            ({"title": v.get("title", ""), "views": v.get("views", 0),
              "overlap": round(similarity(title, v.get("title", "")), 3)}
             for v in videos if similarity(title, v.get("title", "")) >= 0.25),
            key=lambda x: (x["overlap"], x["views"]), reverse=True
        )[:3]
        row = {"title": title, "video_url": item.get("video_url", ""),
               "trend_score": item.get("trend_score", 0),
               "duplicate_or_near_duplicate": duplicate,
               "similar_existing_draft_score": round(best_draft, 3),
               "similar_previous_topic_score": round(best_old, 3),
               "possible_channel_performance_matches": matches,
               "performance_learning_note": "Title-token overlap is approximate; views do not prove topic causation."}
        candidates.append(row)
        if not duplicate:
            additions.append({"title": title, "first_seen": now,
                              "source_url": item.get("video_url", ""),
                              "trend_score_at_first_seen": item.get("trend_score", 0)})
    # Retain a bounded history; repeated titles are not re-added.
    known = {str(x.get("title", "")).lower() for x in topics}
    for item in additions:
        if item["title"].lower() not in known:
            topics.append(item); known.add(item["title"].lower())
    history = {"updated_at": now, "topics": topics[-500:],
               "note": "Discovery memory only. It does not certify facts or predict virality."}
    history_path.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {"generated_at": now, "candidate_count": len(candidates),
              "new_topic_count": sum(not x["duplicate_or_near_duplicate"] for x in candidates),
              "candidates": candidates,
              "limits": ["Near-duplicate detection uses title-token Jaccard similarity.",
                         "Channel-performance matches use title overlap, not semantic topic classification.",
                         "Views are affected by many factors; no causal learning or guaranteed prediction is claimed."]}
    (OUT / "latest-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Research Intelligence", "", f"- Candidates analysed: {len(candidates)}",
             f"- New/non-duplicate candidates: {report['new_topic_count']}",
             "- Performance feedback is a weak title-overlap signal, not causal proof.", ""]
    for row in candidates[:30]:
        lines.append(f"- {'REPEAT' if row['duplicate_or_near_duplicate'] else 'NEW'}: **{row['title']}** — trend score {row['trend_score']}; possible channel matches: {len(row['possible_channel_performance_matches'])}")
    (OUT / "latest-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Research intelligence saved: {len(candidates)} candidates; {report['new_topic_count']} new.")

if __name__ == "__main__":
    main()
