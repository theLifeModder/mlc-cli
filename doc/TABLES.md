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
id <:_:> launch-cmd <:_:> info-cmd <:_:> model-name <:_:> repository(or 'no-repo') <:_:> owner(or 'no-owner') <:_:> :olargs-id::olargs-id::olargs-id...olargs-id: <:_:> :llargs-id::llargs-id::llargs-id...llargs-id: <:_:> :mcp-id::mcp-id::...::mcp-id:
```

## launchergrps.db

```text
id <:_:> :launcher-id::launcher-id::...::launcher-id: <:_:> :olargs-id::olargs-id::...::olargs-id: <:_:> :llargs-id::llargs-id::...::llargs-id: <:_:> :mcp-id::mcp-id::...::mcp-id: <:_:> :mcpgrp-id::mcpgrp-id::...::mcpgrp-id:
```

## servers.db

```text
id <:_:> :modelfile::modelfile::...::modelfile: <:_:> :launcher-id::launcher-id::...::launcher-id: <:_:> :launchergrp-id::launchergrp-id::...::launchergrp-id: <:_:> :olargs-id::olargs-id::...::olargs-id: <:_:> :llargs-id::llargs-id::...::llargs-id: <:_:> :mcp-id::mcp-id::...::mcp-id: <:_:> :mcpgrp-id::mcpgrp-id::...::mcpgrp-id:
```
