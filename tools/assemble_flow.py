#!/usr/bin/env python3
"""Assemble user-exported Google Flow clips into a captioned 9:16 short."""
import argparse, json, shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920

def run(cmd):
    subprocess.run(cmd, check=True)

def font(size):
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truoto/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            try: return ImageFont.truetype(p, size, layout_engine=ImageFont.Layout.RAQM)
            except Exception: return ImageFont.truetype(p, size)
    raise SystemExit("Hindi font missing. Install Noto Sans Devanagari (fonts-noto-core).")

def caption_png(text, path):
    im = Image.new("RGBA", (W, H), (0,0,0,0))
    d = ImageDraw.Draw(im)
    f = font(58)
    words = str(text).split()
    lines, line = [], ""
    for word in words:
        test = (line + " " + word).strip()
        if line and d.textbbox((0,0), test, font=f)[2] > 900:
            lines.append(line); line = word
        else: line = test
    if line: lines.append(line)
    lines = lines[:3]
    y = 1510
    line_h = 82
    box_h = len(lines)*line_h + 70
    d.rounded_rectangle((65, y-25, 1015, y+box_h-20), radius=34,
                        fill=(8,13,29,205), outline=(80,220,255,210), width=3)
    for line in lines:
        b = d.textbbox((0,0), line, font=f)
        x = (W-(b[2]-b[0]))//2
        d.text((x,y), line, font=f, fill=(255,255,255,255),
               stroke_width=2, stroke_fill=(5,10,20,255))
        y += line_h
    im.save(path)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("brief", help="JSON brief containing scenes")
    ap.add_argument("--clips", required=True, help="Folder with scene-01.mp4, scene-02.mp4, ...")
    ap.add_argument("--audio", help="Approved narration MP3/WAV")
    ap.add_argument("--output", default="output/factxgalaxy-flow-short.mp4")
    args=ap.parse_args()
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise SystemExit("FFmpeg not found.")
    brief=json.loads(Path(args.brief).read_text(encoding="utf-8"))
    scenes=brief.get("scenes") or []
    if not scenes: raise SystemExit("Brief must contain scenes.")
    clips=Path(args.clips); out=Path(args.output); out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fxg-flow-") as td:
        td=Path(td); parts=[]
        for i,scene in enumerate(scenes,1):
            src=clips/f"scene-{i:02d}.mp4"
            if not src.is_file(): raise SystemExit(f"Missing Flow export: {src}")
            duration=max(3,int(scene.get("duration_seconds",5)))
            overlay=td/f"caption-{i:02d}.png"; caption_png(scene.get("caption",scene.get("text","")),overlay)
            part=td/f"part-{i:02d}.mp4"
            # Center-crop to vertical 9:16, normalize fps/audio-free video, burn reviewed Hindi caption.
            vf=("scale=1080:1920:force_original_aspect_ratio=increase,"
                "crop=1080:1920,fps=30,format=yuv420p")
            run([ffmpeg,"-y","-i",str(src),"-loop","1","-i",str(overlay),
                 "-filter_complex",f"[0:v]{vf}[base];[base][1:v]overlay=0:0:shortest=1[v]",
                 "-map","[v]","-an","-t",str(duration),"-c:v","libx264","-preset","medium",
                 "-crf","20","-movflags","+faststart",str(part)])
            parts.append(part)
        listing=td/"concat.txt"
        listing.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts),encoding="utf-8")
        silent=td/"joined.mp4"
        run([ffmpeg,"-y","-f","concat","-safe","0","-i",str(listing),"-c","copy",str(silent)])
        if args.audio:
            run([ffmpeg,"-y","-i",str(silent),"-i",args.audio,"-map","0:v:0","-map","1:a:0",
                 "-c:v","copy","-af","loudnorm=I=-14:TP=-1.5:LRA=11,apad",
                 "-shortest","-c:a","aac","-b:a","160k","-movflags","+faststart",str(out)])
        else:
            shutil.copy2(silent,out)
            print("WARNING: no narration audio supplied.")
    print(f"Created Flow-based short: {out}")

if __name__=="__main__": main()
