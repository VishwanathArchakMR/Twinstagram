"""Run API and JS handler checks with a disposable database."""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

os.chdir(Path(__file__).parent)
for variable in list(os.environ):
    if variable.startswith("TWIN_"):
        del os.environ[variable]
subprocess.run([sys.executable, "-m", "unittest", "-v"], check=True)
for script in Path("web").glob("*.js"):
    subprocess.run(["node", "--check", str(script)], check=True)
with tempfile.TemporaryDirectory() as temp:
    origin = "http://127.0.0.1:8123"
    env = dict(os.environ, TWIN_DB=str(Path(temp)/"test.sqlite"), TWIN_MODEL="", TEST_ORIGIN=origin)
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--port", "8123",
                                "--log-level", "warning"], env=env)
    try:
        for _ in range(60):
            if process.poll() is not None:
                raise RuntimeError("Server failed to start")
            try:
                with urllib.request.urlopen(origin,timeout=1) as res:
                    assert b"Twinstagram" in res.read()
                break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError("Server not ready")
        subprocess.run(["node", "test_flow.cjs"], check=True, env=env, timeout=30)
    finally:
        process.terminate()
        process.wait()
