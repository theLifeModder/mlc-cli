"""Publisher fixtures exercise the real catalog path without outbound requests."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lib.models.catalog import refresh, register
from lib.models.descriptor import Model
from lib.models.metadata import cards
from src.storage import ROOT, Store

README = """---
license: example
---
# Sample
## Model Description
Exact description.
Second line.
## Strengths
- Code completion
- Long documents
## Hardware Requirements
Use 8 GB RAM.
A GPU is optional.
"""

FILE = "Example-Q4_K_M.gguf"
INFO = {"id": "org/Example", "gguf": {"context_length": 8192, "architecture": "llama",
                                      "total": 1234}, "pipeline_tag": "text-generation",
        "tags": ["gguf", "region:us"], "cardData": {"types": ["chat"]},
        "siblings": [{"rfilename": FILE, "size": 42}, {"rfilename": "README.md"}]}


class PublisherTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        env = patch.dict(os.environ, MLC_DATA_DIR=str(self.path / "tables"),
                         MLC_SCHEMA=str(ROOT / "data/API/schema.json"), MLC_MODEL_DIR=temp.name,
                         MLC_METADATA_OFFLINE="0", HF_HUB_OFFLINE="0")
        env.start()
        self.addCleanup(env.stop)
        self.store = Store()
        self.hf = Model("llama-server", "org/Example:Q4_K_M", hf=True)

    def inspect(self, model, responses):
        with self.store.transaction(True):
            key = register(self.store, model, "first")
        with patch("lib.models.metadata.publisher.fetch", side_effect=responses) as request:
            refresh(self.store, model, online=True)
        return self.store.get("models", key), request

    def test_hf_publisher_fields_and_unavailable_retry(self):
        row, fetch = self.inspect(self.hf, [json.dumps(INFO), README])
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(row["description"], "Exact description.\nSecond line.")
        self.assertEqual(row["strengths"], ["Code completion", "Long documents"])
        self.assertEqual(row["types"], ["text-generation", "chat", "gguf"])
        self.assertEqual(row["run-requirements"], "Use 8 GB RAM.\nA GPU is optional.")
        self.assertEqual(row["parameters"], "1234")
        self.assertEqual(row["size-bytes"], "42")
        self.assertTrue(row["download-url"].endswith("/resolve/main/" + FILE))
        self.assertEqual(row["quantization"], "Q4_K_M")
        self.assertEqual(self.inspect(self.hf, ["bad JSON"])[0], row)
        self.assertEqual(self.inspect(self.hf, [OSError("offline")])[0], row)

    def test_repository_dimensions_do_not_leak_between_files(self):
        info = dict(INFO, siblings=INFO["siblings"] + [{"rfilename": "other.gguf", "size": 99}])
        row, _ = self.inspect(self.hf, [json.dumps(info), README])
        self.assertEqual(row["parameters"], "")
        self.assertEqual(row["context-length"], "")
        self.assertEqual(row["size-bytes"], "42")

    def test_local_search_requires_unique_name_and_size(self):
        path = self.path / FILE
        path.write_bytes(b"x" * 42)
        model = Model("llama-server", str(path))
        row, req = self.inspect(model, [json.dumps([INFO, INFO])])
        self.assertNotIn(str(self.path), req.call_args.args[0])
        self.assertFalse(row["description"])
        other = dict(INFO, siblings=[{"rfilename": FILE, "size": 100}])
        row, _ = self.inspect(model, [json.dumps([INFO]), json.dumps(other)])
        self.assertFalse(row["source-url"])
        row, _ = self.inspect(model, [json.dumps([INFO]), json.dumps(INFO), README])
        self.assertIn("Exact description", row["description"])
        self.assertEqual(row["source"], str(path))

    def test_offline_and_untrusted_names(self):
        with patch.dict(os.environ, MLC_METADATA_OFFLINE="1"):
            self.inspect(self.hf, [])[1].assert_not_called()
        for source in ("../other", "elsewhere.org/org/name", "x/y/z:latest"):
            self.inspect(Model("ollama", source), [])[1].assert_not_called()

    def test_ollama_listing(self):
        html = """
        <meta name="description" content="A &amp; B">
        <span>tools</span>
        <section id="file-explorer">
        <p>9077fe9d2ae1 · 271MB</p><span>arch</span><span>llama</span>
        <span>parameters</span><span>135M</span><span>quantization</span><span>F16</span>
        </section>
        <textarea name="markdown">## System requirements
        4GB RAM</textarea>
        """
        manifest = {"layers": [{"mediaType": "application/vnd.ollama.image.model", "size": 271123456}]}
        row, _ = self.inspect(Model("ollama", "smollm2:135m"), [html, json.dumps(manifest)])
        self.assertEqual(row["size-bytes"], "271123456")
        self.assertEqual(row["description"], "A & B")
        self.assertEqual(row["size"], "271MB")
        self.assertEqual(row["parameters"], "135M")
        self.assertEqual(row["types"], ["tools"])
        self.assertEqual(row["run-requirements"], "4GB RAM")
        self.assertTrue(row["download-url"].endswith("/smollm2/manifests/135m"))

    def test_different_quantizations_can_share_dimensions(self):
        info = dict(INFO, siblings=INFO["siblings"] + [{"rfilename": "Example-Q8_0.gguf", "size": 99}])
        table = "| File | Size | Max RAM | Use case |\n| --- | --- | --- | --- |\n"
        table += f"| {FILE} | 42 B | 6 GB | balanced |"
        row, _ = self.inspect(self.hf, [json.dumps(info), table])
        self.assertEqual(row["size"], "42 B")
        self.assertEqual(row["context-length"], "8192")
        self.assertEqual(row["strengths"], ["balanced"])

    def test_quantization_specific_memory_table(self):
        table = "| File | Max RAM |\n| --- | --- |\n| bad | 1 GB |\n| " + FILE + " | 6 GB |"
        text = cards.extract(table, {}, FILE)["run-requirements"]
        self.assertIn("6 GB", text)
        self.assertNotIn("1 GB", text)
