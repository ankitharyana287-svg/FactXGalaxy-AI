#!/usr/bin/env python3
"""Render an animated vertical science short with Devanagari text and captions."""
import argparse, json, math, shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 540, 960, 12
BG=(8,13,29); WHITE=(247,249,255); CYAN=(80,220,255); PURPLE=(174,132,255); MUTED=(190,204,226)

def load_font(size, bold=False, text=""):
    # Noto Devanagari covers Hindi but not every Latin glyph on all runners.
    # Use DejaVu for Latin-only labels and Noto for Devanagari text.
    has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in str(text))
    if has_devanagari:
      names = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Regular.ttf",
      ]
    else:
      names = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
      ]
    for p in names:
      if Path(p).exists():
        try: return ImageFont.truetype(p, size, layout_engine=ImageFont.Layout.RAQM)
        except Exception: return ImageFont.truetype(p, size)
    raise RuntimeError("Required Hindi/Latin font not found. Install fonts-noto-core and fonts-dejavu-core.")

def font_for_run(run, size, bold=False):
    has_devanagari = any("\\u0900" <= ch <= "\\u097f" for ch in run)
    if has_devanagari:
      paths = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Regular.ttf",
      ]
    else:
      paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
      ]
    for path in paths:
      if Path(path).exists():
        try: return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
        except Exception: return ImageFont.truetype(path, size)
    raise RuntimeError("Required Hindi/Latin font not found.")

def text_runs(text):
    text = str(text)
    if not text: return []
    runs=[]; current=text[0]; is_dev="\\u0900" <= text[0] <= "\\u097f"
    for ch in text[1:]:
      dev="\\u0900" <= ch <= "\\u097f"
      if dev == is_dev:
        current += ch
      else:
        runs.append((current,is_dev)); current=ch; is_dev=dev
    runs.append((current,is_dev))
    return runs

def measure_text(draw, text, size, bold=False):
    total=0
    for run,_ in text_runs(text):
      font=font_for_run(run,size,bold)
      total += draw.textlength(run,font=font)
    return total

def draw_text(draw, xy, text, size, fill, bold=False):
    x,y=xy
    for run,_ in text_runs(text):
      font=font_for_run(run,size,bold)
      draw.text((x,y),run,font=font,fill=fill)
      x += draw.textlength(run,font=font)

def wrap(draw, text, font, width):
    words=str(text).split(); lines=[]; line=""
    size=getattr(font,"size",35); bold=True
    for word in words:
      test=(line+" "+word).strip()
      if line and measure_text(draw,test,size,bold) > width:
        lines.append(line); line=word
      else: line=test
    if line: lines.append(line)
    return lines

def centered(draw, text, y, font, fill, width=W):
    size=getattr(font,"size",35)
    text_width=measure_text(draw,text,size,True)
    draw_text(draw,((width-text_width)/2,y),text,size,fill,True)

def dna(draw, cx, cy, scale, phase):
    for j in range(34):
      t=j/33
      y=cy+(t-.5)*scale*2.2
      x1=cx+math.sin(t*math.pi*5+phase)*scale*.55
      x2=cx-math.sin(t*math.pi*5+phase)*scale*.55
      col=CYAN if j%2==0 else PURPLE
      draw.line((x1,y,x2,y),fill=(90,130,190),width=2)
      draw.ellipse((x1-5,y-5,x1+5,y+5),fill=col)
      draw.ellipse((x2-5,y-5,x2+5,y+5),fill=(210,170,255))
    for side,col in [(1,CYAN),(-1,PURPLE)]:
      pts=[]
      for k in range(100):
        t=k/99; pts.append((cx+side*math.sin(t*math.pi*5+phase)*scale*.55,cy+(t-.5)*scale*2.2))
      draw.line(pts,fill=col,width=5)

def draw_visual(draw, kind, phase):
    pulse=1+0.045*math.sin(phase*2)
    if kind in ("cell","packing"):
      r=int(165*pulse)
      draw.ellipse((W//2-r,245-r,W//2+r,245+r),outline=(70,180,220),width=7)
      draw.ellipse((W//2-r+16,245-r+16,W//2+r-16,245+r-16),outline=(35,90,130),width=3)
      nr=int(67*pulse)
      draw.ellipse((W//2-nr,245-nr,W//2+nr,245+nr),fill=(71,46,126),outline=PURPLE,width=6)
      if kind=="packing":
        dna(draw,W//2,245,27,phase*1.4)
      else:
        for i in range(8):
          a=phase+i*math.pi/4
          x=W//2+int(math.cos(a)*115); y=245+int(math.sin(a)*115)
          draw.ellipse((x-7,y-7,x+7,y+7),fill=CYAN)
    elif kind=="dna":
      dna(draw,W//2,280,85,phase*1.4)
    elif kind=="venus":
      # Stylized Venus-like planet with a slow retrograde rotation cue.
      r=int(142*pulse)
      draw.ellipse((W//2-r,155,W//2+r,155+2*r),fill=(178,116,75),outline=(255,205,145),width=7)
      for j in range(5):
        y=205+j*48+int(5*math.sin(phase+j))
        draw.arc((W//2-r+12,y-28,W//2+r-12,y+42),190,350,fill=(235,177,119),width=7)
      draw.arc((95,95,445,475),205,330,fill=CYAN,width=5)
      draw.polygon([(120,135),(101,163),(137,158)],fill=CYAN)
    elif kind=="moon":
      r=int(137*pulse)
      draw.ellipse((W//2-r,140,W//2+r,140+2*r),fill=(194,199,210),outline=WHITE,width=5)
      for x,y,rr in [(215,235,20),(305,330,28),(235,405,14),(330,205,12)]:
        draw.ellipse((x-rr,y-rr,x+rr,y+rr),fill=(130,140,158))
      draw.arc((55,110,485,480),205,335,fill=CYAN,width=5)
      draw.polygon([(430,140),(455,157),(425,165)],fill=CYAN)
      draw.ellipse((65,495,110,540),outline=PURPLE,width=5)
      draw.ellipse((425,495,470,540),outline=PURPLE,width=5)
      draw.line((115,518,420,518),fill=(100,145,195),width=3)
    elif kind=="octopus":
      cx,cy=W//2,270
      # Simple educational octopus silhouette, not a species-specific depiction.
      draw.ellipse((cx-78,cy-88,cx+78,cy+82),fill=(150,105,205),outline=(220,190,255),width=6)
      for i in range(8):
        a=math.pi+i*math.pi/7
        x1=cx+int(math.cos(a)*58); y1=cy+int(math.sin(a)*62)
        x2=cx+int(math.cos(a)*150); y2=cy+int(math.sin(a)*150)
        draw.line((x1,y1,x2,y2),fill=(174,132,255),width=13)
        draw.ellipse((x2-7,y2-7,x2+7,y2+7),fill=(225,205,255))
      for x in (cx-28,cx+28):
        draw.ellipse((x-9,cy-18,x+9,cy+1),fill=WHITE)
      for x,y in [(cx-28,cy+45),(cx+28,cy+45),(cx,cy+72)]:
        draw.ellipse((x-17,y-17,x+17,y+17),fill=(255,112,155))
    elif kind=="factcheck":
      # Animated verification ring and source cards
      r=int(115+8*math.sin(phase*2))
      draw.ellipse((W//2-r,115,W//2+r,115+2*r),outline=CYAN,width=8)
      draw.line((W//2-48,220,W//2-8,260,W//2+65,165),fill=(120,245,180),width=13)
      for i in range(3):
        y=430+i*62
        draw.rounded_rectangle((95,y,445,y+42),radius=12,fill=(25,42,70),outline=(65,100,145),width=2)
        draw.ellipse((115,y+13,131,y+29),fill=CYAN if i==0 else PURPLE)
        draw.rounded_rectangle((150,y+15,395,y+25),radius=5,fill=(90,120,160))
    else:
      dna(draw,W//2,250,52,phase)

def make_frame(scene, brand, phase, out):
    im=Image.new("RGB",(W,H),BG); d=ImageDraw.Draw(im)
    # soft orbital backdrop
    d.ellipse((350+int(12*math.sin(phase)), -160, 680, 170),fill=(17,34,66))
    d.ellipse((-180,690,170,1040),fill=(25,22,65))
    draw_text(d,(42,38),brand,24,CYAN,True)
    kind=scene.get("visual_type","dna")
    draw_visual(d,kind,phase)
    title=scene.get("text","")
    title_font=load_font(35,True,title)
    lines=wrap(d,title,title_font,450)[:3]
    yy=520-(len(lines)*48)//2
    for line in lines:
      centered(d,line,yy,title_font,WHITE); yy+=48
    # Captions: concise scene caption stays in sync with the scene's narration section.
    d.rounded_rectangle((26,790,514,912),radius=24,fill=(18,28,49),outline=(64,94,135),width=2)
    caption_text=scene.get("caption",title)
    cap_font=load_font(27,True,caption_text)
    caps=wrap(d,caption_text,cap_font,430)[:2]
    cy=815 if len(caps)==1 else 800
    for line in caps:
      centered(d,line,cy,cap_font,WHITE); cy+=39
    im.save(out)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("brief"); ap.add_argument("--audio"); ap.add_argument("--output")
    args=ap.parse_args()
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise SystemExit("FFmpeg not found.")
    brief=json.loads(Path(args.brief).read_text(encoding="utf-8"))
    scenes=brief.get("scenes") or []
    if not scenes: raise SystemExit("Brief needs a non-empty scenes list.")
    durations=[max(3,int(s.get("duration_seconds",5))) for s in scenes]
    total=sum(durations)
    safe="".join(c.lower() if c.isalnum() else "-" for c in brief.get("title","short")).strip("-")
    out=Path(args.output or f"output/{safe}/final-video.mp4"); out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fxg-") as td:
      td=Path(td); n=0
      for scene,duration in zip(scenes,durations):
        for frame in range(duration*FPS):
          make_frame(scene,brief.get("brand","Fact.xGalaxy"),frame/FPS,td/f"frame_{n:05d}.png"); n+=1
      silent=td/"silent.mp4"
      subprocess.run([ffmpeg,"-y","-framerate",str(FPS),"-i",str(td/"frame_%05d.png"),
        "-vf","scale=1080:1920:flags=lanczos,format=yuv420p","-r","30","-c:v","libx264",
        "-preset","medium","-crf","21","-an",str(silent)],check=True)
      if args.audio:
        audio=Path(args.audio)
        if not audio.is_file(): raise SystemExit(f"Audio file not found: {audio}")
        # Trim long dead air, add a very quiet generated ambient bed, and normalize for Shorts.
        filt="[1:a]silenceremove=start_periods=1:start_duration=0.15:start_threshold=-48dB:stop_periods=-1:stop_duration=0.45:stop_threshold=-48dB,asetpts=PTS-STARTPTS,volume=1.0[voice];sine=frequency=92:sample_rate=44100,volume=0.018,lowpass=f=180[bed];[voice][bed]amix=inputs=2:duration=longest,loudnorm=I=-14:TP=-1.5:LRA=11,apad[a]"
        subprocess.run([ffmpeg,"-y","-i",str(silent),"-i",str(audio),"-filter_complex",filt,
          "-map","0:v:0","-map","[a]","-c:v","copy","-c:a","aac","-b:a","160k",
          "-t",str(total),"-movflags","+faststart",str(out)],check=True)
      else:
        shutil.copy2(silent,out)
        print("WARNING: no narration audio supplied.")
    print(f"Created: {out} ({W*2}x{H*2}, 30 fps, {total}s)")

if __name__=="__main__": main()
