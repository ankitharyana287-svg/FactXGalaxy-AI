# Fact.xGalaxy AI Content Factory

A free-first Hindi/Hinglish short-video production pipeline for **YouTube Shorts + Instagram Reels**.

## What is implemented

- Daily content queue: one pending JSON brief is selected per scheduled run.
- Optional multi-model editorial review: ChatGPT/OpenAI, Gemini, Claude and hosted Meta Llama. Each provider is skipped unless its credentials are configured.
- Hindi voiceover generation through the Edge TTS endpoint (availability and limits can change).
- Vertical MP4 rendering at 1080×1920 with captions.
- Automated structural/media checks: brief fields, scene timing, source URL format, MP4 dimensions and audio-track presence.
- Review package artifacts: MP4, narration, AI review and quality report.
- Human approval checkpoint before any public publishing.

## Daily workflow

1. Add a new JSON brief to `content-queue/` with `"queue_status": "pending"`. Include sources you have actually read.
2. The scheduled GitHub Actions workflow runs daily at 09:00 IST (03:30 UTC), takes the first pending brief and builds one review-ready short.
3. After a successful render, the queue item is marked `generated` so it is not repeated.
4. Open the Actions run and download the `factxgalaxy-daily-review` artifact.
5. Read every source, watch/listen to the complete MP4, fix issues, and approve the exact video yourself.

You can also run it manually from **GitHub → Actions → Fact.xGalaxy Daily Content Factory → Run workflow**. Optionally provide a JSON brief path.

## Optional AI provider configuration

Add keys only in GitHub repository Settings → Secrets and variables → Actions. Never commit keys or paste them into chat.

- `OPENAI_API_KEY`
- `ANTHROPIC_API_KEY`
- `FACTXGALAXY_GEMINI_KEY` (or `GEMINI_API_KEY`)
- `LLAMA_API_KEY` and variable `LLAMA_BASE_URL`

Optional model variables are documented in [tools/AI_PROVIDERS.md](tools/AI_PROVIDERS.md). Provider API use may be paid or rate-limited; the pipeline does not guarantee free API access. If credentials are absent, those reviewers are skipped.

## What is not automated yet

- Trend discovery and competitor analytics: no live research/analytics provider is connected. AI-generated suggestions are not proof of trends.
- Google Flow generation: Flow clips must be generated and exported manually; see [tools/FLOW_WORKFLOW.md](tools/FLOW_WORKFLOW.md).
- Public YouTube/Instagram publishing: not connected. No video is posted automatically. Platform OAuth/app permissions and a separate explicit approval/publishing step are required.
- Fact verification: the quality checker only checks structure and media metadata. It does not confirm factual truth or whether sources support claims.

## Brand defaults

- Brand: Fact.xGalaxy
- Language: Hindi / Hinglish
- Format: vertical 9:16
- Platforms: YouTube Shorts + Instagram Reels
- Target cadence: one review-ready video per day
- Budget: free-first; external API/voice service availability and charges may vary
