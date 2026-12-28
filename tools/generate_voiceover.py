#!/usr/bin/env python3
"""Generate Hindi voiceover: Azure AI Speech when configured, Edge TTS as free fallback."""
import argparse
import asyncio
import html
import json
import os
from pathlib import Path
import urllib.error
import urllib.request
import edge_tts


def azure_speech(text: str, output: Path, voice: str, key: str, region: str) -> None:
    """Call Azure's REST TTS endpoint without adding an SDK dependency."""
    ssml = (
        '<speak version="1.0" xml:lang="hi-IN">'
        f'<voice name="{html.escape(voice, quote=True)}">'
        f'{html.escape(text)}'
        '</voice></speak>'
    )
    url = f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1"
    request = urllib.request.Request(
        url,
        data=ssml.encode("utf-8"),
        headers={
            "Ocp-Apim-Subscription-Key": key,
            "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
            "Content-Type": "application/ssml+xml",
            "User-Agent": "FactXGalaxy-AI-Content-Factory",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        audio = response.read()
    if len(audio) <= 1024:
        raise RuntimeError("Azure TTS returned an empty or very small audio file.")
    output.write_bytes(audio)


async def edge_speech(text: str, output: Path, preferred_voice: str) -> None:
    voices = [preferred_voice, "hi-IN-SwaraNeural", "en-IN-PrabhatNeural"]
    last_error = None
    for voice in voices:
        for attempt in range(1, 4):
            try:
                await asyncio.wait_for(
                    edge_tts.Communicate(text, voice).save(str(output)),
                    timeout=90,
                )
                if output.exists() and output.stat().st_size > 1024:
                    print(f"Created voiceover with Edge TTS ({voice}): {output}")
                    return
                raise RuntimeError("Edge TTS returned an empty or very small audio file.")
            except Exception as exc:
                last_error = exc
                print(f"Edge voice {voice}, attempt {attempt}/3 failed: {exc}")
                await asyncio.sleep(attempt * 3)
    raise RuntimeError("Edge TTS fallback failed: " + str(last_error))


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("brief")
    parser.add_argument("--output", default="output/voiceover.mp3")
    parser.add_argument("--voice", default=os.getenv("AZURE_SPEECH_VOICE", "hi-IN-MadhurNeural"))
    args = parser.parse_args()

    brief = json.loads(Path(args.brief).read_text(encoding="utf-8"))
    narration = brief.get("voiceover", "").strip()
    if not narration:
        raise SystemExit("The brief needs a non-empty 'voiceover' field.")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    key = os.getenv("AZURE_SPEECH_KEY", "").strip()
    region = os.getenv("AZURE_SPEECH_REGION", "").strip()

    if key and region:
        try:
            azure_speech(narration, output, args.voice, key, region)
            print(f"Created voiceover with Azure AI Speech ({args.voice}): {output}")
            return
        except (urllib.error.URLError, TimeoutError, RuntimeError, OSError) as exc:
            print(f"Azure AI Speech failed; trying free Edge TTS fallback: {exc}")
    else:
        print("Azure credentials not configured; using Edge TTS fallback.")

    try:
        await edge_speech(narration, output, args.voice)
    except Exception as exc:
        raise SystemExit(
            "Hindi voice generation is unavailable. No video was published. " + str(exc)
        )


if __name__ == "__main__":
    asyncio.run(main())
