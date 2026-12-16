import fcntl
import os
import pty
import select
import struct
import subprocess
import tempfile
import termios
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from lib.terminal.browser import Browser
from src.storage import Store

ROOT = Path(__file__).resolve().parents[1]


class BrowserTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, MLC_DATA_DIR=temp.name, TERM="xterm-256color",
                         MLC_SCHEMA=str(ROOT / "data/API/schema.json"))
        env.start()
        self.addCleanup(env.stop)
        self.store = Store()
        with self.store.transaction(True):
            self.store.save("mcp-servers", {"id": "math", "url": "http://localhost/mcp"})
            self.store.save("mcp-server-groups", {"id": "utilities", "mcp-id": ["math"]})
            self.store.save("servers", {"id": "demo", "mcpgrp-id": ["utilities"]})

    def test_navigate_and_toggle(self):
        view = Browser(self.store)

        def click(label):
            view.activate(next(row for row in view.rows(80) if label in row.label))

        for label in ["Objects", "By Type", "servers", "demo", "utilities", "math"]:
            if label == "servers":
                view.activate(next(row for row in view.rows(80) if row.label == "servers"))
            else:
                click(label)
        self.assertTrue(any("localhost" in row.label for row in view.rows(80)))
        click("utilities")
        self.assertFalse(any("localhost" in row.label for row in view.rows(80)))
        view.back()
        self.assertIn(("detail", "servers", "demo"), view.visited)

    def test_live_terminal(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 28, 100, 0, 0))
        old = termios.tcgetattr(slave)
        child = subprocess.Popen([ROOT / "mlc", "lookup", "-i"], stdin=slave, stdout=slave, stderr=slave)

        def wait_for(word):
            output = b""
            end = time.monotonic() + 4
            while word not in output and time.monotonic() < end:
                if select.select([master], [], [], 0.1)[0]:
                    output += os.read(master, 32768)
                if child.poll() is not None:
                    break
            self.assertIn(word, output)

        try:
            wait_for(b"Objects")
            os.write(master, b"\r")
            wait_for(b"By Type")
            os.write(master, b"\r")
            wait_for(b"demo")
            os.write(master, b"\r")
            wait_for(b":ITEMS:")
            os.write(master, b"q")
            self.assertEqual(child.wait(timeout=3), 0)
            self.assertEqual(termios.tcgetattr(slave), old)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
