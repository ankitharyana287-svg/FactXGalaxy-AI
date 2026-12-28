# Google Flow workflow (scene clips are now supported by the renderer)

Google Flow is a visual-generation stage for Fact.xGalaxy. Flow generation/export is still manual; the repository does not have an official Flow API integration.

## Per-video process

1. Finish source verification and approve the Hindi/Hinglish script.
2. Generate one vertical 9:16 clip per storyboard scene in Google Flow. Aim for 4–8 seconds per clip, no on-screen text, no logos, no narration and no music. The renderer adds Fact.xGalaxy branding, Hindi captions and voiceover.
3. Keep continuity between related scenes: same subject, wardrobe, environment, lighting and style.
4. Export each scene as MP4 and review the exports for visual errors, misleading depictions, unwanted text/watermarks and rights concerns.
5. Put the clips in this exact repository folder, where <brief-stem> is the JSON filename without ".json":

   `flow-clips/<brief-stem>/scene-01.mp4`
   `flow-clips/<brief-stem>/scene-02.mp4`
   `flow-clips/<brief-stem>/scene-03.mp4`

   Continue numbering for every scene in the brief. Example: for `content-queue/002-venus-day-year.json`, use `flow-clips/002-venus-day-year/scene-01.mp4`, etc.
6. Upload all scene MP4 files together in one commit to the matching `flow-clips/<brief-stem>/` folder. The **Fact.xGalaxy Flow Clip Auto-Render** workflow starts automatically, finds the matching `content-queue/<brief-stem>.json`, and builds a review package. Upload clips for exactly one brief folder per commit. If any numbered scene is missing, rendering fails instead of silently substituting graphics.
7. Open GitHub → Actions → **Fact.xGalaxy Flow Clip Auto-Render**, open the latest successful run, and download the `factxgalaxy-flow-review` artifact. Watch the complete final MP4. This workflow only creates a review video; it does not publish it.
8. Approve only that exact reviewed video for publishing through the existing approval process.

## Prompt template

> Create a cinematic, scientifically grounded vertical 9:16 video clip, 5–8 seconds long, showing [one clear visual action]. Style: premium realistic science documentary, detailed lighting, smooth camera movement, visually coherent composition. Keep the main subject centered with safe space for captions near the lower third. No text, subtitles, labels, logos, watermark, narration or music. Avoid impossible anatomy, inaccurate scientific details and distracting background elements.

## What the renderer does

`tools/render_flow_short.py` matches `scene-01.mp4`, `scene-02.mp4`, etc. to the storyboard order, loops/trims each clip to the scene duration, crops it to vertical 1080×1920, overlays the brand/title/caption panel, concatenates scenes, and adds the existing Hindi voiceover and a quiet ambient bed. The normal quality checker then verifies the final MP4 dimensions and audio track.

## Important limits

- Flow clips are not generated automatically; a person must use Flow and export the MP4 files.
- The clip exports must be added to the repository before running the workflow with the brief path.
- Automated checks do not prove scientific accuracy, visual rights, caption correctness or narration synchronization. Watch the entire final MP4 and verify the sources before approval.
