"""Bounded local artwork and silent vertical video renderer."""
import base64
import hashlib
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

import media
import scanning

PALETTES={
    "Lagoon":("#083b43","#68dcbb","#e1fcac"),
    "Sunset":("#481d43","#fa7c65","#ffe4a7"),
    "Indigo":("#1c2257","#8d91fe","#abe6ff"),
    "Mono":("#1b2123","#aab7bc","#ffffff")
}


def ai_enabled():
    return os.getenv("TWIN_STUDIO_AI")=="1"


def video_enabled():
    return os.getenv("TWIN_STUDIO_VIDEO")=="1"


def inference(url,params,limit,timeout):
    with httpx.stream("POST",url,trust_env=False,timeout=timeout,json=params) as response:
        response.raise_for_status()
        buf=bytearray()
        for chunk in response.iter_bytes(65536):
            buf.extend(chunk)
            if len(buf)>limit:
                raise ValueError("Model output too large")
    return bytes(buf)


def generate(prompt,photo=None):
    if not ai_enabled():
        raise ValueError("Image model disabled")
    params=dict(prompt=prompt,width=512,height=704,steps=16,batch_size=1,n_iter=1,save_images=False)
    if photo:
        params.update(init_images=[base64.b64encode(photo).decode()],denoising_strength=0.4)
    path="img2img" if photo else "txt2img"
    buf=inference("http://127.0.0.1:7860/sdapi/v1/"+path,params,6000000,45)
    import json
    raw=base64.b64decode(json.loads(buf)["images"][0],validate=True)
    return media.clean_image(raw,"image/png")


def generate_video(project,source=None):
    if not video_enabled():
        raise ValueError("Video model disabled")
    params=dict(prompt=project.get("instruction") or project["brief"],seconds=project["pace"]*sum(bool(s.strip()) for s in project["brief"].splitlines()),
                width=540,height=960,audio=False)
    if source:
        params.update(mime=project["source_type"],source=base64.b64encode(source).decode())
    raw=inference("http://127.0.0.1:7861/v1/render",params,3500000,120)
    if raw[4:8]!=b"ftyp":
        raise ValueError("Expected MP4")
    scanning.check(raw)
    return raw


def subtitle(line,synthetic):
    overlay=Image.new("RGBA",(540,960))
    draw=ImageDraw.Draw(overlay)
    font=ImageFont.load_default(size=24)
    rows=[]
    for word in line.split():
        if rows and font.getlength(rows[-1]+" "+word)<444:
            rows[-1]+=" "+word
            continue
        rows.append("")
        for ch in word:
            if font.getlength(rows[-1]+ch)>444:
                rows.append("")
            rows[-1]+=ch
    y=830-32*len(rows)
    draw.rounded_rectangle((24,y-16,516,874),radius=18,fill=(10,19,31,215))
    for row in rows:
        draw.text((270,y),row,font=font,anchor="mt",fill="white")
        y+=32
    draw.text((270,840),"TWINSTAGRAM   /   "+("SYNTHETIC" if synthetic else "EDITED"),
              anchor="mt",font=ImageFont.load_default(size=14),fill="#99ead5")
    return overlay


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


def transcode(cmd,root):
    # Set limits before exec without using preexec_fn in a threaded server.
    if sys.platform.startswith("linux"):
        cmd=[sys.executable,"-I","-S","-c", """
import os,resource,sys
for kind,size in [(resource.RLIMIT_CORE,0),(resource.RLIMIT_CPU,30),
                  (resource.RLIMIT_FSIZE,3500000),(resource.RLIMIT_AS,1536*1024**2)]:
    hard=resource.getrlimit(kind)[1]
    value=size if hard==resource.RLIM_INFINITY else min(size,hard)
    resource.setrlimit(kind,(value,value))
os.execv(sys.argv[1],sys.argv[1:])
""",*cmd]
    env={k:os.environ[k] for k in ("SystemRoot","WINDIR") if k in os.environ}
    env.update(TMPDIR=str(root),HOME=str(root))
    subprocess.run(cmd,check=True,timeout=35,env=env,cwd=root,stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def movie(project,frames,clip):
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        out=root/"result.mp4"
        cmd=[imageio_ffmpeg.get_ffmpeg_exe(),"-nostdin","-v","error","-max_alloc","67108864",
             "-threads","1","-filter_threads","1","-protocol_whitelist","file"]
        pace=project.get("pace",3)
        mapping=["-map","0:v:0"]
        if clip:
            source=root/"clip"
            source.write_bytes(clip)
            fmt="mov" if project["source_type"]=="video/mp4" else "matroska"
            cmd+=["-f",fmt,"-ss",str(project["start_at"]),"-i",str(source)]
            filters="fps=24,scale=540:960:force_original_aspect_ratio=increase,crop=540:960,setsar=1"
            filters+={"Mono":",hue=s=0","Lagoon":",eq=contrast=1.08:saturation=1.1",
                      "Indigo":",colorbalance=bs=.15","Sunset":",colorbalance=rs=.15"}[project["look"]]
            filters+=",fade=in:d=0.35"
            if project.get("captions"):
                lines=[x.strip() for x in project["brief"].splitlines() if x.strip()]
                for i,line in enumerate(lines):
                    subtitle(line,project["engine"]!="Edited").save(root/f"caption{i}.png")
                cmd+=["-framerate",f"1/{pace}","-i",str(root/"caption%d.png"),"-filter_complex_threads","1",
                      "-filter_complex",f"[0:v]{filters}[base];[base][1:v]overlay=eof_action=repeat[out]"]
                mapping=["-map","[out]"]
                filters=""
        else:
            for i,raw in enumerate(frames):
                (root/f"{i}.jpg").write_bytes(raw)
            cmd+=["-framerate",f"1/{pace}","-i",str(root/"%d.jpg")]
            motion=project.get("motion","Still")
            filters="fps=24"
            if motion!="Still":
                ticks=pace*24
                t=f"mod(on,{ticks})/{ticks-1}"
                z=f"1+0.045*{t}" if motion=="Zoom" else "1.05"
                x="(iw-iw/zoom)/2" if motion=="Zoom" else f"(iw-iw/zoom)*{t}"
                filters=(f"scale=1080:1920,zoompan=z='{z}':x='{x}':y='(ih-ih/zoom)/2':"
                         f"d={ticks}:s=540x960:fps=24")
            filters+=f",fade=in:d=0.25,fade=out:st={pace*len(frames)-0.35}:d=0.35"
        if filters:
            cmd+=["-vf",filters]
        cmd+=mapping+["-map_metadata","-1","-an","-sn","-dn","-t","15",
              "-threads","2","-c:v","libx264","-pix_fmt","yuv420p","-preset","veryfast",
              "-b:v","950k","-maxrate","1200k","-bufsize","1800k","-movflags","+faststart",str(out)]
        transcode(cmd,root)
        if not 1000<=out.stat().st_size<=3500000:
            raise ValueError("No playable video")
        return out.read_bytes()


def render(project,sources):
    clip=project["source_type"].startswith("video/")
    lines=[s.strip() for s in project["brief"].splitlines() if s.strip()]
    mode=project.get("generation","standard")
    if mode in ("video","video_edit"):
        sources=[generate_video(project,sources[0] if mode=="video_edit" else None)]
        project=dict(project,source_type="video/mp4")
        clip=True
    elif mode=="image":
        sources=[generate((project.get("instruction","")+" "+line).strip()) for line in lines]
    elif mode=="restyle":
        sources=[generate(project.get("instruction") or project["brief"],sources[0])]
    size=max(len(lines),len(sources))
    if project["kind"]=="Poster":
        size=1
    frames=[] if clip else [frame(project,lines[i%len(lines)],i,size,sources[i%len(sources)] if sources else None)
                            for i in range(size)]
    if project["kind"]=="Reel":
        return [("video/mp4",movie(project,frames,sources[0] if clip else None))]
    return [("image/jpeg",raw) for raw in frames]
