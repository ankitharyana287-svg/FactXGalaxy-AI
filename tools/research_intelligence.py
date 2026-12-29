#!/usr/bin/env python3
"""Research intelligence: stronger deduplication, topic memory and cautious performance learning.

Similarity is a discovery aid, not proof that two videos cover the same claim.
Performance matches are descriptive only and do not establish causation.
"""
import json, re, unicodedata
from difflib import SequenceMatcher
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, parse_qs

MEMORY = Path("research-memory")
OUT = Path("research-intelligence")
TREND = Path("trend-inbox")
DRAFTS = Path("research-drafts")
GROWTH = Path("growth-reports/latest-report.json")
STOP = set("about after again also among because being could first from have into more most other over same some than that their there these this those through under using what when where which while with would your viral shorts video videos hindi english".split())
STOP |= set("aur hai hain tha thi the ka ki ke ko se mein me par ek yeh ye is us un ek aur".split())

def normalize(value):
    value = unicodedata.normalize("NFKC", str(value or "")).lower()
    value = re.sub(r"https?://\S+", " ", value)
    value = re.sub(r"[^a-z0-9\u0900-\u097f]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()

def tokens(value):
    return {w for w in normalize(value).split() if len(w) > 1 and w not in STOP and not w.isdigit()}

def similarity(a, b):
    na, nb = normalize(a), normalize(b)
    if not na or not nb: return 0.0
    ta, tb = tokens(na), tokens(nb)
    jaccard = len(ta & tb) / max(1, len(ta | tb))
    containment = len(ta & tb) / max(1, min(len(ta), len(tb)))
    sequence = SequenceMatcher(None, na, nb).ratio()
    return round(max(jaccard, 0.72 * containment, 0.85 * sequence), 4)

def video_id(url):
    try:
        p = urlparse(str(url))
        if p.hostname and ("youtube.com" in p.hostname or "youtu.be" in p.hostname):
            if p.hostname.endswith("youtu.be"): return p.path.strip("/").split("/")[0]
            if p.path == "/watch": return parse_qs(p.query).get("v", [""])[0]
            parts = [x for x in p.path.split("/") if x]
            return parts[-1] if parts else ""
    except Exception: pass
    return ""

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
    analytics = {str(x.get("video")): x for x in growth.get("analytics_28d", []) if isinstance(x, dict)}
    drafts = []
    for path in DRAFTS.glob("*.json"):
        item = read_json(path, {})
        if item.get("title"):
            drafts.append({"title": item["title"], "file": path.name,
                           "source_ids": {video_id(u) for u in item.get("sources", []) if u}})
    candidates, additions, seen_candidate_titles = [], [], []
    now = datetime.now(timezone.utc).isoformat()
    for item in trend.get("videos", []):
        title = str(item.get("title", "")).strip()
        if not title: continue
        url = item.get("video_url", "")
        vid = video_id(url)
        best_old = max((similarity(title, old.get("title", "")) for old in topics), default=0)
        best_draft = max((similarity(title, d["title"]) for d in drafts), default=0)
        best_candidate = max((similarity(title, old_title) for old_title in seen_candidate_titles), default=0)
        same_source = bool(vid and any(vid in d["source_ids"] for d in drafts))
        duplicate_score = max(best_old, best_draft, best_candidate, 1.0 if same_source else 0.0)
        duplicate = duplicate_score >= 0.56
        matches = []
        for v in videos:
            score = similarity(title, v.get("title", ""))
            if score >= 0.20:
                metric = analytics.get(str(v.get("video_id")), {})
                matches.append({
                    "video_id": v.get("video_id"), "title": v.get("title", ""),
                    "views": v.get("views", 0), "likes": v.get("likes", 0),
                    "topic_title_similarity": score,
                    "average_view_percentage": metric.get("averageViewPercentage"),
                    "impressions_ctr": metric.get("impressionsClickThroughRate"),
                    "analytics_available": bool(metric)
                })
        matches.sort(key=lambda x: (x["topic_title_similarity"], x["views"]), reverse=True)
        row = {
            "title": title, "video_url": url, "source_video_id": vid,
            "trend_score": item.get("trend_score", 0),
            "duplicate_or_near_duplicate": duplicate,
            "duplicate_similarity_score": duplicate_score,
            "similar_existing_draft_score": best_draft,
            "similar_previous_topic_score": best_old,
            "possible_channel_performance_matches": matches[:3],
            "performance_learning_note": "Matches use title similarity; views/CTR/retention are descriptive signals only, not causal evidence."
        }
        candidates.append(row)
        seen_candidate_titles.append(title)
        if not duplicate:
            additions.append({"title": title, "first_seen": now, "source_url": url,
                              "source_video_id": vid, "topic_tokens": sorted(tokens(title)),
                              "trend_score_at_first_seen": item.get("trend_score", 0)})
    known_ids = {str(x.get("source_video_id", "")) for x in topics}
    known_titles = {normalize(x.get("title", "")) for x in topics}
    for item in additions:
        key = normalize(item["title"])
        if (item.get("source_video_id") and item["source_video_id"] in known_ids) or key in known_titles:
            continue
        topics.append(item); known_titles.add(key)
        if item.get("source_video_id"): known_ids.add(item["source_video_id"])
    history = {"updated_at": now, "topics": topics[-750:],
               "note": "Topic memory uses source IDs, normalized Hindi/English title tokens and fuzzy similarity; it does not certify facts or predict virality."}
    history_path.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {"generated_at": now, "candidate_count": len(candidates),
              "new_topic_count": sum(not x["duplicate_or_near_duplicate"] for x in candidates),
              "duplicate_count": sum(x["duplicate_or_near_duplicate"] for x in candidates),
              "performance_metrics_available": bool(analytics),
              "candidates": candidates,
              "limits": [
                  "Duplicate detection combines exact YouTube source IDs, normalized Hindi/English tokens, token containment and fuzzy title similarity; it can still miss paraphrases.",
                  "Topic clusters are lexical, not embedding-based semantic understanding.",
                  "Channel matches use title similarity; views, CTR and retention are descriptive only and do not prove topic causation.",
                  "If YouTube Analytics API is disabled or lacks permission, CTR and retention remain unavailable."
              ]}
    (OUT / "latest-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Research Intelligence", "", f"- Candidates analysed: {len(candidates)}",
             f"- New/non-duplicate candidates: {report['new_topic_count']}",
             f"- Repeat/near-duplicate candidates: {report['duplicate_count']}",
             f"- YouTube CTR/retention metrics available: {'yes' if analytics else 'no'}",
             "- Similarity is a screening signal; human review still needed.", ""]
    for row in candidates[:30]:
        lines.append(f"- {'REPEAT' if row['duplicate_or_near_duplicate'] else 'NEW'} ({row['duplicate_similarity_score']:.2f}): **{row['title']}** — trend score {row['trend_score']}; possible channel matches: {len(row['possible_channel_performance_matches'])}")
    lines += ["", "## Limits", *[f"- {x}" for x in report["limits"]]]
    (OUT / "latest-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Research intelligence saved: {len(candidates)} candidates; {report['new_topic_count']} new; {report['duplicate_count']} repeats.")

if __name__ == "__main__":
    main()
