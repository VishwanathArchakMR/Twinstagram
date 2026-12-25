"""Bounded local artwork and silent vertical video renderer."""
import base64
import hashlib
import io
import os
import subprocess
import tempfile
from pathlib import Path

import httpx
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

import media

PALETTES={
    "Lagoon":("#083b43","#68dcbb","#e1fcac"),
    "Sunset":("#481d43","#fa7c65","#ffe4a7"),
    "Indigo":("#1c2257","#8d91fe","#abe6ff"),
    "Mono":("#1b2123","#aab7bc","#ffffff")
}


def ai_enabled():
    return os.getenv("TWIN_STUDIO_AI")=="1"


def generate(prompt):
    if not ai_enabled():
        raise ValueError("Image model disabled")
    # A single server-controlled loopback endpoint. No member uploads go to it.
    with httpx.stream("POST","http://127.0.0.1:7860/sdapi/v1/txt2img",trust_env=False,timeout=45,
                      json={"prompt":prompt,"width":512,"height":704,"steps":16,
                            "batch_size":1,"n_iter":1,"save_images":False}) as response:
        response.raise_for_status()
        buf=bytearray()
        for chunk in response.iter_bytes(65536):
            buf.extend(chunk)
            if len(buf)>6000000:
                raise ValueError("Image too large")
    import json
    raw=base64.b64decode(json.loads(buf)["images"][0],validate=True)
    return media.clean_image(raw,"image/png")


def frame(project,line,index,count,photo=None):
    w,h=(540,960) if project["kind"]=="Reel" else (720,900)
    bg,fg,accent=PALETTES[project["look"]]
    im=Image.new("RGB",(w,h),bg)
    d=ImageDraw.Draw(im)
    if photo:
        with Image.open(io.BytesIO(photo)) as src:
            crop=ImageOps.fit(ImageOps.exif_transpose(src).convert("RGB"),(w,h*3//5))
        crop=ImageOps.autocontrast(crop,cutoff=1)
        if project["look"]=="Mono":
            crop=ImageOps.grayscale(crop).convert("RGB")
        else:
            crop=ImageEnhance.Color(crop).enhance(1.15)
            crop=Image.blend(crop,Image.new("RGB",crop.size,fg),0.09)
        im.paste(crop,(0,0))
    else:
        seed=hashlib.sha256((project["title"]+line).encode()).digest()
        x,y=w//4+seed[0]*w//512, h//4
        for n in range(11,0,-1):
            r=n*24
            d.ellipse((x-r,y-r,x+r,y+r),outline=fg,width=3)
        d.ellipse((x-86,y-86,x+86,y+86),fill=accent)
        for n in range(4):
            points=[(0,h),(0,305+n*48)]
            points.extend((k*w//6,265+seed[n*6+k]//3+n*52) for k in range(1,7))
            points.append((w,h))
            d.polygon(points,fill=(fg,bg,accent,bg)[n])
    d.rectangle((0,h*3//5,w,h),fill=bg)
    def write(y,string,size,color):
        d.text((32,y),string,font=ImageFont.load_default(size=size),fill=color)
    def fit(text,y,height,initial,color):
        for size in range(initial,10,-1):
            font=ImageFont.load_default(size=size)
            lines=[]
            for word in text.split():
                if lines and font.getlength(lines[-1]+" "+word)<=w-64:
                    lines[-1]+=" "+word
                else:
                    lines.append("")
                    for ch in word:
                        if font.getlength(lines[-1]+ch)>w-64:
                            lines.append("")
                        lines[-1]+=ch
            step=int(size*1.24)
            if len(lines)*step<=height:
                for part in lines:
                    write(y,part,size,color)
                    y+=step
                return y
        raise ValueError("Caption too long")
    y=h*3//5
    write(y+18,f"TW   /   {index+1:02d}   OF   {count:02d}",17,accent)
    y=fit(project["title"],y+54,110,44,"white")+8
    fit(line,y,h-48-y,28,accent)
    write(h-35,"TWINSTAGRAM    /    SYNTHETIC" if project["engine"]!="Edited" else "TWINSTAGRAM    /    EDITED",14,fg)
    out=io.BytesIO()
    im.save(out,"JPEG",quality=90)
    return out.getvalue()


def movie(project,frames,clip):
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        out=root/"result.mp4"
        cmd=[imageio_ffmpeg.get_ffmpeg_exe(),"-nostdin","-v","error","-max_alloc","67108864",
             "-threads","1","-filter_threads","1","-protocol_whitelist","file"]
        if clip:
            source=root/"clip"
            source.write_bytes(clip)
            fmt="mov" if project["source_type"]=="video/mp4" else "matroska"
            cmd+=["-f",fmt,"-ss",str(project["start_at"]),"-i",str(source)]
            filters="fps=24,scale=540:960:force_original_aspect_ratio=increase,crop=540:960,setsar=1"
            filters+={"Mono":",hue=s=0","Lagoon":",eq=contrast=1.08:saturation=1.1",
                      "Indigo":",colorbalance=bs=.15","Sunset":",colorbalance=rs=.15"}[project["look"]]
            filters+=",fade=in:d=0.35"
        else:
            for i,raw in enumerate(frames):
                (root/f"{i}.jpg").write_bytes(raw)
            cmd+=["-framerate","1/3","-i",str(root/"%d.jpg")]
            filters="fps=24,fade=in:d=0.25,fade=out:st="+str(3*len(frames)-0.35)+":d=0.35"
        cmd+=["-map","0:v:0","-map_metadata","-1","-an","-sn","-dn","-t","15","-vf",filters,
              "-threads","2","-c:v","libx264","-pix_fmt","yuv420p","-preset","veryfast",
              "-b:v","950k","-maxrate","1200k","-bufsize","1800k","-movflags","+faststart",str(out)]
        subprocess.run(cmd,check=True,timeout=35,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if not 1000<=out.stat().st_size<=3500000:
            raise ValueError("No playable video")
        return out.read_bytes()


def render(project,sources):
    clip=project["source_type"].startswith("video/")
    if project["engine"]=="AI":
        sources=[generate(project["brief"])]
    lines=[s.strip() for s in project["brief"].splitlines() if s.strip()]
    size=max(len(lines),len(sources))
    if project["kind"]=="Poster":
        size=1
    frames=[] if clip else [frame(project,lines[i%len(lines)],i,size,sources[i%len(sources)] if sources else None)
                            for i in range(size)]
    if project["kind"]=="Reel":
        return [("video/mp4",movie(project,frames,sources[0] if clip else None))]
    return [("image/jpeg",raw) for raw in frames]
