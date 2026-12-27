# Fact.xGalaxy — free-first Shorts pipeline

Create a structured short-video project:

```bash
python tools/build_short.py examples/dna-short.json
```

This produces a script, voiceover text, storyboard, upload metadata, research notes, and an approval checklist.

## Video options

- **Schematic fallback:** use the GitHub Actions workflow or `tools/render_short.py` to render simple animated illustrations with Hindi captions and narration.
- **Google Flow footage:** export one MP4 per storyboard scene, name them `scene-01.mp4`, `scene-02.mp4`, etc., then assemble them locally:

```bash
python -m pip install -r requirements.txt
python tools/assemble_flow.py examples/dna-short.json --clips flow_clips --audio output/voiceover.mp3 --output output/factxgalaxy-flow-short.mp4
```

See [FLOW_WORKFLOW.md](FLOW_WORKFLOW.md) for the full Flow steps.

## AI review and publishing

Optional OpenAI, Gemini, Claude, and hosted Llama API integrations need the relevant API credentials and may have usage limits or costs. Without keys, those providers are skipped. AI output is draft assistance, not verified research. Check sources and approve the final video yourself. This repository does not publish to YouTube or Instagram automatically.
