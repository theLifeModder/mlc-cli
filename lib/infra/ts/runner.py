"""Schedule one ts test session and append a single receipt per destination."""
import argparse
import asyncio
import fcntl
import os
import re
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from project import Project, find_tests, is_group

HERE = Path(__file__).resolve().parent


@dataclass
class Result:
    name: str
    passed: bool
    output: str


class Session:
    def __init__(self, project, work):
        self.project = project
        self.work = work
        self.results = []
        self.outputs = {Path.home() / "ts/out/sessiondata.log"}
        self.output_errors = []
        self.started = datetime.now(timezone.utc)
        self.clock = time.monotonic()

    def add_output(self, filename):
        try:
            path = self.project.root / Path(filename).expanduser()
            self.outputs.add(path.resolve())
        except (RuntimeError, OSError, ValueError) as exc:
            # A bad secondary destination must not stop a group or lose the log.
            self.output_errors.append(f"{filename!r}: {exc}")

    async def script(self, name):
        with tempfile.NamedTemporaryFile() as events:
            env = dict(os.environ, BASH_ENV=str(HERE / "assertions.bash"),
                       TS_EVENTS=events.name, TS_PYTHON=sys.executable,
                       TS_PROJECT_DIR=str(self.project.root),
                       TS_TESTS_DIR=str(self.project.tests))
            process = await asyncio.create_subprocess_exec(
                "bash", "--noprofile", "--norc", str(self.project.scripts[name]),
                cwd=self.work, env=env, stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            try:
                stdout, stderr = await process.communicate()
            except asyncio.CancelledError:
                if process.returncode is None:
                    process.kill()
                    await process.wait()
                raise
            events.seek(0)
            markers = set()
            for event in events.read().split(b"\0"):
                if event.startswith(b"file:"):
                    self.add_output(os.fsdecode(event[5:]))
                elif event:
                    markers.add(event)

        out = stdout.decode(errors="replace")
        err = stderr.decode(errors="replace")
        passed = process.returncode == 0 and not markers.intersection({b"fail", b"error"})
        if not markers and re.search(r"\bfail\b", out, re.IGNORECASE):
            passed = False
        lines = [text.rstrip("\n") for text in (out, err) if text]
        if process.returncode:
            lines.append(f"Exit status {process.returncode}")
        self.results.append(Result(name, passed, "\n".join(lines)))
        return passed

    async def sequence(self, names):
        passed = True
        for name in names:
            if not await self.run(name):
                passed = False
        return passed

    async def body(self, name):
        if name in self.project.scripts:
            return await self.script(name)
        group = self.project.groups[name]
        for filename in group.outputs:
            self.add_output(filename)
        return await self.sequence(group.members)

    async def run(self, name):
        hooks = self.project.hooks[name]
        await self.sequence(hooks["before"])
        passed, *_ = await asyncio.gather(
            self.body(name), *(self.run(peer) for peer in hooks["with"]))
        # A conditional hook responds to its target, not to sibling hooks.
        outcome = "onpass" if passed else "onfail"
        await self.sequence(dict.fromkeys(hooks["after"] + hooks[outcome]))
        return passed

    def receipt(self, requested):
        count = len(self.results)
        passed = sum(r.passed for r in self.results)
        elapsed = time.monotonic() - self.clock
        lines = [f"ts session {self.started.isoformat(timespec='seconds')}",
                 f"Project {self.project.root}", "Requested " + ", ".join(requested)]
        for result in self.results:
            lines.append(f"{result.name}  {'PASSED' if result.passed else 'FAILED'}")
            lines.extend("  " + line for line in result.output.splitlines())
        lines.append(f"{count} tests, {passed} passed, {count - passed} failed ({elapsed:.3f}s)")
        return "\n".join(lines) + "\n"

    def report(self, requested):
        receipt = self.receipt(requested)
        print(receipt, end="")
        for path in sorted(self.outputs):
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("a", encoding="utf-8") as log:
                    fcntl.flock(log, fcntl.LOCK_EX)
                    log.write(receipt)
                    log.flush()
            except OSError as exc:
                self.output_errors.append(f"{path}: {exc}")
        for error in self.output_errors:
            print(f"ts: cannot append receipt to {error}", file=sys.stderr)
        return 2 if self.output_errors else int(any(not r.passed for r in self.results))


def main(interpreter=False):
    if interpreter:
        parser = argparse.ArgumentParser(prog="testgroup")
        parser.add_argument("file", type=Path)
    else:
        parser = argparse.ArgumentParser(prog="ts", description="Run named Bash tests and groups.")
        commands = parser.add_subparsers(required=True)
        test = commands.add_parser("test", help="run tests or groups in order")
        test.add_argument("names", metavar="ID", nargs="+")
    args = parser.parse_args()
    try:
        if interpreter:
            path = args.file.absolute()
            if not is_group(path):
                raise ValueError(f"{path}: expected a testgroup shebang")
            project = Project(path.parent)
            requested = [path.name]
        else:
            project = Project(find_tests())
            requested = args.names
        project.validate(requested)
        with tempfile.TemporaryDirectory(prefix="ts-", dir=project.directory) as work:
            session = Session(project, work)
            asyncio.run(session.sequence(requested))
            return session.report(requested)
    except (ValueError, OSError) as exc:
        print(f"ts: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
