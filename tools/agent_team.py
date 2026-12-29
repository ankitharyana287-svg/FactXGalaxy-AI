#!/usr/bin/env python3
"""Create an honest capability/status report for the six Fact.xGalaxy agents.

This orchestrates existing first-party scripts and reports missing integrations.
It never publishes, replies, spends credits, or treats an AI draft as verified.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(".")
OUT = Path("agent-reports")
CHANNELS = {
    "YouTube Shorts": all(os.getenv(k) for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")),
    "Instagram Reels": all(os.getenv(k) for k in ("INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_USER_ID", "INSTAGRAM_PUBLIC_VIDEO_URL", "META_GRAPH_VERSION")),
    "TikTok": False,
    "LinkedIn": False,
    "X": False,
    "Facebook": False,
}

def exists(*paths):
    return all((ROOT / p).is_file() for p in paths)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    agents = [
        {
            "id": "researcher",
            "name": "Researcher Agent",
            "status": "implemented_basic" if exists("tools/research_scout.py", "tools/draft_research.py", "tools/crosscheck_research.py", "tools/research_quality.py", "tools/research_handoff.py") else "missing",
            "does": "Collects source-linked leads, extracts publisher text, prepares provenance-tracked drafts, compares claims with independent publisher evidence, creates a structured Video Generator handoff package, and audits completeness/freshness.",
            "limits": ["Discovery combines six RSS feeds with GDELT recent-web discovery, restricted to an explicit publisher allowlist; it is still not exhaustive full-web research.",
                "Video Generator receives a structured evidence handoff in research-handoff/; it remains review-only and is not a verified production brief.",
                "Independent evidence is limited to matching allowlisted sources discovered in the research inbox; GDELT broadens discovery but does not guarantee coverage.", "Completeness scores measure metadata and freshness, not truth.", "Each generated draft records source provenance and can receive an AI-assisted comparison against up to two different approved publishers; subdomains of the same publisher are not counted as independent.", "The comparison can miss sources or misclassify claims; draft claims remain unverified until a person checks primary sources."]
        },
        {
            "id": "viral_shorts_finder",
            "name": "Viral Shorts Finder Agent",
            "status": "partial" if exists("tools/youtube_trend_scout.py") else "missing",
            "does": "Finds individual recent India/Hindi short-form video candidates and ranks estimated momentum; it does not monitor competitor channels.",
            "limits": ["YouTube Data API does not expose a definitive Shorts flag, so some ordinary short videos may appear.", "Trend scores are discovery signals, not viral predictions."]
        },
        {
            "id": "video_generator",
            "name": "Video Generator Agent",
            "status": "partial" if exists("tools/daily_factory.py", "tools/generate_voiceover.py") else "missing",
            "does": "Builds a vertical short from an approved brief and generates Hindi narration using the configured free-first voice path.",
            "limits": ["A persistent AI-avatar provider is not integrated; free-first renderer remains the fallback.", "Google Flow clips still require manual export and placement in the repository."]
        },
        {
            "id": "video_editor",
            "name": "Video Editing Agent",
            "status": "implemented_basic" if exists("tools/render_short.py", "tools/render_flow_short.py", "tools/quality_check.py") else "missing",
            "does": "Renders vertical MP4, captions/branding, narration and structural media checks.",
            "limits": ["Automated checks do not verify factual accuracy, spelling quality or media rights."]
        },
        {
            "id": "approval",
            "name": "Approval Agent",
            "status": "human_gate" if exists(".github/workflows/publish-approved.yml") else "missing",
            "does": "Requires a human-approved brief before the publishing workflow can proceed.",
            "limits": ["The human must watch the exact final video and verify sources; approval is not an AI fact-check."]
        },
        {
            "id": "auto_upload",
            "name": "Auto Upload Agent",
            "status": "partial" if exists("tools/publish_approved.py") else "missing",
            "does": "Publishes only after approval and only to platforms with valid configured credentials.",
            "platforms": {name: ("configured" if configured else "not_configured_or_not_integrated") for name, configured in CHANNELS.items()},
            "limits": ["Current publisher supports YouTube and Instagram only.", "TikTok, LinkedIn, X and Facebook publishing are not implemented.", "Platform API eligibility and permissions are required."]
        }
    ]
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project": "Fact.xGalaxy AI Content Factory",
        "mode": "free_first",
        "agents": agents,
        "safety": {
            "public_actions_require_explicit_human_approval": True,
            "no_auto_comment_replies": True,
            "no_paid_provider_calls_without_user_configuration": True,
            "fact_checking_is_human_required": True
        }
    }
    (OUT / "latest-report.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    labels = {
        "implemented_basic": "Basic implementation",
        "partial": "Partial",
        "human_gate": "Human approval gate",
        "missing": "Not implemented"
    }
    lines = [
        "# Fact.xGalaxy — Six-Agent Team Status",
        "",
        f"- Generated: {payload['generated_at']}",
        "- This is a capability report, not a claim that six autonomous agents are running 24/7.",
        ""
    ]
    for agent in agents:
        lines += [f"## {agent['name']}", f"**Status:** {labels.get(agent['status'], agent['status'])}", "", agent["does"], ""]
        if agent.get("platforms"):
            lines += ["**Platform readiness:**"]
            lines += [f"- {k}: {v}" for k, v in agent["platforms"].items()]
            lines.append("")
        if agent.get("limits"):
            lines += ["**Limits / next work:**"] + [f"- {x}" for x in agent["limits"]] + [""]
    lines += [
        "## Operating rule",
        "",
        "The daily factory may research and prepare a review video. It must not publish, schedule, or reply publicly without explicit approval for the exact content. Trend popularity is not evidence; factual claims require source review.",
        ""
    ]
    (OUT / "latest-report.md").write_text("\n".join(lines), encoding="utf-8")
    print("Six-Agent status report saved to agent-reports/.")

if __name__ == "__main__":
    main()
