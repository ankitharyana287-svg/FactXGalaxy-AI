#!/usr/bin/env python3
"""Turn popular video topics into original, unverified review-only Shorts drafts."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_team import call_openai, call_gemini

TRENDS = Path("trend-inbox/latest-report.md")
SNAPSHOTS = Path("trend-inbox")
OUT = Path("research-drafts")


def ask(prompt):
    for name, fn in (("Gemini", call_gemini), ("OpenAI", call_openai)):
        try:
            result = fn(prompt)
            if result:
                return name, result
        except Exception as exc:
            print(name, "unavailable:", str(exc)[:250])
    return None, None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    snapshots = sorted(SNAPSHOTS.glob("20*.json"), reverse=True)
    if not snapshots:
        print("No YouTube trend snapshot found; skipping trend-inspired drafts.")
        return
    data = json.loads(snapshots[0].read_text(encoding="utf-8"))
    candidates = [v for v in data.get("videos", []) if v.get("title") and v.get("video_url")]
    intelligence_path = Path("research-intelligence/latest-report.json")
    if intelligence_path.exists():
        intelligence = json.loads(intelligence_path.read_text(encoding="utf-8"))
        novelty = {row.get("title", "").strip().lower(): row for row in intelligence.get("candidates", [])}
        candidates = [v for v in candidates
                      if not novelty.get(v.get("title", "").strip().lower(), {}).get("duplicate_or_near_duplicate", False)]
        print("Research Intelligence removed repeated/near-duplicate trend candidates.")
    candidates = candidates[:1]
    if not candidates:
        print("No trend candidates found; skipping trend-inspired drafts.")
        return

    made = 0
    for video in candidates:
        vid = video.get("video_id", "")
        target = OUT / ("trend-" + (vid or hashlib.sha256(video["title"].encode()).hexdigest()[:12]) + ".json")
        if target.exists():
            continue
        prompt = (
            "Create a completely ORIGINAL Hindi/Hinglish educational YouTube Short concept inspired ONLY by this trending topic. "
            "Do NOT copy the title wording, script, jokes, scenes, thumbnail, footage, or distinctive style of the source creator. "
            "Do NOT treat popularity or the video itself as evidence that any claim is true. "
            "Do not invent statistics, dates, quotes, scientific claims, or historical details. If a fact is uncertain, phrase it as a question or put it in claims_to_check. "
            "Return JSON only with keys: title, hook, voiceover (80-115 Hindi/Hinglish words), key_points (3-5), caveat, "
            "scenes (4-7 objects each with duration_seconds 5-12, caption, visual_type, visual), description, hashtags, claims_to_check (at least 2 items). "
            "Make it a new angle, not a retelling. The draft is unverified and must never be published without primary-source checking.\n"
            + "TREND TOPIC: " + video["title"] + "\n"
            + "CHANNEL: " + video.get("channel_title", "") + "\n"
            + "VIDEO AGE HOURS: " + str(video.get("age_hours", "unknown")) + "\n"
            + "VIEWS: " + str(video.get("views", "unknown")) + "\n"
            + "TREND REFERENCE URL (inspiration only): " + video["video_url"]
        )
        model, answer = ask(prompt)
        if not answer:
            print("No configured OpenAI/Gemini key; trend topic draft generation skipped.")
            break
        try:
            start, end = answer.find("{"), answer.rfind("}")
            draft = json.loads(answer[start:end + 1])
            required = ["title", "hook", "voiceover", "key_points", "caveat", "scenes", "description", "hashtags", "claims_to_check"]
            if start < 0 or any(not draft.get(key) for key in required) or not 4 <= len(draft["scenes"]) <= 7:
                raise ValueError("Model response did not match the required draft schema")
            draft.update({
                "sources": [video["video_url"]],
                "trend_reference_urls": [video["video_url"]],
                "trend_reference_title": video["title"],
                "trend_reference_channel": video.get("channel_title", ""),
                "trend_score_at_discovery": video.get("trend_score"),
                "research_model": model,
                "fact_status": "UNVERIFIED — TREND-INSPIRED DRAFT; PRIMARY-SOURCE REVIEW REQUIRED",
                "queue_status": "draft_only",
                "publication_allowed": False,
                "draft_id": "trend-" + (vid or hashlib.sha256(video["title"].encode()).hexdigest()[:12]),
                "review_notice": "Trend video is inspiration only, not factual evidence. Verify every factual claim independently and create an original final edit before approval."
            })
            target.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            made += 1
            print("Saved unverified trend-inspired draft:", target)
        except Exception as exc:
            print("Could not save draft for", vid, ":", str(exc)[:350])
    print("Created", made, "trend-inspired draft(s); all remain draft_only and non-publishable.")


if __name__ == "__main__":
    main()
