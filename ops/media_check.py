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
