#!/usr/bin/env python3
"""Generate a Hindi voiceover MP3 using Edge TTS, with retries and voice fallback."""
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
    voices = [args.voice, "hi-IN-SwaraNeural", "en-IN-PrabhatNeural"]
    last_error = None

    for voice in voices:
        for attempt in range(1, 4):
            try:
                await asyncio.wait_for(
                    edge_tts.Communicate(text, voice).save(str(output)),
                    timeout=90,
                )
                if output.exists() and output.stat().st_size > 1024:
                    print(f"Created voiceover with {voice}: {output}")
                    return
                raise RuntimeError("TTS returned an empty or very small audio file.")
            except Exception as exc:
                last_error = exc
                print(f"Voice {voice}, attempt {attempt}/3 failed: {exc}")
                await asyncio.sleep(attempt * 3)

    raise SystemExit(
        "Hindi voice generation is currently unavailable from this runner. "
        "No video was published. Last error: " + str(last_error)
    )

if __name__ == "__main__":
    asyncio.run(main())
