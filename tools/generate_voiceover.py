#!/usr/bin/env python3
"""Generate a Hindi voiceover MP3 using the free Edge TTS endpoint."""
import argparse
import asyncio
import json
from pathlib import Path
import edge_tts

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("brief")
    parser.add_argument("--output", default="output/voiceover.mp3")
    parser.add_argument("--voice", default="hi-IN-MadhurNeural")
    args = parser.parse_args()
    brief = json.loads(Path(args.brief).read_text(encoding="utf-8"))
    text = brief.get("voiceover", "").strip()
    if not text:
        raise SystemExit("The brief needs a non-empty 'voiceover' field.")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    await edge_tts.Communicate(text, args.voice).save(str(output))
    print(f"Created Hindi voiceover: {output}")

if __name__ == "__main__":
    asyncio.run(main())
