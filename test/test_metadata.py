"""Offline end-to-end checks for catalog registration and metadata sources."""
import json
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lib.models.metadata.gguf import file_info
from src.controller import Request, dispatch
from src.storage import ROOT, Store


def sample(path):
    def string(text):
        raw = text.encode()
        return struct.pack("<Q", len(raw)) + raw

    with path.open("wb") as stream:
        stream.write(struct.pack("<4sIQQ", b"GGUF", 3, 0, 5))
        stream.write(string("tokenizer.ggml.tokens") + struct.pack("<IIQ", 9, 8, 400))
        stream.write(string("token") * 400)
        stream.write(string("general.architecture") + struct.pack("<I", 8) + string("llama"))
        stream.write(string("llama.context_length") + struct.pack("<II", 4, 8192))
        stream.write(string("general.file_type") + struct.pack("<II", 4, 15))
        stream.write(string("general.description") + struct.pack("<I", 8) + string("One\nTwo"))


class Metadata(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        env = patch.dict(os.environ, MLC_DATA_DIR=str(self.work / "tables"),
                         MLC_SCHEMA=str(ROOT / "data/API/schema.json"),
                         MLC_MODEL_DIR=str(self.work), MLC_METADATA_OFFLINE="1")
        env.start()
        self.addCleanup(env.stop)
        self.store = Store()
        self.settings = dict(largs=(), oargs=(), mcp=())

    def add(self, key, model, ollama=False, hf=False):
        params = dict(name=key, model=str(model), port=None, llama=not ollama,
                      ollama=ollama, hf=hf, owner=None, **self.settings)
        dispatch(Request("llm add", params))

    def test_local_model_shared_by_launchers_and_file(self):
        path = self.work / "renamed.gguf"
        sample(path)
        self.add("small", path)
        self.add("again", path)
        dispatch(Request("llm srv", dict(name="bare", members=[str(path)], remove=False,
                                         **self.settings)))
        self.assertEqual(len(self.store.rows("models")), 1)
        self.assertEqual(self.store.lookup("launchers.again.model-id"), "small")
        row = self.store.lookup("models.small")
        self.assertEqual(row["context-length"], "8192")
        self.assertEqual(row["quantization"], "Q4_K_M")
        self.assertEqual(row["description"], "One\nTwo")
        self.assertEqual(row["size-bytes"], str(path.stat().st_size))
        self.assertFalse(row["run-requirements"])
        with self.assertRaises(ValueError):
            self.add("again", self.work / "bad.gguf")
        self.assertEqual(len(self.store.rows("models")), 1)

    def test_shards_and_incomplete_headers(self):
        names = [self.work / f"m-{k:05d}-of-00002.gguf" for k in (1, 2)]
        for path in names:
            path.write_bytes(b"GGUF")
        self.assertEqual(file_info(names[0])["size-bytes"], "8")

    def test_ollama_disk_layouts_and_anonymous_files(self):
        root = self.work / "ollama"
        blobs = root / "blobs"
        blobs.mkdir(parents=True)
        sample(blobs / ("sha256-" + "a" * 64))
        (blobs / ("sha256-" + "b" * 64)).write_text('{"model_type":"7B"}')
        for layout, host in (("manifests", "registry.ollama.ai"), ("manifests-v2", "ollama.com")):
            path = root / layout / host / "library" / layout / "latest"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({
                "config": {"digest": "sha256:" + "b" * 64},
                "layers": [{"mediaType": "application/vnd.ollama.image.model",
                            "digest": "sha256:" + "a" * 64}]}))
            self.add(layout, layout, ollama=True)
            row = self.store.get("models", layout)
            self.assertEqual(row["parameters"], "7B")
            self.assertEqual(row["architecture"], "llama")
        local = self.work / "file.gguf"
        sample(local)
        dispatch(Request("llm srv", dict(name="bare", members=[str(local)], remove=False,
                                         **self.settings)))
        self.assertIn(str(local), [row["source"] for row in self.store.rows("models")])
