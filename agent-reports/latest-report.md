# Fact.xGalaxy — Six-Agent Team Status

- Generated: 2026-12-29T10:01:24.471274+00:00
- This is a capability report, not a claim that six autonomous agents are running 24/7.

## Researcher Agent
**Status:** Basic implementation

Collects NASA/NOAA/ESA source leads and prepares source-linked research drafts when an AI provider is configured.

**Limits / next work:**
- RSS discovery is not full-web research.
- Draft claims remain unverified until a person checks primary sources.

## Competitor Analysis Agent
**Status:** Partial

Scans recent India/Hindi YouTube topic candidates and ranks estimated momentum.

**Limits / next work:**
- Per-channel watchlist requires channel IDs in repository variable COMPETITOR_CHANNEL_IDS.
- Trend scores are discovery signals, not viral predictions.

## Video Generator Agent
**Status:** Partial

Builds a vertical short from an approved brief and generates Hindi narration using the configured free-first voice path.

**Limits / next work:**
- A persistent AI-avatar provider is not integrated; free-first renderer remains the fallback.
- Google Flow clips still require manual export and placement in the repository.

## Video Editing Agent
**Status:** Basic implementation

Renders vertical MP4, captions/branding, narration and structural media checks.

**Limits / next work:**
- Automated checks do not verify factual accuracy, spelling quality or media rights.

## Approval Agent
**Status:** Human approval gate

Requires a human-approved brief before the publishing workflow can proceed.

**Limits / next work:**
- The human must watch the exact final video and verify sources; approval is not an AI fact-check.

## Auto Upload Agent
**Status:** Partial

Publishes only after approval and only to platforms with valid configured credentials.

**Platform readiness:**
- YouTube Shorts: not_configured_or_not_integrated
- Instagram Reels: not_configured_or_not_integrated
- TikTok: not_configured_or_not_integrated
- LinkedIn: not_configured_or_not_integrated
- X: not_configured_or_not_integrated
- Facebook: not_configured_or_not_integrated

**Limits / next work:**
- Current publisher supports YouTube and Instagram only.
- TikTok, LinkedIn, X and Facebook publishing are not implemented.
- Platform API eligibility and permissions are required.

## Operating rule

The daily factory may research and prepare a review video. It must not publish, schedule, or reply publicly without explicit approval for the exact content. Trend popularity is not evidence; factual claims require source review.
