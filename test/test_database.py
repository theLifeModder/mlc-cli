"""Independent Python counterparts of the ts database group."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

API = Path(__file__).resolve().parents[1] / "data/API"


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tables = Path(work.name)
        self.env = dict(os.environ, MLC_DATA_DIR=work.name, MLC_SCHEMA=str(API / "schema.json"))

    def db(self, *args):
        return subprocess.check_output([sys.executable, API / "db.py", *args],
                                       text=True, env=self.env).rstrip("\n")

    def test_option_roundtrip(self):
        table = self.tables / "llargs.db"
        table.touch()
        options = ["--threads 4", "--verbose"]
        self.db("add", "llargs", json.dumps({"id": "demo", "option_arg": options}))
        self.assertEqual(table.read_text(), "demo <:_:> :--threads 4::--verbose:\n")
        self.assertEqual(json.loads(self.db("get", "llargs", "demo", "option_arg")), options)

    def test_mcp_lookup(self):
        for name in ("mcps.db", "mcpgrps.db"):
            (self.tables / name).touch()
        url = "https://example.org/mcp"
        self.db("add", "mcps.db", json.dumps({"id": "docs", "url": url}))
        self.db("add", "mcpgrps.db", json.dumps({"id": "tools", "mcp-id": ["docs"]}))
        self.assertEqual(self.db("query", "objects.mcp-server-groups.tools.mcp-servers.docs.url"), url)


if __name__ == "__main__":
    unittest.main()
