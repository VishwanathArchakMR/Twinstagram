"""Private image staging. Only freshly re-encoded JPEGs may be served."""
import io
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field



class Upload(BaseModel):
    mime: Literal["image/jpeg", "image/png"]
    size: int = Field(gt=0, le=5*1024*1024)


def client():
    if not os.getenv("TWIN_BUCKET"):
        raise HTTPException(503, "Image storage disabled")
    import boto3
    from botocore.config import Config
    return boto3.client("s3",config=Config(signature_version="s3v4")),os.environ["TWIN_BUCKET"]


def reserve(db,user,uid,data):
    s3,bucket=client()
    ticket=s3.generate_presigned_post(
        bucket, "quarantine/"+uid, Fields={"Content-Type":data.mime},
        Conditions=[{"Content-Type":data.mime},["content-length-range",data.size,data.size]],
        ExpiresIn=300)
    with db:
        db.execute("INSERT INTO uploads(id,owner,mime,bytes) VALUES(?,?,?,?)",
                   (uid,user,data.mime,data.size))
    return {"id":uid,"upload":ticket}


def clean_image(data,mime):
    import scanning
    scanning.check(data)
    from PIL import Image, UnidentifiedImageError
    try:
        with Image.open(io.BytesIO(data),formats=["JPEG","PNG"]) as im:
            if im.width*im.height>12_000_000 or Image.MIME[im.format]!=mime:
                raise ValueError()
            im.load()
            out=io.BytesIO()
            clean=im.convert("RGB")
            clean.info.clear()
            clean.save(out,format="JPEG",quality=88)
            return out.getvalue()
    except (OSError,ValueError,UnidentifiedImageError,Image.DecompressionBombError) as exc:
        raise HTTPException(422,"Invalid or oversized image") from exc


def finish(db,user,uid):
    row=db.execute("""SELECT * FROM uploads WHERE id=? AND owner=? AND state='pending'
                    AND created>unixepoch()-900""",(uid,user)).fetchone()
    if not row:
        raise HTTPException(404,"Upload unavailable")
    s3,bucket=client()
    from botocore.exceptions import ClientError
    try:
        obj=s3.get_object(Bucket=bucket,Key="quarantine/"+uid)
    except ClientError as exc:
        if exc.response["Error"]["Code"] in ("NoSuchKey","404"):
            raise HTTPException(409,"Upload the file first") from exc
        raise
    stream=obj["Body"]
    try:
        if obj["ContentType"]!=row["mime"] or obj["ContentLength"]!=row["bytes"]:
            raise HTTPException(422,"Unexpected object metadata")
        payload=clean_image(stream.read(row["bytes"]+1),row["mime"])
    finally:
        stream.close()
    # A second finalizer cannot replace a previously approved object.
    with db:
        if not db.execute("UPDATE uploads SET state='ready' WHERE id=? AND state='pending'",(uid,)).rowcount:
            raise HTTPException(409,"Already processed")
        s3.put_object(Bucket=bucket,Key="clean/"+uid+".jpg",Body=payload,ContentType="image/jpeg")
    s3.delete_object(Bucket=bucket,Key="quarantine/"+uid)
    return {"id":uid,"state":"ready"}


def download(db,user,uid):
    if not db.execute("SELECT 1 FROM uploads WHERE id=? AND owner=? AND state='ready'",
                      (uid,user)).fetchone():
        raise HTTPException(404,"Image unavailable")
    key="clean/"+uid+".jpg"
    host=os.getenv("TWIN_CDN_HOST")
    if host:
        from botocore.signers import CloudFrontSigner
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        private=serialization.load_pem_private_key(Path(os.environ["TWIN_CDN_KEY"]).read_bytes(),None)
        signer=CloudFrontSigner(os.environ["TWIN_CDN_KEY_ID"],
            lambda message: private.sign(message,padding.PKCS1v15(),hashes.SHA256()))
        signed=signer.generate_presigned_url("https://"+host+"/"+key,
            date_less_than=datetime.now(timezone.utc)+timedelta(seconds=60))
        return {"url":signed+"&Hash-Algorithm=SHA256"}
    s3,bucket=client()
    return {"url":s3.generate_presigned_url("get_object",
        Params={"Bucket":bucket,"Key":key},ExpiresIn=60)}


def check_photo(db,user,uid):
    import operations
    from trust import ensure
    ensure(operations.enabled(db,user,"photos"),403)
    ensure(db.execute("SELECT 1 FROM uploads WHERE id=? AND owner=? AND state='ready'",(uid,user)).fetchone())


def attach(db,user,post,data):
    if data.photo:
        from trust import ensure
        ensure(data.alt.strip(),422)
        check_photo(db,user,data.photo)
        db.execute("INSERT INTO post_photos VALUES(?,?,?,?)",(post,user,data.photo,data.alt.strip()))


def read_clean(uid):
    from fastapi import Response
    s3,bucket=client()
    obj=s3.get_object(Bucket=bucket,Key="clean/"+uid+".jpg")
    try:
        return Response(obj["Body"].read(),media_type="image/jpeg")
    finally:
        obj["Body"].close()


def upload(db,user,uid,mime,raw):
    from trust import ensure
    import operations
    ensure(operations.enabled(db,user,"photos"),403)
    ensure(mime in ("image/jpeg","image/png"),422)
    payload=clean_image(raw,mime)
    s3,bucket=client()
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(db.execute("SELECT count(*) FROM uploads WHERE owner=? AND created>unixepoch()-3600",(user,)).fetchone()[0]<20,429)
        db.execute("INSERT INTO uploads(id,owner,mime,bytes,state) VALUES(?,?,?,?,'ready')",
                   (uid,user,mime,len(raw)))
        s3.put_object(Bucket=bucket,Key="clean/"+uid+".jpg",Body=payload,ContentType="image/jpeg")
    return {"id":uid}
