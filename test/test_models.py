import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from lib.models.cache import prepare, select_gguf
from lib.models.descriptor import Model
from lib.models.plan import Launch, allocate


class Models(unittest.TestCase):
    def test_cached_shard_paths(self):
        files = [f"model-Q4_K_M-{n:05d}-of-00002.gguf" for n in (1, 2)]
        self.assertEqual(select_gguf(["mmproj.gguf", "model-Q2.gguf"] + files, ""), files)
        with self.assertRaises(ValueError):
            select_gguf(files[:1], "Q4_K_M")
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            blob = folder / "blob"
            blob.touch()
            for name in files:
                (folder / name).symlink_to(blob)
            model = Model("llama-server", "owner/model:q4_k_m", hf=True)

            def offline(repo, cache_dir, local_files_only):
                self.assertTrue(local_files_only)
                return str(folder)

            stub = SimpleNamespace(snapshot_download=offline, HfApi=None)
            with patch.dict(sys.modules, huggingface_hub=stub), patch.dict(os.environ, MLC_MODEL_DIR=d):
                result = prepare([Launch("local", model, [], {})], True)
                self.assertEqual(result[model], str(folder / files[0]))

    def test_port_conflicts(self):
        plans = [Launch(key, Model("ollama", key, 5001), [], {}) for key in ("a", "b")]
        with self.assertRaisesRegex(ValueError, "Port 5001"):
            allocate(plans, check=False)

    def test_only_fixed_backend_commands(self):
        for value in ("echo bad", "ollama run abc ; touch file", "llama-server -m a --host 0.0.0.0"):
            with self.assertRaises(ValueError):
                Model.parse(value)
