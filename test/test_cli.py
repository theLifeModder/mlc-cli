"""Command acceptance tests against a private database."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Commands(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.env = dict(os.environ, MLC_METADATA_OFFLINE="1",
                        MLC_DATA_DIR=str(self.work / "tables"),
                        MLC_SCHEMA=str(ROOT / "data/API/schema.json"),
                        MLC_MODEL_DIR=str(self.work / "models"))

    def call(self, *args, error=False):
        result = subprocess.run([ROOT / args[0], *args[1:]], env=self.env, cwd=self.work,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode != 0, error, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def lookup(self, query):
        return json.loads(self.call("mlc", "lookup", "-j", query))

    def test_edit_options(self):
        self.call("llm", "arg", "-c", "l", "-c 4096::--threads 6", "cpu")
        self.call("mlc", "llm", "arg", "-a", '--alias "two words"', "-r", "-c 4096", "--id", "cpu")
        self.call("llm", "arg", "-r", "--threads 6", "--foo", "cpu", error=True)
        self.call("llm", "arg", "-c", "o", "cpu", error=True)
        self.assertEqual(self.lookup("objects.llargs.cpu.option_arg"), ["--threads 6", '--alias "two words"'])

    def test_group_edits(self):
        self.call("llm", "add", "-O", "a", "repo:tag")
        self.call("llm", "add", "-H", "b", "owner/model:Q4_K_M")
        self.call("llm", "grp", "g", "a", error=True)
        self.call("llm", "grp", "-c", "g", "a")
        self.call("llm", "grp", "g", "b")
        self.assertEqual(self.lookup("launcher-groups.g.launcher-id"), ["a", "b"])
        self.call("llm", "grp", "-c", "g", "b")
        (self.work / "local.gguf").touch()
        self.call("llm", "srv", "--", "s", "a", "g", "local.gguf")
        self.call("llm", "srv", "--rm", "a", "unknown", "s", error=True)
        self.assertEqual(self.lookup("servers.s.launcher-id"), ["a"])
        self.call("llm", "srv", "--rm", "a", "s")
        plan = json.loads(self.call("llm", "run", "--dry-run", "s"))["models"]
        self.assertEqual(len(plan), 2)
        self.assertTrue(plan[0]["model"]["hf"])
        self.assertEqual(plan[1]["model"]["source"], str(self.work / "local.gguf"))

    def test_mcp_inheritance(self):
        for name in ("one", "two"):
            self.call("mcp", "add", name, f"https://example.org/{name}")
        self.call("mcp", "grp", "tools", "one")
        self.call("llm", "add", "-m", "two", "-O", "a", "model")
        self.call("llm", "srv", "-m", "tools", "demo", "a")
        self.call("mcp", "grp", "tools", "two")
        self.call("mcp", "grp", "tools", "unknown", error=True)
        result = json.loads(self.call("mlc", "lookup", "-jr", "objects.servers.demo"))
        self.assertEqual(result["mcpgrp-id"][0]["mcp-id"][0]["id"], "one")
        self.assertEqual(result["launcher-id"][0]["mcp-id"][0]["id"], "two")
        model = json.loads(self.call("llm", "run", "--dry-run", "demo"))["models"][0]
        self.assertEqual(list(model["endpoints"]), ["one", "two"])

    def test_model_catalog(self):
        name = "renamed file.gguf"
        (self.work / name).write_bytes(b"model data")
        self.call("llm", "add", "-L", "-p", "7856", "first", name)
        self.call("llm", "add", "-L", "second", name)
        self.call("llm", "srv", "--", "pair", "first", "second")
        self.assertEqual(self.lookup("launchers.first.port"), "7856")
        self.assertEqual(self.lookup("launchers.second.model-id"), "first")
        self.assertEqual(self.lookup("launchers.second.model-id.size-bytes"), "10")
        self.assertEqual(self.lookup("servers.pair.launchers.first.models.first.name"), name)
        self.assertEqual(len(self.lookup("models")), 1)
