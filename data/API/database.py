"""Database engine shared by the standalone API and MLC controller."""
import fcntl
import json
import os
import re
import tempfile
from contextlib import contextmanager

from pathlib import Path

if __package__:
    from .storage import Layout
    from . import launchers
else:
    from storage import Layout
    import launchers


def rows(stream, layout):
    for number, line in enumerate(stream, 1):
        if not line.strip() or (number == 1 and line.rstrip("\r\n") == layout.header):
            continue
        try:
            yield layout.decode(line)
        except ValueError as exc:
            raise ValueError(f"{stream.name}:{number}: {exc}") from exc


class Database:
    def __init__(self, root, schema):
        config = json.loads(schema.read_text(encoding="utf-8"))
        self.root = root
        self.aliases = config.get("aliases", {})
        self.layouts = {name: Layout(config, name) for name in config["tables"]}
        launchers.upgrade(self)

    def resolve(self, name):
        table = self.aliases.get(name, name)
        if table not in self.layouts:
            raise ValueError(f"Unknown table {name!r}")
        return table

    def open_table_path(self, name):
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", name):
            raise ValueError(f"Invalid table name {name!r}")
        path = self.root / name
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Unsafe table {name!r}")
        return path

    @contextmanager
    def lock(self, write):
        # Lock the stable directory inode across atomic table replacements.
        fd = os.open(self.root, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            yield
        finally:
            os.close(fd)

    def read(self, table):
        with self.open_table_path(table).open(encoding="utf-8") as stream:
            yield from rows(stream, self.layouts[table])

    def add(self, table, obj):
        with self.lock(True):
            self.save_locked(table, obj)

    def save_locked(self, table, obj, replace=False):
        """Caller holds the directory lock. Preserve headers and untouched rows."""
        layout = self.layouts[table]
        if (isinstance(obj, dict) and layout.fields.get("port") == "port"
                and "port" not in obj):
            command = obj.get("launch-cmd", "")
            if not isinstance(command, str):
                raise ValueError("Expected text for launch-cmd")
            port = launchers.command_port(command) or launchers.next_port(
                command, {row["port"] for row in self.read(table)})
            obj = dict(obj, port=port)
        record = layout.encode(obj)
        path = self.open_table_path(table)
        lines = path.read_text(encoding="utf-8").split("\n")
        found = False
        for i, line in enumerate(lines):
            if not line.strip() or (i == 0 and line == layout.header):
                continue
            try:
                key = layout.decode(line)["id"]
            except ValueError as exc:
                raise ValueError(f"{path}:{i+1}: {exc}") from exc
            if key == obj["id"]:
                if found or not replace:
                    raise ValueError(f"Duplicate id {key!r} in {table}")
                found = True
                lines[i] = record
        if not found:
            if lines[-1] == "":
                lines.pop()
            lines.append(record)
        self.replace_lines(path, lines)

    def replace_lines(self, path, lines):
        temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.root,
                                           delete=False)
        try:
            with temp:
                os.fchmod(temp.fileno(), path.stat().st_mode & 0o777)
                temp.write("\n".join(lines) + ("" if lines[-1] == "" else "\n"))
                temp.flush()
                os.fsync(temp.fileno())
            os.replace(temp.name, path)
        finally:
            Path(temp.name).unlink(missing_ok=True)

    def lookup(self, table, key):
        for row in self.read(table):
            if row["id"] == key:
                return row
        raise ValueError(f"No record {key!r} in {table}")

    def related(self, target, ids):
        # Scan once and return results in the order of the stored list.
        if not ids:
            return []
        wanted = set(ids)
        found = {r["id"]: r for r in self.read(target) if r["id"] in wanted}
        for key in ids:
            if key not in found:
                raise ValueError(f"No record {key!r} in {target}")
        return [found[key] for key in ids]

    def follow(self, table, record, parts):
        if not parts:
            return record
        field, *rest = parts
        layout = self.layouts[table]
        if field in record:
            value = record[field]
            if not rest:
                return value
            if field in layout.targets and isinstance(value, str) and value:
                target = layout.targets[field]
                return self.follow(target, self.lookup(target, value), rest)
            if field not in layout.targets or not isinstance(value, list):
                raise ValueError(f"Cannot traverse {table}/{field}")
            target = layout.targets[field]
            return [self.follow(target, row, rest) for row in self.related(target, value)]

        # Type paths alternate between a related type and one of its member IDs.
        target = self.aliases.get(field)
        column = next((k for k, v in layout.targets.items() if v == target), None)
        if column is None:
            raise ValueError(f"Unknown field or relation {field!r} in {table}")
        ids = record[column]
        if not isinstance(ids, list):
            ids = [ids] if ids else []
        if not rest:
            return self.related(target, ids)
        key, *tail = rest
        if key not in ids:
            raise ValueError(f"{key!r} is not a member of {table}/{record['id']}")
        return self.follow(target, self.lookup(target, key), tail)

    def get(self, table, key, path):
        return self.follow(table, self.lookup(table, key), path.split(".") if path else [])

    def query(self, path):
        parts = path.split(".")
        if parts.pop(0) != "objects" or "" in parts:
            raise ValueError("Expected objects[.TYPE[.ID[.PATH]]]")
        if not parts:
            return {name: list(self.read(name)) for name in self.layouts}
        table = self.resolve(parts.pop(0))
        if not parts:
            return list(self.read(table))
        return self.follow(table, self.lookup(table, parts[0]), parts[1:])
