# MLC database tables

Each record occupies one line in [data/tables/](../data/tables/). The [API schema](../data/API/schema.json) fixes the field order shown below. The separator is ` <:_:> `, including one space on each side.

A list occupies one field. Write `:first::second:` for two items, `:first:` for one, or `::` for none. The ellipses below indicate repetition. The launcher sample also shows the defaults for an omitted repository or owner.

## llargs.db

```text
id <:_:> :option_arg::option_arg::...::option_arg:
```

## olargs.db

```text
id <:_:> :option_arg::option_arg::...::option_arg:
```

## mcps.db

```text
id <:_:> url
```

## mcpgrps.db

```text
id <:_:> :mcp-id::mcp-id::...::mcp-id:
```

## launchers.db

```text
id <:_:> launch-cmd <:_:> info-cmd <:_:> model-name <:_:> repository(or 'no-repo') <:_:> owner(or 'no-owner') <:_:> :olargs-id::olargs-id::olargs-id...olargs-id: <:_:> :llargs-id::llargs-id::llargs-id...llargs-id: <:_:> :mcp-id::mcp-id::...::mcp-id: <:_:> port <:_:> model-id
```

## launchergrps.db

```text
id <:_:> :launcher-id::launcher-id::...::launcher-id: <:_:> :olargs-id::olargs-id::...::olargs-id: <:_:> :llargs-id::llargs-id::...::llargs-id: <:_:> :mcp-id::mcp-id::...::mcp-id: <:_:> :mcpgrp-id::mcpgrp-id::...::mcpgrp-id:
```

## servers.db

```text
id <:_:> :modelfile::modelfile::...::modelfile: <:_:> :launcher-id::launcher-id::...::launcher-id: <:_:> :launchergrp-id::launchergrp-id::...::launchergrp-id: <:_:> :olargs-id::olargs-id::...::olargs-id: <:_:> :llargs-id::llargs-id::...::llargs-id: <:_:> :mcp-id::mcp-id::...::mcp-id: <:_:> :mcpgrp-id::mcpgrp-id::...::mcpgrp-id:
```

Launcher ports are decimal numbers from 1 to 65535. The optional scalar
`model-id` points to `models.db`.

## models.db

```text
id <:_:> name <:_:> source <:_:> source-url <:_:> download-url <:_:> description <:_:> :strength::strength::...::strength: <:_:> :type::type::...::type: <:_:> format <:_:> architecture <:_:> parameters <:_:> quantization <:_:> context-length <:_:> size <:_:> size-bytes <:_:> run-requirements <:_:> technical-data
```

`size` preserves the source's display value. `size-bytes` is the exact count
when known. Description, run requirements and technical data use JSON string
escapes without outer quotes to keep line breaks and delimiters on one
physical line. The API returns the original text. Unknowns remain empty.

The source identifies one model across multiple launchers. `source-url`
is the publisher page. `download-url` is the selected Hugging Face file
(first shard for split files) or the Ollama registry manifest. Publisher
and local data in `technical-data` are keyed by origin as JSON text.
`run-requirements` keeps the published requirements, including applicable
memory table headings and the row for this file. These fields may be empty.
