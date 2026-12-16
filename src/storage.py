"""Application access to the same ordered records used by data/API/db.py."""
import os
from contextlib import contextmanager
from pathlib import Path

from data.API.database import Database

ROOT = Path(__file__).resolve().parents[1]


class Store:
    def __init__(self):
        folder = Path(os.getenv("MLC_DATA_DIR", ROOT / "data/tables")).expanduser()
        schema = Path(os.getenv("MLC_SCHEMA", ROOT / "data/API/schema.json")).expanduser()
        self.db = Database(folder, schema)
        self.types = {name: table for name, table in self.db.aliases.items() if name != "olrgs"}
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.db.lock(True):
            if not any(folder.glob("*.db")):
                for table in self.db.layouts:
                    self.db.open_table_path(table).touch(mode=0o600, exist_ok=True)

    @contextmanager
    def transaction(self, write=False):
        # Every controller action gets one consistent view across all tables.
        with self.db.lock(write):
            yield

    def rows(self, kind):
        return list(self.db.read(self.db.resolve(kind)))

    def find(self, kind, key):
        return next((row for row in self.rows(kind) if row["id"] == key), None)

    def get(self, kind, key):
        return self.db.lookup(self.db.resolve(kind), key)

    def save(self, kind, record, *, replace=False):
        table = self.db.resolve(kind)
        self.db.save_locked(table, record, replace=replace)
        return self.db.lookup(table, record["id"])

    def links(self, kind, record):
        layout = self.db.layouts[self.db.resolve(kind)]
        for field, target in layout.targets.items():
            linked = next(alias for alias, table in self.types.items() if table == target)
            value = record[field]
            if not value:
                continue
            for key in value if isinstance(value, list) else [value]:
                yield field, linked, key

    def expand(self, kind, row):
        result = row.copy()
        for field in self.db.layouts[self.db.resolve(kind)].targets:
            result[field] = [] if isinstance(row[field], list) else None
        for field, target, key in self.links(kind, row):
            child = self.expand(target, self.get(target, key))
            if isinstance(row[field], list):
                result[field].append(child)
            else:
                result[field] = child
        return result

    def lookup(self, query, recursive=False):
        parts = query.split(".")
        if parts[0].lower() != "objects":
            if parts[0].lower() not in self.db.aliases:
                raise ValueError("Use objects.TYPE.ID or TYPE.ID")
            parts.insert(0, "objects")
        parts[0] = "objects"
        for i in range(1, len(parts), 2):
            if parts[i].lower() in self.db.aliases:
                parts[i] = parts[i].lower()
        value = self.db.query(".".join(parts))
        if not recursive:
            return value
        if len(parts) == 1:
            return {kind: [self.expand(kind, row) for row in self.rows(kind)]
                    for kind in self.types}
        kind = parts[1]
        for i in range(3, len(parts), 2):
            if parts[i] not in self.db.aliases:
                return value  # terminal field or a projection
            kind = parts[i]
        if isinstance(value, list):
            return [self.expand(kind, row) for row in value]
        return self.expand(kind, value)
