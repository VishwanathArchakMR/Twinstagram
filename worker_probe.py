"""Per-container progress signal. The fleet-wide SQL pulse cannot identify a stuck replica."""
import os
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

MARKER=Path("/tmp/twinstagram-worker.pulse")


def beat(path=MARKER):
    with NamedTemporaryFile(dir=path.parent,mode="w",delete=False) as temp:
        temp.write(str(time.monotonic()))
    os.replace(temp.name,path)


def healthy(path=MARKER):
    try:
        return 0<=time.monotonic()-float(path.read_text())<120
    except (OSError,ValueError):
        return False


if __name__=="__main__":
    raise SystemExit(0 if healthy() else 1)
