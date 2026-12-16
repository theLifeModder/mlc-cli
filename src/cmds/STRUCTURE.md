# Application structure

Each command has its own Python handler. The Click parser in
[`src/cli.py`](../cli.py) collects flags and arguments into a request.
[`src/controller.py`](../controller.py) routes requests, scopes storage
transactions and chooses terminal or formatted output. The original Bash
controller proposal was superseded when the project adopted Python for
parsing and orchestration. Bash owns the two backend CLI adapters.

| Location | Responsibility |
| --- | --- |
| `bin/mlc`, `bin/llm`, `bin/mcp` | Enter the same CLI under the selected name. |
| `src/cmds/common.py` | Validate IDs, split lists and apply configuration references. |
| `src/cmds/llm/arg.py` | Create and edit named backend option sets. |
| `src/cmds/llm/add.py` | Register one model launcher. |
| `src/cmds/llm/grp.py` | Create, replace or extend launcher groups. |
| `src/cmds/llm/srv.py` | Change server membership and top-level settings. |
| `src/cmds/llm/run.py` | Take a snapshot, release its lock, then preview, cache or supervise. |
| `src/cmds/mcp/add.py`, `grp.py` | Register endpoints and group IDs. |
| `src/storage.py` | Map application lookups and commands to the shared database engine. |
| `data/API/` | Own schema, serialization, file locking, atomic writes, traversal and the standalone database CLI. |
| `lib/models/` | Encode launcher descriptors, resolve layered options, assign ports and cache weights. |
| `lib/models/catalog.py` | Register source identities, share model records and merge metadata. |
| `lib/models/metadata/` | Inspect model files and source data without loading the model. |
| `lib/backends/` | Run fixed Bash adapters, check readiness and manage child lifetimes. |
| `lib/resources/` | Sample process trees and apply limits with Linux and macOS memory providers. |
| `lib/mcp/` | Configure private chat endpoints and bridge MCP discovery and tool calls. |
| `lib/display/` | Format plain text and JSON results. |
| `lib/terminal/` | Keep navigation state, curses rendering and session input separate. |
| `lib/infra/` | Hold development utilities independent of runtime code. |

To add a command, define its grammar in the CLI, register it with the
controller and put its logic in the appropriate family directory. Use
`Store` for persisted data. Resolve model and option references before
launch, keep long-running processes outside the database transaction,
and pass arguments to the backend scripts as arrays.
