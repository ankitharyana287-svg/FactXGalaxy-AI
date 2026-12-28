#!/usr/bin/env python3
"""Compose exported Google Flow scene clips into a captioned Fact.xGalaxy Short."""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw
from render_short import WHITE, CYAN, load_font, wrap, draw_text, centered

# Flow export compositor uses true Full HD vertical output, independent of the
# lightweight built-in renderer's 540x960 / 12 fps preview canvas.
W, H, FPS = 1080, 1920, 30


def run(cmd):
    subprocess.run(cmd, check=True)


def make_overlay(scene, brand, out):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    # Brand strip
    d.rounded_rectangle((28, 26, 512, 78), radius=18,
                        fill=(9, 19, 39, 220), outline=(72, 128, 190, 150), width=1)
    draw_text(d, (48, 40), brand, 23, CYAN, True)
    d.rounded_rectangle((397, 42, 488, 62), radius=9,
                        fill=(20, 48, 75, 220), outline=(80, 180, 220, 130), width=1)
    draw_text(d, (412, 43), "SCIENCE", 13, WHITE, True)
    # Subtle title panel
    d.rounded_rectangle((32, 520, 508, 680), radius=28,
                        fill=(7, 15, 31, 190), outline=(82, 139, 195, 110), width=2)
    title = str(scene.get("text", "")).strip()
    title_font = load_font(35, True, title)
    lines = wrap(d, title, title_font, 430)[:3]
    yy = 600 - (len(lines) * 47) // 2
    for line in lines:
        centered(d, line, yy, title_font, WHITE)
        yy += 47
    # Caption panel
    caption = str(scene.get("caption", title)).strip()
    d.rounded_rectangle((25, 770, 515, 916), radius=25,
                        fill=(8, 17, 35, 235), outline=(70, 115, 170, 150), width=2)
    d.rounded_rectangle((45, 790, 51, 895), radius=3, fill=(80, 220, 255, 240))
    cap_font = load_font(27, True, caption)
    caps = wrap(d, caption, cap_font, 420)[:2]
    cy = 813 if len(caps) == 1 else 800
    for line in caps:
        centered(d, line, cy, cap_font, WHITE)
        cy += 40
    im.save(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("brief")
    ap.add_argument("--clips-dir", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("FFmpeg not found.")
    brief = json.loads(Path(args.brief).read_text(encoding="utf-8"))
    scenes = brief.get("scenes") or []
    if not scenes:
        raise SystemExit("Brief needs a non-empty scenes list.")
    clips_dir = Path(args.clips_dir)
    durations = [int(s.get("duration_seconds", 0)) for s in scenes]
    if any(d < 3 or d > 15 for d in durations):
        raise SystemExit("Every scene duration must be between 3 and 15 seconds.")
    missing = [f"scene-{i:02d}.mp4" for i in range(1, len(scenes) + 1)
               if not (clips_dir / f"scene-{i:02d}.mp4").is_file()]
    if missing:
        raise SystemExit("Missing Flow clip(s): " + ", ".join(missing) +
                         f". Export one vertical MP4 per scene into {clips_dir}.")
    audio = Path(args.audio)
    if not audio.is_file():
        raise SystemExit(f"Voiceover audio not found: {audio}")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    total = sum(durations)
    brand = brief.get("brand", "Fact.xGalaxy")

    with tempfile.TemporaryDirectory(prefix="fxg-flow-") as temp:
        temp = Path(temp)
        segments = []
        for index, (scene, duration) in enumerate(zip(scenes, durations), start=1):
            overlay_dir = temp / f"overlay-{index:02d}"
            overlay_dir.mkdir()
            frame_count = duration * FPS
            for frame in range(frame_count):
                make_overlay(scene, brand, overlay_dir / f"frame_{frame:05d}.png")
            clip = clips_dir / f"scene-{index:02d}.mp4"
            segment = temp / f"segment-{index:02d}.mp4"
            run([
                ffmpeg, "-y", "-stream_loop", "-1", "-i", str(clip),
                "-framerate", str(FPS), "-i", str(overlay_dir / "frame_%05d.png"),
                "-filter_complex",
                "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
                "crop=1080:1920,fps=30,setsar=1[bg];"
                "[1:v]scale=1080:1920:flags=lanczos,fps=30[ov];"
                "[bg][ov]overlay=0:0:shortest=1,format=yuv420p[v]",
                "-map", "[v]", "-an", "-t", str(duration),
                "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                "-movflags", "+faststart", str(segment)
            ])
            segments.append(segment)

        concat_list = temp / "concat.txt"
        concat_list.write_text("".join(f"file '{p.as_posix()}'\n" for p in segments),
                               encoding="utf-8")
        silent = temp / "flow-silent.mp4"
        run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
             "-c", "copy", str(silent)])
        audio_filter = (
            "[1:a]silenceremove=start_periods=1:start_duration=0.15:"
            "start_threshold=-48dB:stop_periods=-1:stop_duration=0.45:"
            "stop_threshold=-48dB,asetpts=PTS-STARTPTS,volume=1.0[voice];"
            "sine=frequency=92:sample_rate=44100,volume=0.018,lowpass=f=180[bed];"
            "[voice][bed]amix=inputs=2:duration=longest,"
            "loudnorm=I=-14:TP=-1.5:LRA=11,apad[a]"
        )
        run([ffmpeg, "-y", "-i", str(silent), "-i", str(audio),
             "-filter_complex", audio_filter, "-map", "0:v:0", "-map", "[a]",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
             "-t", str(total), "-movflags", "+faststart", str(output)])
    print(f"Created Flow-based video: {output} (1080x1920, {total}s)")


if __name__ == "__main__":
    main()
