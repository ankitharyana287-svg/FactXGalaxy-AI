# Fact.xGalaxy AI Content Factory

A free-first Hindi/Hinglish short-video production pipeline for **YouTube Shorts + Instagram Reels**.

## First-party Growth Manager

The daily workflow runs `tools/growth_manager.py` and saves `growth-reports/latest-report.md` plus a JSON snapshot. It reviews the latest 20 public channel uploads, attempts 28-day YouTube Analytics metrics (impressions CTR and average percentage viewed), and drafts friendly replies for the latest channel comments. It also provides a weekly topic mix and three title-refresh ideas. Replies and title changes are draft-only; nothing is posted or changed automatically.

**OAuth setup:** the existing refresh token must be re-authorized with `youtube.readonly` and `yt-analytics.readonly` scopes. Follow [tools/YOUTUBE_ANALYTICS_AUTH.md](tools/YOUTUBE_ANALYTICS_AUTH.md) once, then replace the existing `YOUTUBE_REFRESH_TOKEN` GitHub Actions secret. The old token cannot acquire new scopes automatically. If access is missing, the report clearly marks those metrics unavailable rather than fabricating them.

The daily workflow runs `tools/growth_manager.py` and saves `growth-reports/latest-report.md` plus a JSON snapshot. It reviews the latest 20 public channel uploads and their public views, likes and comment counts, then includes the current trend shortlist and a weekly topic mix. It does not rely on vidIQ or Uplika.

**Limits:** public YouTube Data API statistics do not include CTR or audience retention; those require YouTube Analytics read access and an approved OAuth scope. The manager does not read private comment text or post replies. No public upload, schedule or comment reply happens without explicit human approval.

## Implemented

- Daily source scout reads public RSS feeds from NASA, NOAA, ESA, MIT Technology Review, Nature and ScienceDaily and saves new source-linked leads to `research-inbox/`.
- **Viral Shorts Finder** searches recent India/Hindi Shorts-oriented videos across facts, science, AI tools and technology. It filters short-form candidates by duration, estimates views per hour and engagement, ranks candidates, and saves a daily JSON snapshot plus `trend-inbox/latest-report.md`.
- The YouTube trend scout reuses the existing YouTube OAuth client ID, client secret and refresh token; no separate API key or paid trend service is required. The five daily search queries use YouTube Data API quota (typically 500 search units per run, plus low-cost statistics lookups).
- Trend ranking is a discovery signal, not a guarantee of future virality. Lifetime views divided by age is only an estimate; YouTube's public search API cannot identify Shorts perfectly, and the short-duration filter may include regular videos under four minutes.
- The scout records source titles, video URLs, channels, publish dates, view counts, likes, comments and estimated trend signals. A trending video is **not** a factual source.
- A separate human-reviewed `content-queue/` brief is still required before a research lead becomes a video.
- Optional multi-model editorial review: ChatGPT/OpenAI, Gemini, Claude and hosted Meta Llama. Providers are skipped unless credentials are configured; API use may be paid or rate-limited.
- Hindi voiceover: **Azure AI Speech neural voice** when its key and region are configured; otherwise it automatically falls back to Microsoft Edge TTS.
- Default Hindi voice: `hi-IN-MadhurNeural`; change with repository variable `AZURE_SPEECH_VOICE`.
- Vertical MP4 rendering at 1080×1920 with captions.
- Structural/media checks: brief fields, scene timing, source URL format, MP4 dimensions and audio-track presence.
- Review package artifacts and a human approval checkpoint before public publishing.

## Trend-to-draft stage

After scanning, `tools/draft_trend_topics.py` asks a configured OpenAI or Gemini model to create up to five **original, unverified** Shorts concepts from the highest-ranked trend topics. It does not copy source scripts or footage. These drafts are saved in `research-drafts/` as `draft_only`, marked `UNVERIFIED`, and explicitly blocked from publication. When there is no pending production brief, the existing factory may render one as a review-only preview. Verify every factual claim against independent primary sources before promoting anything into `content-queue/`. AI provider credentials are optional; without them, trend discovery still runs but trend-based draft writing is skipped.

## YouTube trend research

The daily workflow runs `tools/youtube_trend_scout.py` after the official RSS scout. It searches the previous 72 hours using seven Hindi/India-oriented queries for Facts, Science, AI Tools and Tech, and writes:

- `trend-inbox/YYYY-MM-DD.json`: ranked video records and metrics.
- `trend-inbox/latest-report.md`: readable Top 30 report with links.

Ranking combines estimated views/hour with a capped likes-and-comments per view signal. The report is a shortlist for topic discovery—not proof that a video will go viral. Use the topic as inspiration, then independently verify claims with primary/reliable sources and write an original script. Never copy another creator's script, footage or distinctive presentation.

The scanner uses these existing GitHub Actions secrets: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN`. If they are missing or the API is temporarily unavailable, the scanner logs the issue and the rest of the daily workflow continues. YouTube Data API quota and terms apply.

## Azure AI Speech setup (optional)

The pipeline remains free-first and does not require Azure. To use Azure's neural voice instead of Edge TTS, create an Azure AI Speech resource on the **Free (F0)** tier where available, then add these GitHub Actions repository secrets:

- `AZURE_SPEECH_KEY`
- `AZURE_SPEECH_REGION` (the resource region, e.g. `eastus`; use the exact region shown in Azure)

Optional repository variable:

- `AZURE_SPEECH_VOICE` (default: `hi-IN-MadhurNeural`)

The workflow uses Azure only when both secrets are present. If Azure is unavailable or fails, it falls back to Edge TTS. Check Azure's current regional pricing, F0 eligibility, quotas and terms before use; do not enable a paid tier. Never commit keys or paste them into chat.

## Daily workflow

1. At 09:00 IST (03:30 UTC), the source scout checks the configured official RSS feeds and saves unseen leads in `research-inbox/`.
2. The YouTube trend scout checks recent India/Hindi videos and saves the ranked trend report in `trend-inbox/`.
3. Open promising video topics, then independently verify the underlying claims with reliable primary sources. YouTube popularity is not evidence that a claim is true.
4. Convert an approved topic into a JSON brief in `content-queue/` with `"queue_status": "pending"`.
5. The same scheduled workflow builds one pending brief into a review-ready short and marks it generated only after successful checks.
6. Download the `factxgalaxy-daily-review` artifact, watch/listen to the complete MP4, check captions and approve the exact video yourself.

Run manually from **GitHub → Actions → Fact.xGalaxy Daily Content Factory → Run workflow**. An optional brief path can be supplied.

## Optional AI provider configuration

Add keys only in GitHub repository Settings → Secrets and variables → Actions. Never commit keys or paste them into chat.

- `FACTXGALAXY_GEMINI_KEY` (or `GEMINI_API_KEY`) — **primary provider**
- `OPENAI_API_KEY` — **automatic backup provider** when Gemini is missing or fails
- `ANTHROPIC_API_KEY`
- `LLAMA_API_KEY` and variable `LLAMA_BASE_URL`

Optional model variables are documented in [tools/AI_PROVIDERS.md](tools/AI_PROVIDERS.md). Research drafting and claim-review tasks try Gemini first, then OpenAI if Gemini is unavailable or errors. If both credentials are absent or both providers fail, the task is skipped and drafts remain unverified. API usage may be paid or rate-limited; configure only providers you intend to use.

## Six-Agent team

The daily workflow now generates `agent-reports/latest-report.md` and JSON through
`tools/agent_team.py`. The six roles are:

1. Researcher — official-feed discovery and source-linked draft preparation.
2. Competitor Analysis — recent YouTube topic/trend discovery; a named competitor
   watchlist and per-channel monitoring still need to be configured.
3. Video Generator — creates shorts from reviewed briefs with the existing renderer
   and voice workflow; a persistent AI-avatar video provider is not integrated.
4. Video Editing — vertical rendering, captions/branding, audio and structural checks.
5. Approval — human approval gate; the exact finished video and its sources must be
   reviewed before publishing.
6. Auto Upload — current publisher supports YouTube and Instagram when credentials
   and platform prerequisites are configured. TikTok, LinkedIn, X and Facebook are
   not implemented yet.

This is a staged automation system, not six autonomous agents operating 24/7.
Research, generation and editing can run in GitHub Actions; external services,
credentials, API eligibility and manual Google Flow exports remain dependencies.
The Growth Manager analytics step is non-blocking so a Google OAuth error does not
stop the rest of the content workflow. The report never exposes secret values.

## Not automated

- Full article fact verification: the scout captures RSS leads only; it does not prove that the article supports every claim. The quality checker does not verify factual truth.
- Automatic conversion of trending-video leads into publishable scripts: independent source review and a reviewed brief are required.
- Google Flow visual stage: generate/export one vertical MP4 per storyboard scene and place them under `flow-clips/<brief-filename-without-json>/scene-01.mp4`, etc. Flow generation/export remains manual; after all clips for one brief are uploaded in a single commit, **Fact.xGalaxy Flow Clip Auto-Render** automatically creates a review MP4 with Hindi captions, branding and voiceover. See [tools/FLOW_WORKFLOW.md](tools/FLOW_WORKFLOW.md).
- Public publishing: the publisher is event-triggered (no 5-minute polling). Every upload requires a human to review the exact final MP4 and provide the exact approval phrase `Haan, daal do` in the workflow confirmation. Instagram additionally requires its own Meta credentials and a public video URL.

## Brand defaults

- Brand: Fact.xGalaxy
- Language: Hindi / Hinglish
- Format: vertical 9:16
- Platforms: YouTube Shorts + Instagram Reels
- Target cadence: one review-ready video per day
- Budget: free-first; external services may have changing limits or costs

## Researcher → Video Generator evidence handoff

After source discovery and draft creation, `tools/crosscheck_research.py` compares individual claims against up to two matching independent publishers already present in `research-inbox/`. `tools/research_handoff.py` then creates `research-handoff/<id>.json` for the Video Generator, containing the script/storyboard, primary source provenance, independent evidence excerpts, claim-level review results and explicit caveats. The handoff is review-only: `evidence_attached_human_review_required` means evidence was attached, not that the facts are certified. Missing or weak evidence is marked `needs_more_evidence_or_human_review`. The quality report audits whether the handoff exists.

This is not yet exhaustive web discovery: independent evidence is currently limited to matching leads from the configured RSS feeds. If no working OpenAI/Gemini key is configured, AI draft writing and claim comparison are skipped; no model credentials or paid services are assumed.

## AI research draft stage

After RSS discovery, `tools/draft_research.py` opens up to five unseen source pages from the approved NASA/NOAA/ESA domains, extracts readable article text, and asks a configured OpenAI or Gemini model to prepare a Hindi/Hinglish draft with source URL, caveats, storyboard and claims-to-check. Drafts are stored in `research-drafts/` with `queue_status: draft_only`; they are **never** sent to video generation automatically. A human must open the source, verify every claim, edit the draft and deliberately promote an approved JSON brief into `content-queue/`. Without a working OpenAI or Gemini API key, draft creation is skipped; RSS discovery still works. API usage may incur charges or rate limits.

## Optional approved publishing (manual trigger, per-video confirmation)

The repository includes `.github/workflows/publish-approved.yml` and `tools/publish_approved.py`. Publishing is **not** part of the unattended daily schedule. Each upload requires a reviewed brief with:

```json
{
  "queue_status": "approved",
  "human_approved": true,
  "approved_video_sha256": "PASTE_THE_GENERATED_VIDEO_SHA256_HERE"
}
```

The brief must also contain a title, source URLs, and the exact `generated_video_sha256` recorded by the daily build. After watching the complete rendered MP4 and checking every claim/caption, copy that value into `approved_video_sha256`, set `human_approved` to `true` and `queue_status` to `approved`, then commit the brief. The publisher rebuilds the MP4 and blocks upload unless its SHA-256 matches the reviewed file exactly. Then open **Actions → Fact.xGalaxy Approved Publisher → Run workflow**, and enter exactly `Haan, daal do` in the confirmation field. This authorizes one exact-hash-matched upload for that run.

### YouTube setup

Create an OAuth client in Google Cloud for the YouTube Data API and obtain a refresh token for the channel owner. Add these GitHub Actions repository secrets (Settings → Secrets and variables → Actions → Secrets):

- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN`

The workflow uploads the rendered MP4 as a **public YouTube video** only after the explicit per-run confirmation. Never commit OAuth credentials or paste them into chat.

### Instagram setup

Instagram Reels publishing requires an eligible professional Instagram account connected to a Facebook Page, the required Meta app permissions/access token, and a publicly reachable HTTPS video URL. Add secrets:

- `INSTAGRAM_ACCESS_TOKEN`
- `INSTAGRAM_USER_ID`
- `INSTAGRAM_PUBLIC_VIDEO_URL`

Add repository variable `META_GRAPH_VERSION` with a currently supported Graph API version. The video URL must point to the approved rendered MP4 hosted on an HTTPS location that Meta can fetch. If these are absent, Instagram is skipped; YouTube can still publish.

**Important:** No credentials are currently assumed to exist. Until the secrets and required account/API setup are completed, no social account can be uploaded to. A successful render is not a fact-check; human source review and approval remain required.
