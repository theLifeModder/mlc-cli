"""Run a foreground session. Only process groups started here are terminated."""
import http.client
import os
import shutil
import signal
import subprocess
import tempfile
import time

from lib.models.cache import BACKENDS, environment
from lib.resources.monitor import Monitor


def ready(port, path):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=0.35)
    try:
        client.request("GET", path)
        return client.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        client.close()


class Session:
    def __init__(self, cache_only=False):
        self.cache_only = cache_only
        self.guard = Monitor()
        self.processes = {}
        self.interrupted = None
        self.timeout = int(os.getenv("MLC_START_TIMEOUT", "600"))
        if self.timeout <= 0:
            raise ValueError("MLC_START_TIMEOUT must be positive")

    def interrupt(self, number, frame):
        self.interrupted = number

    def check(self, force=False, client=None):
        if self.interrupted:
            raise KeyboardInterrupt
        for process, label in self.processes.items():
            code = process.poll()
            if code is not None and process is not client:
                raise RuntimeError(f"{label} exited unexpectedly (status {code})")
        self.guard.check([p.pid for p in self.processes], force=force)

    def start(self, label, command):
        self.check(force=True)
        process = subprocess.Popen(command, start_new_session=True, env=environment(),
                                   stdin=subprocess.DEVNULL)
        self.processes[process] = label
        return process

    def wait_ready(self, port, path):
        deadline = time.monotonic() + self.timeout
        while not ready(port, path):
            self.check()
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Startup timeout on 127.0.0.1:{port}")
            time.sleep(0.15)
        self.check(force=True)

    def preload(self, label, command):
        client = self.start(label, command)
        # A preload client should exit successfully, unlike a daemon.
        try:
            deadline = time.monotonic() + self.timeout
            while client.poll() is None:
                self.check(client=client)
                if time.monotonic() > deadline:
                    raise RuntimeError(f"{label} timed out")
                time.sleep(0.15)
            if client.returncode:
                raise RuntimeError(f"{label} failed (status {client.returncode})")
        finally:
            if client.poll() is not None:
                del self.processes[client]

    def engine(self, plan, command, health):
        if self.cache_only:
            self.preload(f"Prepare {plan.name}", command)
        else:
            self.start(plan.name, command)
            self.wait_ready(plan.port, health)

    def launch(self, plan, model, work):
        port = str(plan.port)
        mode = "prepare" if self.cache_only else "run"
        if plan.model.backend == "ollama":
            script = ["bash", BACKENDS / "ollama.sh", mode]
            self.engine(plan, script + ["serve", port], "/api/version")
            self.preload(f"Load {model}", script + ["load", port, model, *plan.args])
        else:
            command = ["bash", BACKENDS / "llama-server.sh", mode, model, port, *plan.args]
            self.engine(plan, command, "/health")
        if not self.cache_only:
            print(f"{plan.name} ready at http://127.0.0.1:{port}", flush=True)
        if plan.endpoints:
            from lib.mcp.config import start_chat
            start_chat(self, plan, work)
        if self.cache_only:
            print(f"Prepared {plan.name} on 127.0.0.1:{port}  {model}", flush=True)

    def stop(self):
        groups = {p.pid for p in self.processes}
        for number in (signal.SIGTERM, signal.SIGKILL):
            for pid in groups.copy():
                try:
                    os.killpg(pid, number)
                except ProcessLookupError:
                    groups.remove(pid)
            if number == signal.SIGTERM:
                deadline = time.monotonic() + 3
                while groups and time.monotonic() < deadline:
                    for p in self.processes:
                        p.poll()
                    for pid in groups.copy():
                        try:
                            os.killpg(pid, 0)
                        except ProcessLookupError:
                            groups.remove(pid)
                    if groups:
                        time.sleep(0.05)
        for process in self.processes:
            process.wait()


def supervise(plans, sources, *, cache_only=False, on_loaded=None):
    session = Session(cache_only)
    previous = {sig: signal.signal(sig, session.interrupt)
                for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    try:
        with tempfile.TemporaryDirectory(prefix="mlc-") as work:
            try:
                for plan in plans:
                    if not cache_only:
                        print(f"Starting {plan.name} with {plan.model.backend}", flush=True)
                    session.launch(plan, sources[plan.model], work)
                    if not cache_only and on_loaded and plan.model.backend == "ollama":
                        on_loaded(plan.model)
                while not cache_only:
                    session.check()
                    time.sleep(0.25)
            except KeyboardInterrupt:
                if not session.interrupted:
                    raise
                print("Stopping MLC session", flush=True)
            finally:
                session.stop()
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def check_backends(plans):
    if any(plan.endpoints for plan in plans):
        from importlib.util import find_spec
        if not all(find_spec(pkg) for pkg in ("aiohttp", "mcp")):
            raise RuntimeError("MCP chat requires aiohttp and mcp from requirements.txt")
    required = {"bash", *(plan.model.backend for plan in plans)}
    missing = sorted(name for name in required if not shutil.which(name))
    if missing:
        raise RuntimeError("Missing executable(s) on PATH: " + ", ".join(missing))
