"""Check real local Studio model endpoints with synthetic data only. No account or publication."""
import argparse
import io
import sys
import tempfile
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import studio_render as renderer


def validate_video(raw):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"probe.mp4"
        path.write_bytes(raw)
        frames,duration=imageio_ffmpeg.count_frames_and_secs(str(path))
        if frames<2 or not 0<duration<=15.1:
            raise ValueError("Expected a playable reel")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image",action="store_true",help="Run local image generation and editing")
    parser.add_argument("--video",action="store_true",help="Run the configured local video adapter")
    args=parser.parse_args()
    project=dict(kind="Reel",engine="Synthetic",source_type="",title="Blue hills",look="Indigo",
                 brief="Sunrise over hills\nA distant lake",motion="Zoom",pace=2,captions=True,start_at=0)
    clip=renderer.render(project,[])[0][1]
    validate_video(clip)
    print("Local two-scene reel decoded")
    if args.image:
        picture=None
        for mode in ("image","restyle"):
            project_image=dict(project,kind="Poster",engine="AI",brief="Blue hills",motion="Still",
                               generation=mode,instruction="Watercolor")
            picture=renderer.render(project_image,[picture] if mode=="restyle" else [])[0][1]
            with Image.open(io.BytesIO(picture)) as im:
                im.verify()
            print("Verified",mode)
    if args.video:
        for mode in ("video","video_edit"):
            video=dict(project,engine="AI",generation=mode,motion="Still",captions=True,
                       source_type="video/mp4" if mode=="video_edit" else "")
            validate_video(renderer.render(video,[clip] if mode=="video_edit" else [])[0][1])
            print("Verified",mode)


if __name__=="__main__":
    main()
