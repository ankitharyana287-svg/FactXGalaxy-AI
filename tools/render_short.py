#!/usr/bin/env python3
"""Render an animated vertical science short with Devanagari text and captions."""
import argparse, json, math, shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features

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
        return ImageFont.truetype(p, size, layout_engine=ImageFont.Layout.RAQM)
    raise RuntimeError("Required Hindi/Latin font not found. Install fonts-noto-core and fonts-dejavu-core.")

def font_for_run(run, size, bold=False):
    has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in run)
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
        return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    raise RuntimeError("Required Hindi/Latin font not found.")

def text_runs(text):
    text = str(text)
    if not text: return []
    runs=[]; current=text[0]; is_dev="\u0900" <= text[0] <= "\u097f"
    for ch in text[1:]:
      dev="\u0900" <= ch <= "\u097f"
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
    # Premium science-motion-graphics frame: layered midnight gradient,
    # soft orbital glow, restrained particles, clear title and captions.
    im=Image.new("RGB",(W,H))
    px=im.load()
    for y in range(H):
      t=y/(H-1)
      col=(int(5+8*t),int(10+9*t),int(25+24*t))
      for x in range(W):
        glow=max(0,1-math.sqrt(((x-390)/520)**2+((y-180)/680)**2))
        px[x,y]=(min(255,col[0]+int(8*glow)),min(255,col[1]+int(19*glow)),min(255,col[2]+int(35*glow)))
    d=ImageDraw.Draw(im,"RGBA")
    # Fine orbital rings and drifting stars create depth without distracting.
    drift=phase*8
    for i in range(34):
      x=(i*97+int(drift*(1 if i%2 else -1)))%W
      y=(i*173+41)%H
      rad=1+(i%3)
      alpha=65+(i%4)*20
      d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=(130,205,255,alpha))
    d.ellipse((315,-195,675,165),outline=(70,155,220,42),width=2)
    d.ellipse((-210,690,165,1065),outline=(145,110,255,36),width=2)
    # Top brand strip
    d.rounded_rectangle((28,26,512,78),radius=18,fill=(9,19,39,220),outline=(72,128,190,105),width=1)
    draw_text(d,(48,40),brand,23,CYAN,True)
    d.rounded_rectangle((397,42,488,62),radius=9,fill=(20,48,75,220),outline=(80,180,220,100),width=1)
    draw_text(d,(412,43),"SCIENCE",13,WHITE,True)
    kind=scene.get("visual_type","dna")
    draw_visual(d,kind,phase)
    # Soft frame around the central visual stage
    d.rounded_rectangle((32,105,508,490),radius=34,outline=(82,139,195,75),width=2)
    title=scene.get("text","")
    title_font=load_font(35,True,title)
    lines=wrap(d,title,title_font,450)[:3]
    yy=535-(len(lines)*49)//2
    for line in lines:
      centered(d,line,yy,title_font,WHITE); yy+=49
    # Accent divider
    d.rounded_rectangle((205,650,335,655),radius=3,fill=(80,220,255,190))
    # Caption panel
    d.rounded_rectangle((25,770,515,916),radius=25,fill=(8,17,35,235),outline=(70,115,170,130),width=2)
    d.rounded_rectangle((45,790,51,895),radius=3,fill=(80,220,255,230))
    caption_text=scene.get("caption",title)
    cap_font=load_font(27,True,caption_text)
    caps=wrap(d,caption_text,cap_font,420)[:2]
    cy=813 if len(caps)==1 else 800
    for line in caps:
      centered(d,line,cy,cap_font,WHITE); cy+=40
    # Cinematic vignette
    overlay=Image.new("RGBA",(W,H),(0,0,0,0)); od=ImageDraw.Draw(overlay)
    for inset in range(0,100,8):
      alpha=max(0,18-int(inset*.16))
      od.rectangle((inset,inset,W-inset,H-inset),outline=(0,0,0,alpha),width=8)
    im=Image.alpha_composite(im.convert("RGBA"),overlay).convert("RGB")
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
    if args.audio:
      audio=Path(args.audio)
      if not audio.is_file(): raise SystemExit(f"Audio file not found: {audio}")
      ffprobe=shutil.which("ffprobe")
      if not ffprobe: raise SystemExit("ffprobe not found; cannot safely fit video length to narration.")
      probe=subprocess.run([ffprobe,"-v","error","-show_entries","format=duration",
        "-of","default=noprint_wrappers=1:nokey=1",str(audio)],
        capture_output=True,text=True,check=True)
      audio_seconds=float(probe.stdout.strip())
      target_total=max(total,math.ceil(audio_seconds))
      if target_total > 90:
        raise SystemExit(f"Narration is {audio_seconds:.1f}s; Shorts target is at most 90s. Shorten the voiceover.")
      if target_total > len(scenes)*15:
        raise SystemExit(
          f"Narration needs {target_total}s but {len(scenes)} scenes can cover at most "
          f"{len(scenes)*15}s. Add scenes or shorten the voiceover; audio will not be cut."
        )
      if target_total > total:
        ideal=[d*target_total/total for d in durations]
        durations=[max(3,min(15,int(math.floor(x)))) for x in ideal]
        while sum(durations) < target_total:
          eligible=[i for i,d in enumerate(durations) if d < 15]
          if not eligible: raise SystemExit("Unable to fit narration within scene duration limits.")
          i=max(eligible,key=lambda j:(ideal[j]-durations[j],ideal[j]))
          durations[i]+=1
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
