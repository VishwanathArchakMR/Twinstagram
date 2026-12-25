"""Bounded ClamAV INSTREAM client for private, operator-controlled networks."""
import os
import socket
import struct

from fastapi import HTTPException

import runtime


def check(raw):
    host=os.getenv("TWIN_CLAMD_HOST")
    if not host and not runtime.PRODUCTION:
        return
    if host:
        try:
            with socket.create_connection((host,3310),timeout=4) as sock:
                sock.sendall(b"zINSTREAM\0")
                for start in range(0,len(raw),65536):
                    chunk=raw[start:start+65536]
                    sock.sendall(struct.pack("!I",len(chunk))+chunk)
                sock.sendall(b"\0"*4)
                reply=sock.makefile("rb").read(1024).rstrip(b"\0\n")
                if reply==b"stream: OK":
                    return
                if reply.endswith(b" FOUND"):
                    raise HTTPException(422,"Attachment rejected")
        except OSError:
            pass
    raise HTTPException(503,"File scanner unavailable")
