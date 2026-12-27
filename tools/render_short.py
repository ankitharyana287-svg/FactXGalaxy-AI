#!/usr/bin/env python3
"""Render a simple vertical 9:16 MP4 from a Fact.xGalaxy JSON brief.

Requires: Python 3.10+, Pillow, and FFmpeg available on PATH.
Optional: provide a recorded/generated voiceover audio file.
No API keys or network access are used.
"""
import argparse
import json
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
BG = (14, 19, 38)
WHITE = (247, 248, 255)
ACCENT = (116, 205, 255)
MUTED = (183, 197, 220)

def load_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def wrap_by_width(draw, text, font, max_width):
    words = str(text).split()
    lines, line = [], ""
    for word in words:
        candidate = (line + " " + word).strip()
        if line and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines

def draw_scene(scene, index, total, brand, out_path):
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)
    # Subtle abstract background accents; all visuals are generated locally.
    draw.ellipse((690, -220, 1320, 410), fill=(24, 45, 78))
    draw.ellipse((-300, 1320, 360, 1980), fill=(25, 38, 69))
    draw.rounded_rectangle((64, 78, W-64, H-78), radius=54, outline=(53, 77, 111), width=4)

    brand_font = load_font(42, True)
    small_font = load_font(32)
    title_font = load_font(76, True)
    text = scene.get("text") or scene.get("visual") or "Fact.xGalaxy"
    visual = scene.get("visual", "")
    draw.text((105, 125), brand, font=brand_font, fill=ACCENT)
    draw.text((105, 205), f"{index:02d} / {total:02d}", font=small_font, fill=MUTED)

    # Scene copy is the main readable visual. Keep a concise on-screen line.
    lines = wrap_by_width(draw, text, title_font, W-220)
    line_height = 104
    y = (H - len(lines)*line_height)//2 - 50
    for line in lines:
        box = draw.textbbox((0, 0), line, font=title_font)
        x = (W - (box[2]-box[0]))//2
        draw.text((x+3, y+5), line, font=title_font, fill=(5, 9, 20))
        draw.text((x, y), line, font=title_font, fill=WHITE)
        y += line_height

    if visual:
        caption_font = load_font(34)
        caption_lines = wrap_by_width(draw, visual, caption_font, W-240)[:3]
        cy = H-440
        for line in caption_lines:
            box = draw.textbbox((0, 0), line, font=caption_font)
            x = (W-(box[2]-box[0]))//2
            draw.text((x, cy), line, font=caption_font, fill=MUTED)
            cy += 48

    draw.rounded_rectangle((105, H-210, W-105, H-194), radius=8, fill=(53, 77, 111))
    draw.rounded_rectangle((105, H-210, 105 + int((W-210)*index/total), H-194), radius=8, fill=ACCENT)
    image.save(out_path, quality=95)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", help="Path to the JSON brief")
    parser.add_argument("--audio", help="Optional voiceover audio file (wav/mp3/m4a)")
    parser.add_argument("--output", help="Output MP4 path; defaults to output/<slug>/final-video.mp4")
    args = parser.parse_args()

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("FFmpeg not found. Install FFmpeg and make sure 'ffmpeg' is on PATH.")
    brief_path = Path(args.brief)
    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    scenes = brief.get("scenes") or []
    if not scenes:
        raise SystemExit("The brief must contain a non-empty 'scenes' list.")

    safe_name = "".join(c.lower() if c.isalnum() else "-" for c in brief.get("title", "factxgalaxy-short")).strip("-")
    out_path = Path(args.output) if args.output else Path("output") / safe_name / "final-video.mp4"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    durations = [max(2, int(s.get("duration_seconds", 5))) for s in scenes]
    total_duration = sum(durations)
    with tempfile.TemporaryDirectory(prefix="factxgalaxy-") as tmp:
        tmpdir = Path(tmp)
        concat_file = tmpdir / "concat.txt"
        with concat_file.open("w", encoding="utf-8") as listing:
            for i, scene in enumerate(scenes, 1):
                frame = tmpdir / f"scene-{i:03d}.png"
                draw_scene(scene, i, len(scenes), brief.get("brand", "Fact.xGalaxy"), frame)
                listing.write(f"file '{frame.as_posix()}'\n")
                listing.write(f"duration {durations[i-1]}\n")
            # concat demuxer needs the last frame repeated.
            listing.write(f"file '{(tmpdir / f'scene-{len(scenes):03d}.png').as_posix()}'\n")

        silent = tmpdir / "silent.mp4"
        subprocess.run([
            ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-vf", f"scale={W}:{H},format=yuv420p", "-r", "30",
            "-c:v", "libx264", "-preset", "medium", "-crf", "22",
            "-t", str(total_duration), str(silent)
        ], check=True)

        if args.audio:
            audio = Path(args.audio)
            if not audio.is_file():
                raise SystemExit(f"Audio file not found: {audio}")
            subprocess.run([
                ffmpeg, "-y", "-i", str(silent), "-i", str(audio),
                "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                "-af", "apad", "-c:a", "aac", "-b:a", "160k", "-t", str(total_duration),
                "-movflags", "+faststart", str(out_path)
            ], check=True)
            print("Voiceover audio added.")
        else:
            shutil.copy2(silent, out_path)
            print("WARNING: No audio supplied; this MP4 is silent. Add a voiceover with --audio.")

    print(f"Created: {out_path.resolve()}")
    print(f"Duration target: {total_duration}s | Format: 1080x1920 vertical MP4")

if __name__ == "__main__":
    main()
