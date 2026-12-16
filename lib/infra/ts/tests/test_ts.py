"""Black-box tests. No dependency on ts's own assertions for verification."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

BIN = Path(__file__).resolve().parents[1]


class TestSession(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="ts project ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.test = self.root / "test"
        self.units = self.test / "unit-tests"
        self.units.mkdir(parents=True)
        self.home = self.root / "home"
        self.log = self.home / "ts/out/sessiondata.log"
        self.env = dict(os.environ, HOME=str(self.home), PATH=f"{BIN}:{os.environ['PATH']}")
        self.env.pop("TS_TESTS_DIR", None)

    def write(self, name, text):
        path = self.units / name
        path.write_text(text + "\n")
        return path

    def sample(self, name):
        source = BIN / "test" / "inputs" / name
        (self.units / name).write_bytes(source.read_bytes())

    def groups(self, *groups):
        (self.test / "groups.json").write_text(json.dumps({"groups": groups}))

    def conditions(self, **rules):
        data = [{"id": key, "run-conditions": value} for key, value in rules.items()]
        (self.test / "runwhen.json").write_text(json.dumps({"tests": data}))

    def invoke(self, *args, status=0, cwd=None):
        result = subprocess.run(args, env=self.env, cwd=cwd or self.root, timeout=8,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def ts(self, *args, **kwargs):
        return self.invoke("ts", "test", *args, **kwargs)

    def test_assertion_results(self):
        self.sample("operands")
        result = self.ts("operands", cwd=self.units)
        self.assertIn("operands  PASSED", result.stdout)
        self.assertEqual(self.log.read_text(), result.stdout)

    def test_failed_assertions(self):
        self.sample("no")
        result = self.ts("no", status=1)
        self.assertIn("no  FAILED", result.stdout)
        self.assertEqual(result.stdout.count("Assertion failed"), 5)
        self.assertIn("no:2", result.stdout)
        self.assertIn("no:4", result.stdout)
        self.assertIn("first=0", result.stdout)
        self.assertIn("finished", result.stdout)

    def test_type_errors(self):
        self.sample("types")
        result = self.ts("types", status=1)
        self.assertIn("caught 2", result.stdout)
        self.assertIn("arity 2", result.stdout)
        self.assertIn("expects two numbers", result.stdout)

    def test_plain_scripts(self):
        self.write("one", 'export PRIVATE_TS_FLAG=yes; echo "$PWD"; echo "FAIL!"')
        self.write("two", 'echo failure; echo fail >&2; [[ ! -v PRIVATE_TS_FLAG ]]')
        self.write("three", "exit 4")
        self.write("four", "ta true; exit 9")
        self.write("five", "to fallback.log; echo 'this will fail now'")
        result = self.ts("one", "two", "three", "four", "five", status=1)
        self.assertIn(str(self.test / "ts-"), result.stdout)
        self.assertIn("one  FAILED", result.stdout)
        self.assertIn("two  PASSED", result.stdout)
        self.assertIn("three  FAILED", result.stdout)
        self.assertIn("5 tests, 1 passed, 4 failed", result.stdout)
        self.assertIn("Exit status 4", result.stdout)
        self.assertEqual(list(self.test.glob("ts-*")), [])
        self.assertEqual((self.root / "fallback.log").read_text(), result.stdout)

    def test_group_receipts(self):
        self.write("a", "ta false")
        self.write("b", "to 'extra log'; toutput 'extra log'; echo done")
        self.write("inner", "#!/usr/bin/env testgroup\n./a\nts test b")
        outer = self.write("outer", "#!/usr/bin/env testgroup\n# comment\nto group.log\ninner")
        outer.chmod(0o755)
        self.groups({"id": "all", "fixture": "none", "tests": ["outer", "b"]})
        first = self.ts("all", status=1)
        self.assertIn("3 tests, 2 passed, 1 failed", first.stdout)
        self.assertEqual(first.stdout.count("b  PASSED"), 2)
        second = self.invoke(str(outer), status=1, cwd=self.home)
        self.assertIn("2 tests, 1 passed, 1 failed", second.stdout)
        for path in (self.log, self.root / "extra log", self.root / "group.log"):
            self.assertEqual(path.read_text(), first.stdout + second.stdout)

    def test_conditional_runs(self):
        for name in ("end", "pass", "failed", "aftergroup", "ok"):
            self.write(name, "true")
        self.write("begin", "touch prepared")
        self.write("bad", "[[ -f prepared ]] && echo ready; exit 1")
        self.groups({"id": "suite", "tests": ["ok", "bad"]})
        self.conditions(begin={"before": ["ok", "bad"]}, end={"after": ["bad"]},
                        failed={"onfail": ["ok", "bad"]}, aftergroup={"onfail": ["suite"]},
                        **{"pass": {"onpass": ["ok", "bad"], "with": "none"}})
        result = self.ts("suite", status=1)
        self.assertIn("ready", result.stdout)
        order = [line.split()[0] for line in result.stdout.splitlines()
                 if line.endswith(("  PASSED", "  FAILED"))]
        self.assertEqual(order, ["begin", "ok", "pass", "begin", "bad", "end",
                                 "failed", "aftergroup"])

    def test_concurrent_runs(self):
        for own, peer in [("left", "right"), ("right", "left")]:
            self.write(own, f"""touch {own}
for i in {{1..100}}; do
  [[ -e {peer} ]] && exit 0
  sleep 0.02
done
exit 1""")
        self.write("done", "[[ -e left && -e right ]]")
        self.conditions(right={"with": ["left"]}, done={"after": ["left"]})
        self.assertIn("3 tests, 3 passed", self.ts("left").stdout)

    def test_duplicate_ids(self):
        self.write("same", "echo from-file")
        self.groups({"id": "same", "tests": []})
        self.env["TS_TESTS_DIR"] = str(self.units)
        result = self.ts("same", cwd=BIN)
        self.assertIn("duplicate ID", result.stderr)
        self.assertIn("from-file", result.stdout)

    def test_configuration_errors(self):
        self.write("first", 'touch "$TS_PROJECT_DIR/started"')
        self.write("loop", "#!/usr/bin/env testgroup\nts test loop")
        self.groups({"id": "later", "fixture": "demo", "tests": ["first"]})
        for target in ("loop", "later", "missing", "../outside"):
            with self.subTest(target=target):
                self.ts("first", target, status=2)
        self.conditions(first={"after": ["first"]})
        self.assertIn("cycle", self.ts("first", status=2).stderr)
        (self.test / "groups.json").write_text("{bad")
        self.assertIn("groups.json", self.ts("first", status=2).stderr)
        self.assertFalse((self.root / "started").exists())
        self.assertFalse(self.log.exists())

    def test_conditional_groups(self):
        self.write("start", "ta false")
        self.write("extra", "echo repeated")
        self.write("file", "#!/usr/bin/env testgroup\nts test json-group")
        self.groups({"id": "json-group", "tests": ["extra"]})
        self.conditions(file={"onfail": ["start"], "after": ["start"]})
        result = self.ts("start", status=1)
        self.assertEqual(result.stdout.count("extra  PASSED"), 1)
        self.assertIn("2 tests, 1 passed, 1 failed", result.stdout)

    def test_invalid_rules(self):
        self.write("one", "true")
        self.conditions(one={"before": "one"})
        self.assertIn("runwhen.json", self.ts("one", status=2).stderr)
        self.conditions()
        self.groups({"id": "inner", "tests": ["one"]}, {"id": "outer", "tests": ["inner"]})
        self.assertIn("file group", self.ts("outer", status=2).stderr)

    def test_output_error(self):
        self.write("plain", "to test; echo hi")
        result = self.ts("plain", status=2)
        self.assertIn("cannot append", result.stderr)
        self.assertEqual(self.log.read_text(), result.stdout)


if __name__ == "__main__":
    unittest.main()
