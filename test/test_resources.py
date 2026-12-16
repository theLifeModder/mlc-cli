import io
import os
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from lib.resources import darwin, linux
from lib.resources.monitor import Monitor
from lib.resources.platforms import memory_provider


class ResourceTests(unittest.TestCase):
    def test_cgroup_reclaim_and_working_set(self):
        with TemporaryDirectory() as tmp, patch("psutil.virtual_memory",
                return_value=SimpleNamespace(total=1000, available=500)):
            root = Path(tmp)
            (root / "memory.max").write_text("100")
            (root / "memory.current").write_text("99")
            (root / "memory.stat").write_text("inactive_file 10\n")
            self.assertEqual(linux.memory_usage(root), 89)
            (root / "memory.max").write_text("max")
            self.assertEqual(linux.memory_usage(root), 50)

    def test_darwin_dispatch(self):
        with patch("platform.system", return_value="Darwin"), patch("psutil.virtual_memory",
                return_value=SimpleNamespace(total=100, available=25)):
            provider = memory_provider()
            self.assertIs(provider, darwin.memory_usage)
            self.assertEqual(provider(), 75)

    def test_warning_throttle_and_critical_stop(self):
        env = {"MLC_MEMORY_WARN": "85", "MLC_MEMORY_STOP": "95", "MLC_MAX_RSS_MB": "0"}
        with patch.dict(os.environ, env), patch("psutil.cpu_percent", return_value=5):
            guard = Monitor()
            out = io.StringIO()
            with redirect_stderr(out):
                guard.memory = lambda: 85
                for _ in range(2):
                    guard.check([], force=True)
                guard.memory = lambda: 95
                with self.assertRaisesRegex(RuntimeError, "memory limit"):
                    guard.check([], force=True)
            self.assertEqual(out.getvalue().count("resource warning"), 1)

    def test_invalid_thresholds(self):
        with patch.dict(os.environ, MLC_MEMORY_WARN="90", MLC_MEMORY_STOP="85"):
            with self.assertRaises(ValueError):
                Monitor()
