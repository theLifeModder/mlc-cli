#!/usr/bin/env python3
"""Compare named ts cases with independent unittest methods."""
import argparse
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def record(rows, name, status):
    rows[name] = "DUPLICATE" if name in rows else status


class Outcomes(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.rows = {}
        self.current = None

    def startTest(self, test):
        super().startTest(test)
        self.current = test
        self.name = test.id().split(".")[-1].removeprefix("test_").replace("_", "-")
        # Failed subtests do not call addSuccess on their parent.
        record(self.rows, self.name, "FAILED")

    def mark(self, test, status):
        # Module and class errors may occur outside a test method.
        if test is self.current and self.rows[self.name] != "DUPLICATE":
            self.rows[self.name] = status

    def addSuccess(self, test):
        super().addSuccess(test)
        self.mark(test, "PASSED")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.mark(test, "SKIPPED")

    def addError(self, test, err):
        super().addError(test, err)
        self.mark(test, "ERROR")


def run_ts(root, group):
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, HOME=home, TS_TESTS_DIR=str(root / "test/unit-tests"))
        proc = subprocess.run([HERE / "ts", "test", group], cwd=root, env=env,
                              text=True, capture_output=True, timeout=60)
    rows = {}
    for line in proc.stdout.splitlines():
        # ts indents test output. Only top-level result lines count.
        match = re.fullmatch(r"(\S+)  (PASSED|FAILED)", line)
        if match:
            record(rows, *match.groups())
    if proc.stderr:
        print(proc.stderr, file=sys.stderr, end="")
    if proc.returncode or not rows:
        print(proc.stdout, file=sys.stderr, end="")
    return rows, proc.returncode


def compare(group):
    if group == "framework":
        root = HERE
        tests = HERE / "tests/test_ts.py"
    else:
        root = Path.cwd()
        tests = root / "test" / ("test_" + group.replace("-", "_") + ".py")
    if not tests.is_file():
        raise ValueError(f"Missing unittest suite {tests}")

    shell, status = run_ts(root, group)
    suite = unittest.TestLoader().discover(str(tests.parent), pattern=tests.name)
    result = Outcomes()
    suite.run(result)
    for _, detail in result.failures + result.errors:
        print(detail, file=sys.stderr)

    names = sorted(shell.keys() | result.rows.keys())
    print(f"\n{group:<28} {'ts':<11} {'unittest':<11} Comparison")
    matches = 0
    for name in names:
        left = shell.get(name, "MISSING")
        right = result.rows.get(name, "MISSING")
        if left == right == "PASSED":
            verdict = "MATCH"
            matches += 1
        elif left == right == "FAILED":
            verdict = "BOTH FAILED"
        elif {left, right} == {"PASSED", "FAILED"}:
            verdict = "DISAGREE"
        elif left in ("DUPLICATE", "MISSING") or right in ("DUPLICATE", "MISSING"):
            verdict = "UNPAIRED"
        else:
            verdict = "INCOMPLETE"
        print(f"{name:<28} {left:<11} {right:<11} {verdict}")
    print(f"{matches}/{len(names)} cases passed in both suites.")
    return bool(names) and matches == len(names) and status == 0 and result.wasSuccessful()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups", nargs="*", default=["framework"],
                        help="framework or a project group with a matching test/test_GROUP.py")
    success = True
    for group in parser.parse_args().groups:
        try:
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", group):
                raise ValueError(f"Invalid group name {group!r}")
            if not compare(group):
                success = False
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            print(f"{group}: {exc}", file=sys.stderr)
            success = False
    return int(not success)


if __name__ == "__main__":
    raise SystemExit(main())
