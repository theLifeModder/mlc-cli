#!/usr/bin/env python3
"""Click interface to MLC's fixed-order text tables."""
import fcntl
import json
import os
import re
from pathlib import Path

import click

from storage import Layout

HERE = Path(__file__).resolve().parent


def output(value):
    if isinstance(value, str):
        click.echo(value)
    else:
        click.echo(json.dumps(value, ensure_ascii=False, allow_nan=False))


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

    def resolve(self, name):
        table = self.aliases.get(name, name)
        if table not in self.layouts:
            raise ValueError(f"Unknown table {name!r}")
        return table

    def open_table(self, name, write=False):
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", name):
            raise ValueError(f"Invalid table name {name!r}")
        path = self.root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or unsafe table {name!r}")
        return path.open("r+" if write else "r", encoding="utf-8")

    def read(self, table):
        with self.open_table(table) as stream:
            fcntl.flock(stream, fcntl.LOCK_SH)
            yield from rows(stream, self.layouts[table])

    def add(self, table, obj):
        layout = self.layouts[table]
        record = layout.encode(obj)
        with self.open_table(table, write=True) as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            for row in rows(stream, layout):
                if row["id"] == obj["id"]:
                    raise ValueError(f"Duplicate id {obj['id']!r} in {table}")
            # A manually edited file may lack a final newline.
            end = stream.seek(0, 2)
            if end and os.pread(stream.fileno(), 1, end - 1) not in (b"\n", b"\r"):
                stream.write("\n")
            stream.write(record + "\n")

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
            if isinstance(value, dict) and "$ref" in value:
                target = layout.targets[field]
                return self.follow(target, self.lookup(target, value["id"]), rest)
            if not rest:
                return value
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
            ids = [ids["id"]] if ids else []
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


@click.group()
@click.option("--data-dir", type=click.Path(exists=True, file_okay=False, path_type=Path),
              default=HERE.parent / "tables", envvar="MLC_DATA_DIR")
@click.option("--schema", type=click.Path(exists=True, dir_okay=False, path_type=Path),
              default=HERE / "schema.json", envvar="MLC_SCHEMA")
@click.pass_context
def cli(ctx, data_dir, schema):
    """Read and append MLC records. TABLE accepts a filename or object type."""
    ctx.obj = Database(data_dir, schema)


@cli.command()
@click.argument("table")
@click.argument("record", required=False)
@click.pass_obj
def add(db, table, record):
    """Append one JSON object from RECORD or stdin."""
    raw = record if record is not None else click.get_text_stream("stdin").read()
    db.add(db.resolve(table), json.loads(raw))


@cli.command()
@click.argument("table")
@click.pass_obj
def read(db, table):
    """Print all records as JSON Lines."""
    for row in db.read(db.resolve(table)):
        output(row)


@cli.command()
@click.argument("table")
@click.argument("key", metavar="ID")
@click.argument("path", required=False)
@click.pass_obj
def get(db, table, key, path):
    """Print one record or follow a dotted field path."""
    output(db.get(db.resolve(table), key, path))


@cli.command()
@click.argument("path")
@click.pass_obj
def query(db, path):
    """Follow an objects.TYPE.ID path, optionally ending with a field."""
    output(db.query(path))


if __name__ == "__main__":
    try:
        cli()
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Error: {exc}") from None
