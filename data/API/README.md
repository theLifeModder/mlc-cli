# MLC database API

Use Python 3.9+ with Click on Linux or macOS. From the project root, install
the dependency in your Python environment and run the isolated Bash tests.

```bash
python3 -m pip install -r data/API/requirements.txt
bash data/API/test.sh
```

The executable locates `data/tables/` relative to itself. To use a separate
copy, set `MLC_DATA_DIR` to a directory of table files or pass
`--data-dir DIR` before the subcommand. Use `MLC_SCHEMA` or `--schema FILE`
to substitute a schema. The default is `data/API/schema.json`.

## Example from Bash

The example writes to a temporary copy. Use a fresh copy of the shipped
tables or change the example IDs if they already exist.

```bash
(
  set -e
  export MLC_DATA_DIR
  MLC_DATA_DIR=$(mktemp -d)
  trap 'rm -r -- "$MLC_DATA_DIR"' EXIT
  cp data/tables/*.db "$MLC_DATA_DIR/"
  db=data/API/db.py
  "$db" add llargs '{"id":"fast","option_arg":["--ctx-size 8192","--verbose"]}'
  echo '{"id":"docs","url":"https://example.org/mcp"}' | "$db" add mcps.db
  "$db" add launchers '{"id":"demo","launch-cmd":"llama-server -m model.gguf","model-name":"model","llargs-id":["fast"],"mcp-id":["docs"]}'
  "$db" add launcher-groups '{"id":"team","launcher-id":["demo"]}'
  "$db" read launchers
  "$db" get launchers demo model-name
  "$db" get launchers demo mcp-id.url
  "$db" query objects.launcher-groups.team.launchers.demo.llargs.fast.option_arg
  cat "$MLC_DATA_DIR/llargs.db"
)
```

The last line prints the stored row.

```text
fast <:_:> :--ctx-size 8192::--verbose:
```

## Interface

- `add TABLE [RECORD]` accepts a JSON object as one argument or on stdin.
  It appends one line, rejects duplicate IDs in that table and is silent on
  success. Keys may be in any order. Unrecognized keys are errors.
- `read TABLE` emits one JSON object per record, in file order.
- `get TABLE ID [PATH]` returns a record or field. Use `mcp-id` for the
  ID list and `mcp-id.url` for an array of URLs in that order. Each list
  traversal adds one array level. Use the separate ID argument for IDs
  containing dots.
- `query objects.TYPE.ID.TYPE.ID.FIELD` follows specific members. The path
  can stop at a type for the collection, at an ID for a record, or at a
  field for its value. A related ID must belong to its parent. Dots separate
  components. `query objects` returns all tables keyed by filename.

String results print directly. Arrays and records print as JSON. Errors go
to stderr with nonzero status. References are stored as IDs and checked when
followed. Commands and option strings are data and are never run by this API.

## File layout

Each UTF-8 record is one line. The separator is exactly ` <:_:> `, including
the two spaces. Other spaces are preserved. Every table uses its own fixed
column order from `schema.json`. Changing that order requires migrating
existing data. The original first line in `launchers.db` is a layout example.
The API skips that exact header and also accepts tables without a header.

In the table below, brackets indicate one list column. In files, a list is
`:one::two:`, `:one:` or `::` for an empty list. In CLI input use JSON arrays.
Every row needs a nonempty string ID. Missing text defaults to an empty
string except for launcher repository and owner, which default to `no-repo`
and `no-owner`. Missing lists default to empty. Ordinary text fields cannot contain
the full separator or line breaks. List items must be nonempty, cannot
contain `::` and cannot start or end with a colon.

| File | Type | Fields from left to right |
| --- | --- | --- |
| llargs.db | llargs | id, [option_arg] |
| olargs.db | olargs | id, [option_arg] |
| mcps.db | mcp-servers | id, url |
| mcpgrps.db | mcp-server-groups | id, [mcp-id] |
| launchers.db | launchers | id, launch-cmd, info-cmd, model-name, repository, owner, [olargs-id], [llargs-id], [mcp-id], port, model-id |
| models.db | models | id, name, source, source-url, download-url, description, [strengths], [types], format, architecture, parameters, quantization, context-length, size, size-bytes, run-requirements, technical-data |
| launchergrps.db | launcher-groups | id, [launcher-id], [olargs-id], [llargs-id], [mcp-id], [mcpgrp-id] |
| servers.db | servers | id, [modelfile], [launcher-id], [launchergrp-id], [olargs-id], [llargs-id], [mcp-id], [mcpgrp-id] |

The launcher `port` is stored as decimal text. Supply a number or decimal
string from 1 to 65535. On a write without a port, the API imports one
from a known launch command or assigns an unclaimed number. On first
access it upgrades original nine-column launcher files with or without the
sample header. It validates the old rows before replacing the file. Back
up existing tables before upgrading if you also use older versions of MLC.

`model-id` is one optional ID. Use `get launchers demo model-id` for that
ID and `get launchers demo model-id.description` for the linked description.
Description, run requirements and technical data accept multiline strings.
The serializer escapes them on disk as described in [the table layouts](../../doc/TABLES.md).
`olrgs` remains an alias for `olargs`.
