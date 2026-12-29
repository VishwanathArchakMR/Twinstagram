import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from worker_probe import beat,healthy


class Progress(unittest.TestCase):
    def test_only_recent_success_is_ready(self):
        with tempfile.TemporaryDirectory() as folder,patch("worker_probe.time.monotonic",return_value=500):
            path=Path(folder)/"worker"
            self.assertFalse(healthy(path))
            for bad in ("not-ready","380","501","nan","inf"):
                path.write_text(bad)
                self.assertFalse(healthy(path))
            beat(path)
            self.assertTrue(healthy(path))
