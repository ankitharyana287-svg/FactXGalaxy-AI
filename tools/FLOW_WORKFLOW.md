# Google Flow stage — Fact.xGalaxy

Flow is the cinematic footage stage. This repository cannot sign in to or start generations inside Google Flow: there is no supported public Flow API in this pipeline. Do not automate private browser sessions, cookies, or account credentials.

## 1. Generate the shots
1. Build the project from a topic brief:
   `python tools/build_short.py examples/dna-short.json`
2. Open the generated `storyboard.md`. It contains one scene per shot.
3. In Google Flow, create one vertical 9:16 clip per storyboard scene. Keep the visual style consistent; use the same reference image/character where appropriate.
4. Export each clip as MP4 and name them exactly:
   - `scene-01.mp4`
   - `scene-02.mp4`
   - `scene-03.mp4`
   - Continue numbering to match the scene order in the JSON brief.
5. Put all exports in one folder, for example `flow_clips/`.

## 2. Assemble Flow clips with Hindi captions and narration

Install Python dependencies and FFmpeg, then run:

```bash
python -m pip install -r requirements.txt
python tools/assemble_flow.py examples/dna-short.json --clips flow_clips --audio output/voiceover.mp3 --output output/factxgalaxy-flow-short.mp4
```

The assembler center-crops clips to 9:16, normalizes them to 1080×1920 at 30 fps, adds Hindi captions from each scene's `caption` field, joins the scenes in storyboard order, and adds the supplied narration. If no narration is provided, it creates a silent video and warns you.

## Important
- The clip count and filenames must match the scenes in the selected JSON brief.
- Review caption spelling, voice synchronization, source accuracy, rights, and the final export before publishing.
- Flow availability, generation limits, export options, and any credits depend on the user's current Google account/plan.
- The existing `render_short.py` workflow is a schematic-animation fallback; it does not contain real Flow footage.
