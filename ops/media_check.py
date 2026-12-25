"""Run S3-compatible API checks with an isolated Moto backend."""
import io
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from moto import mock_aws
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
for name in list(os.environ):
    if name.startswith("TWIN_"):
        del os.environ[name]
from test_app import account

with mock_aws(), patch.dict(os.environ,TWIN_BUCKET="twinstagram-test",AWS_DEFAULT_REGION="us-east-1"):
    import boto3
    s3=boto3.client("s3")
    s3.create_bucket(Bucket="twinstagram-test")
    a,b=account("image_owner"),account("other_user")
    def stage(data):
        row=a.post("/api/uploads",json={"mime":"image/png","size":len(data)}).json()
        assert "policy" in row["upload"]["fields"]
        s3.put_object(Bucket="twinstagram-test",Key=row["upload"]["fields"]["key"],
                      ContentType="image/png",Body=data)
        return "/api/uploads/"+row["id"]
    buf=io.BytesIO()
    Image.new("RGB",(10,10)).save(buf,format="PNG")
    path=stage(buf.getvalue())
    assert a.get(path).status_code==404
    assert b.post(path+"/finish").status_code==404
    assert a.post(path+"/finish").status_code==200
    assert b.get(path).status_code==404
    assert "/clean/" in a.get(path).json()["url"]
    bad=stage(b"<html>bad data</html>")
    assert a.post(bad+"/finish").status_code==422
    assert a.get(bad).status_code==404
    print("Mock S3 quarantine, re-encoding, access and rejection passed")
    cid=a.post("/api/circles",json=dict(title="Photo test")).json()["id"]
    code=a.get("/api/home").json()["circles"][0]["invite"]
    first=path.split("/")[-1]
    draft=dict(kind="Update",topic="A photo",body="Shared image",photo=first,alt="Tiny square")
    pid=a.post("/api/circles/"+cid+"/drafts",json=draft).raise_for_status().json()["id"]
    url="/api/photos/post/"+pid
    assert a.get(url).status_code==404
    a.post("/api/posts/"+pid+"/approve").raise_for_status()
    assert b.get(url).status_code==404
    b.post("/api/join",json=dict(code=code)).raise_for_status()
    assert b.get(url).content.startswith(b"\xff\xd8")
    assert b.post("/api/circles/"+cid+"/drafts",json=draft).status_code==404
    assert b.get("/api/social").json()["posts"][0]["photo"]=="Tiny square"
    uploaded=a.post("/api/photos",content=buf.getvalue(),headers={"Content-Type":"image/png"}).raise_for_status().json()["id"]
    a.put("/api/profile",json=dict(display="Maker",avatar=uploaded,cover=first)).raise_for_status()
    assert b.get("/api/photos/profile/image_owner/avatar").status_code==200
    story=a.post("/api/moments/"+cid,json=dict(title="Sky",kind="Story",body="Morning",photo=uploaded,alt="Sky")).raise_for_status().json()
    assert b.get("/api/photos/post/"+story["id"]).status_code==200
    b.post("/api/safety/block/image_owner").raise_for_status()
    assert b.get("/api/photos/profile/image_owner/avatar").status_code==404
    assert b.get(url).status_code==404
    print("Photo posts, stories, portraits and access revocation passed")
