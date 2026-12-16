"""Discover a project's tests and validate the requested execution graph."""
import json
import os
import shlex
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

CONDITIONS = ("before", "with", "after", "onpass", "onfail")


@dataclass
class Group:
    members: list
    outputs: list
    fixture: str = "none"


def find_tests():
    override = os.environ.get("TS_TESTS_DIR")
    if override:
        return Path(override).expanduser().resolve()
    here = Path.cwd()
    for parent in (here, *here.parents):
        tests = parent / "test" / "unit-tests"
        if tests.is_dir():
            return tests
    raise ValueError("Cannot find test/unit-tests. Set TS_TESTS_DIR or run inside a project.")


def entries(path, key):
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get(key), list):
        raise ValueError(f"{path}: expected an array named {key!r}")
    for item in data[key]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
            raise ValueError(f"{path}: every entry needs a nonempty string id")
    return data[key]


def names(value, location):
    if not isinstance(value, list) or not all(isinstance(x, str) and x for x in value):
        raise ValueError(f"{location}: expected an array of IDs")
    return value


def is_group(path):
    with path.open("rb") as script:
        first = script.readline().strip()
    if not first.startswith(b"#!"):
        return False
    words = first[2:].split()
    return bool(words) and words[-1].split(b"/")[-1] == b"testgroup"


def parse_group(path):
    """File groups describe calls. Never execute their lines as shell source."""
    group = Group([], [])
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            words = shlex.split(line, comments=True)
        except ValueError as exc:
            raise ValueError(f"{path}:{number}: {exc}") from exc
        if not words:
            continue
        if words[0] in ("toutput", "to") and len(words) == 2 and words[1]:
            group.outputs.append(words[1])
        elif words[:2] == ["ts", "test"] and len(words) > 2:
            group.members.extend(words[2:])
        elif len(words) == 1 or (len(words) == 2 and words[0] in ("bash", "testgroup")):
            group.members.append(words[-1].removeprefix("./"))
        else:
            raise ValueError(f"{path}:{number}: expected a test call or toutput FILE")
    return group


class Project:
    def __init__(self, tests):
        if not tests.is_dir():
            raise ValueError(f"Missing test directory: {tests}")
        self.tests = tests
        self.directory = tests.parent
        self.root = self.directory.parent
        self.scripts = {}
        self.groups = {}
        self.hooks = defaultdict(lambda: defaultdict(list))
        for path in sorted(tests.iterdir()):
            if path.name.startswith(".") or path.suffix or not path.is_file():
                continue
            if is_group(path):
                self.groups[path.name] = parse_group(path)
            else:
                self.scripts[path.name] = path

        json_groups = set()
        for entry in entries(self.directory / "groups.json", "groups"):
            name = entry["id"]
            if name in self.scripts or name in self.groups:
                print(f"ts: warning: duplicate ID {name!r}, keeping first definition", file=sys.stderr)
                continue
            members = names(entry.get("tests"), f"groups.json: {name}")
            self.groups[name] = Group(members, [], entry.get("fixture", "none"))
            json_groups.add(name)
        for name in json_groups:
            if json_groups.intersection(self.groups[name].members):
                raise ValueError(f"groups.json: {name}: use a file group for nested groups")

        for entry in entries(self.directory / "runwhen.json", "tests"):
            name = entry["id"]
            rules = entry.get("run-conditions")
            if not isinstance(rules, dict) or set(rules).difference(CONDITIONS):
                raise ValueError(f"runwhen.json: invalid run-conditions for {name!r}")
            for event, targets in rules.items():
                if targets == "none":
                    continue
                for target in names(targets, f"runwhen.json: {name}.{event}"):
                    self.check_id(target)
                    self.check_id(name)
                    if name not in self.hooks[target][event]:
                        self.hooks[target][event].append(name)

    def check_id(self, name):
        if name not in self.scripts and name not in self.groups:
            raise ValueError(f"Unknown test or group {name!r}")

    def validate(self, requested):
        """Reject missing members, unsupported fixtures and cycles before any test runs."""
        checked = set()
        stack = []

        def visit(name):
            self.check_id(name)
            if name in checked:
                return
            if name in stack:
                raise ValueError("Dependency cycle: " + " -> ".join(stack + [name]))
            stack.append(name)
            if name in self.groups:
                group = self.groups[name]
                if group.fixture not in ("none", None):
                    raise ValueError(f"{name}: fixtures are not supported yet")
                for member in group.members:
                    visit(member)
            for hooks in self.hooks[name].values():
                for child in hooks:
                    visit(child)
            stack.pop()
            checked.add(name)

        for name in requested:
            visit(name)
