"""Exercise the external application, including real child processes."""
import json
import os
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class LauncherTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="mlc tests ")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.log = self.work / "events"
        self.env = dict(os.environ, MLC_METADATA_OFFLINE="1",
                        MLC_DATA_DIR=str(self.work / "tables"),
                        MLC_SCHEMA=str(ROOT / "data/API/schema.json"),
                        MLC_MODEL_DIR=str(self.work / "models"), MLC_TEST_LOG=str(self.log),
                        MLC_MEMORY_WARN="98", MLC_MEMORY_STOP="100", MLC_START_TIMEOUT="8",
                        MLC_MAX_RSS_MB="0", PATH=f"{self.work}:{os.environ['PATH']}")
        for command in ("llama-server", "ollama"):
            script = self.work / command
            shutil.copy(ROOT / "test/support/backend.py", script)
            script.chmod(0o755)
        self.model = self.work / "local model.gguf"
        self.model.touch()

    def cli(self, *args, fail=False):
        result = subprocess.run([ROOT / "mlc", *args], cwd=self.work, env=self.env,
                                text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode != 0, fail, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr if fail else result.stdout

    def setup_server(self):
        self.cli("llm", "arg", "-c", "l", "-a", "--threads 2", "small")
        self.cli("llm", "arg", "-c", "l", "-a", "--threads 4", "big")
        self.cli("llm", "add", "-L", "-l", "small", "local", self.model)
        self.cli("llm", "add", "-H", "--owner", "org", "hf", "demo")
        self.cli("llm", "grp", "-c", "-l", "big", "team", "local::hf")
        self.cli("llm", "srv", "--", "both", "team")

    def events(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_cache_and_overrides(self):
        self.setup_server()
        result = json.loads(self.cli("llm", "run", "--dry-run", "both"))
        self.assertEqual(result["models"][0]["args"], ["--threads", "4"])
        self.assertEqual(result["models"][1]["model"]["source"], "hf.co/org/demo")
        self.assertFalse(self.log.exists())
        def snapshot():
            return {p.name: p.read_bytes() for p in (self.work / "tables").glob("*.db")}

        before = snapshot()
        output = self.cli("llm", "run", "-c", "both")
        self.assertIn("Prepared local", output)
        self.assertIn("Prepared hf", output)
        self.assertNotIn("ready at", output)
        self.assertFalse(self.log.exists())
        self.assertEqual(snapshot(), before)
        self.cli("llm", "srv", "-l", "small", "--", "both", "team")
        self.assertEqual(json.loads(self.cli("llm", "run", "--dry-run", "both"))
                         ["models"][0]["args"], ["--threads", "2"])

    def test_auto_ports_are_saved_once(self):
        self.cli("llm", "add", "-O", "one", "first")
        self.cli("llm", "add", "-O", "two", "second")
        self.cli("llm", "srv", "s", "one", "two")
        ports = [int(self.cli("lookup", f"launchers.{key}.port")) for key in ("one", "two")]
        self.assertEqual(len(set(ports)), 2)
        plan = json.loads(self.cli("llm", "run", "--dry-run", "s"))
        self.assertEqual([p["port"] for p in plan["models"]], ports)

    def test_cache_validates_ports_files_and_adapters(self):
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            port = str(busy.getsockname()[1])
            self.cli("mcp", "add", "tool", "http://localhost:1/mcp")
            self.cli("llm", "add", "-L", "-m", "tool", "-p", port, "local", self.model)
            self.cli("llm", "srv", "s", "local")
            plan = json.loads(self.cli("llm", "run", "--dry-run", "-c", "s"))["models"][0]
            self.assertEqual(plan["port"], int(port))
            self.assertIsNotNone(plan["chat_port"])
            self.assertIn("already in use", self.cli("llm", "run", "-c", "s", fail=True))
        output = self.cli("llm", "run", "--cache-only", "s")
        self.assertIn("127.0.0.1:" + port, output)
        self.assertNotIn("Bearer", output)
        self.assertTrue((self.work / "models").is_dir())
        self.model.unlink()
        self.assertIn("unavailable", self.cli("llm", "run", "-c", "s", fail=True))
        self.assertFalse(self.log.exists())

    def test_mixed_launch_cleanup(self):
        self.setup_server()
        child = subprocess.Popen([ROOT / "llm", "run", "both"], cwd=self.work, env=self.env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and child.poll() is None:
                if self.log.exists() and len(self.events()) >= 3:
                    break
                time.sleep(0.05)
        finally:
            child.send_signal(signal.SIGTERM)
            out, err = child.communicate(timeout=8)
        self.assertEqual(child.returncode, 0, out + err)
        self.assertTrue(self.log.exists(), out + err)
        calls = self.events()
        self.assertEqual(len(calls), 3, out + err)
        self.assertEqual(calls[0][2:4], ["--model", str(self.model)])
        self.assertEqual(calls[0][-2:], ["--threads", "4"])
        self.assertEqual(calls[1][2:], ["serve"])
        self.assertEqual(calls[2][2:4], ["run", "hf.co/org/demo"])
        for pid, *_ in calls:
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_startup_failure_and_memory_budget(self):
        self.setup_server()
        self.env["MLC_TEST_BAD"] = "serve"
        self.assertIn("status 17", self.cli("llm", "run", "both", fail=True))
        for pid, *_ in self.events():
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)
        self.env.pop("MLC_TEST_BAD")
        self.env["MLC_MAX_RSS_MB"] = "1"
        self.assertIn("memory limit", self.cli("llm", "run", "both", fail=True))
        for pid, *_ in self.events():
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_mcp_authorization_and_roundtrip(self):
        import http.client
        import threading
        from http.server import HTTPServer
        from support.mcp_endpoint import Endpoint
        with HTTPServer(("127.0.0.1", 0), Endpoint) as server:
            server.calls = 0
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                self.cli("mcp", "add", "math", f"http://127.0.0.1:{server.server_port}/mcp")
                self.cli("mcp", "grp", "tools", "math")
                self.cli("llm", "add", "-L", "local", self.model)
                self.cli("llm", "srv", "-m", "tools", "chat", "local")
                log = self.work / "console"
                with log.open("w") as console:
                    child = subprocess.Popen([ROOT / "llm", "run", "chat"], cwd=self.work,
                                             env=self.env, stdout=console, stderr=console)
                    try:
                        end = time.monotonic() + 13
                        while time.monotonic() < end and child.poll() is None:
                            if "Bearer key file " in log.read_text():
                                break
                            time.sleep(0.1)
                        self.assertIn("Bearer key file ", log.read_text())
                        key = Path(log.read_text().split("Bearer key file ")[1].splitlines()[0])
                        port = int(key.stem.split("-")[-1])
                        client = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                        client.request("GET", "/tools")
                        denied = client.getresponse()
                        self.assertEqual(denied.status, 401)
                        denied.read()
                        headers = {"Authorization": "Bearer " + key.read_text(),
                                   "Content-Type": "application/json"}
                        for allow in (False, True):
                            if allow:
                                headers["X-MLC-Allow-Tools"] = "yes"
                            client.request("POST", "/v1/chat/completions",
                                           json.dumps({"messages": [{"role": "user", "content": "7"}]}),
                                           headers)
                            response = client.getresponse()
                            body = response.read()
                            self.assertEqual(response.status, 200, log.read_text() + repr(body))
                            answer = json.loads(body)["choices"][0]["message"]
                            self.assertEqual(server.calls, int(allow))
                            if allow:
                                self.assertIn("14", answer["content"])
                            else:
                                self.assertIn("tool_calls", answer)
                        client.close()
                    finally:
                        child.terminate()
                        child.wait(timeout=8)
                    self.assertFalse(key.exists())
            finally:
                server.shutdown()
