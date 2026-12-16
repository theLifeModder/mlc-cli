#!/usr/bin/env python3
"""Click interface to MLC's fixed-order text tables."""
import json
from pathlib import Path

import click

if __package__:
    from .database import Database
else:
    from database import Database

HERE = Path(__file__).resolve().parent


def output(value):
    if isinstance(value, str):
        click.echo(value)
    else:
        click.echo(json.dumps(value, ensure_ascii=False, allow_nan=False))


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
