# Optional AI team providers

The short renderer and Hindi voice workflow still work without any AI API keys.
The optional editorial team is run by `tools/ai_team.py` during GitHub Actions and
writes `output/ai-team-review.md`.

## Provider roles

- OpenAI / ChatGPT: first script and hook draft.
- Google Gemini: factual-claim review and source suggestions.
- Anthropic Claude: Hindi/Hinglish editorial polish and pacing review.
- Meta Llama: independent second opinion through an OpenAI-compatible hosted inference provider.

These models do not automatically browse or independently prove facts. Treat every
response as an unverified draft; verify claims against the cited primary sources and
get human approval before publishing.

## Configure credentials safely

In the GitHub repository, open **Settings → Secrets and variables → Actions**.
Add API credentials as **Repository secrets** (never commit keys into source files):

- `OPENAI_API_KEY`
- `ANTHROPIC_API_KEY`
- `GEMINI_API_KEY` (or `GOOGLE_API_KEY`)
- `LLAMA_API_KEY`

For Llama, also add the provider's OpenAI-compatible chat-completions base URL as
a repository **variable** named `LLAMA_BASE_URL`. Llama model hosting is supplied
by the selected inference provider; Meta's downloadable Llama model weights are
not themselves a hosted API endpoint.

Optional model overrides are repository variables:
`OPENAI_MODEL`, `ANTHROPIC_MODEL`, `GEMINI_MODEL`, and `LLAMA_MODEL`.
Defaults are examples and may need updating to models enabled for your API account.

Missing keys cause that provider to be skipped. API usage may be paid or rate-limited
depending on the provider and account. No credentials are created or connected by
this code. Do not paste API keys into chat or commit them to Git.
