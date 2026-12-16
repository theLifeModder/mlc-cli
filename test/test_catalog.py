"""Compatibility of fixed-order launcher and model records."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.API.database import Database
from lib.models.plan import build
from src.storage import ROOT, Store

SCHEMA = ROOT / "data/API/schema.json"
SEP = " <:_:> "


def legacy(name, cmd):
    return SEP.join([name, cmd, "info", "Model", "no-repo", "no-owner", "::", "::", "::"])


class Catalog(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.file = self.folder / "launchers.db"
        env = patch.dict(os.environ, MLC_DATA_DIR=temp.name, MLC_SCHEMA=str(SCHEMA))
        env.start()
        self.addCleanup(env.stop)

    def test_legacy_header_and_auto_ports(self):
        header = json.loads(SCHEMA.read_text())["headers"]["launchers.db"].rsplit(SEP, 2)[0]
        lines = [header, legacy("a", "llama-server -m 'spaces here'"),
                 legacy("b", "llama-server -m m --port 8080"),
                 legacy("c", "OLLAMA_HOST=127.0.0.1:11434 ollama run abc"),
                 legacy("d", "ollama run abc")]
        self.file.write_text("\n".join(lines))
        db = Database(self.folder, SCHEMA)
        rows = list(db.read("launchers.db"))
        self.assertEqual([row["port"] for row in rows], ["8081", "8080", "11434", "11435"])
        self.assertTrue((self.folder / "models.db").exists())
        saved = self.file.read_bytes()
        self.assertEqual(list(Database(self.folder, SCHEMA).read("launchers.db")), rows)
        self.assertEqual(saved, self.file.read_bytes())
        for line in self.file.read_text().splitlines():
            self.assertEqual(len(line.split(SEP)), 11)

    def test_headerless_upgrade_is_atomic(self):
        lines = legacy("a", "ollama run abc") + "\n"
        self.file.write_text(lines + "truncated\n")
        with self.assertRaisesRegex(ValueError, "launchers.db:2"):
            Database(self.folder, SCHEMA)
        self.assertEqual(self.file.read_text(), lines + "truncated\n")
        self.file.write_text(lines)
        self.assertEqual(Database(self.folder, SCHEMA).get("launchers.db", "a", "port"), "11434")

    def test_scalar_link_prose_and_authoritative_port(self):
        store = Store()
        description = 'First "line"\nSecond <:_:> line\\n 🐈'
        with store.transaction(True):
            store.save("models", {"id": "m", "description": description, "types": ["chat"]})
            store.save("launchers", {"id": "one", "launch-cmd": "ollama run m",
                                     "model-id": "m", "port": 5007})
            store.save("launchers", {"id": "two", "launch-cmd": "llama-server -m m --port 88",
                                     "port": "5008"})
            store.save("servers", {"id": "both", "launcher-id": ["one", "two"]})
            self.assertEqual([p.model.port for p in build(store, "both")], [5007, 5008])
            self.assertEqual(store.lookup("launchers.one.model-id.description"), description)
            self.assertEqual(store.lookup("launchers.one", True)["model-id"]["types"], ["chat"])
            self.assertEqual(store.lookup("launchers.two.port"), "5008")
            for port in (0, "7.5", -1, 65536, "a"):
                with self.assertRaises(ValueError):
                    store.save("launchers", {"id": "bad", "port": port})
        self.assertEqual(len((self.folder / "models.db").read_text().splitlines()), 1)
