# Render a vertical MP4 locally

This free-first renderer turns the `scenes` in a JSON brief into a simple 1080×1920 MP4 with generated title cards. It does not generate AI footage, images, or speech. For a voiceover, record or generate an audio file separately and pass it with `--audio`.

## Install

1. Install Python 3.10 or newer.
2. Install FFmpeg and ensure `ffmpeg` is available on your PATH.
3. From the repository root, run:

```bash
python -m pip install -r requirements.txt
python tools/render_short.py examples/dna-short.json
```

To add narration:

```bash
python tools/render_short.py examples/dna-short.json --audio path/to/voiceover.mp3
```

The output is saved under `output/` by default. Use `--output path/to/final-video.mp4` to choose another location.

## Important

- Without `--audio`, the MP4 is silent.
- Scene visuals are text-based cards, not generated cinematic footage.
- Check Hindi font rendering on your system; install a Devanagari-capable font if needed.
- Read all cited sources and complete the approval checklist before publishing.
- This script never uploads or publishes to any platform.
