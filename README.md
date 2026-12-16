# MLC

MLC saves local model launchers, groups them into named servers and runs
llama.cpp and Ollama together. A server can include individual launchers,
groups, local GGUF files and HTTP MCP tools. Configurations live in eight
ordered text tables. No database daemon is required.

## Setup

Use Linux, macOS or WSL with Python 3.10+, Bash and a UTF-8 terminal. Install
[llama.cpp](https://github.com/ggml-org/llama.cpp) for `llama-server` or
[Ollama](https://ollama.com/) for `ollama`. Put the desired executables on
PATH. You can configure, inspect and preview servers without either engine.

From the checkout root, run the following to prepare a shell.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
export PATH="$PWD/bin:$PATH"
export MLC_DATA_DIR="$HOME/.local/share/mlc/tables"
export MLC_MODEL_DIR="$HOME/.cache/mlc/models"
mlc lscmds
```

The data directory above keeps your settings outside Git. Without
`MLC_DATA_DIR`, MLC uses the checkout's **tracked** `data/tables/` files.
Keep credentials out of option strings, URLs, previews and commits. MLC
creates the tables in a new, empty directory on first use. To access an
existing database, point the variable at its table directory.

You can also use `./mlc`, `./llm` and `./mcp` at the project root.
`mlc llm` and `mlc mcp` accept the same arguments as the shorter names.

## First server

Try a small Ollama model. Previewing a plan reads configuration only.
The last command starts a dedicated local daemon, preloads the model
and stays in the foreground. Initial loading can download model weights.

```bash
llm add -O small smollm2:135m
llm srv -- demo small
llm run --dry-run demo
llm run demo
```

Use the URL printed for each model. Stop the session with **Ctrl-C**.
MLC terminates its own processes together if any required backend fails.
It leaves pre-existing daemons alone.

## Configure a mixed server

Use a real GGUF file in place of the example path. A quoted string can
hold several options separated by `::`. Quoted arguments within a string
survive tokenization. The adapters pass argument arrays without shell
evaluation.

```bash
llm arg -c l '--threads 4::--ctx-size 2048' cpu
llm arg -r '--threads 4' -a '--threads 2' --id cpu
llm arg -c o -a '--keepalive 15m' warm
llm add -L -p 8090 -l cpu local "$HOME/models/my model.gguf"
llm add -O -o warm other smollm2:135m
llm grp --create pair local::other
llm srv -- mixed pair
mlc lookup -jr objects.servers.mixed
llm run --dry-run mixed
llm run mixed
```

| Command | Behavior |
| --- | --- |
| `llm arg -c l OPTIONS ID` | Create a llama-server option set. Use `o` for Ollama. |
| `llm arg OPTIONS ID` | Append options to the existing set. Alternatively use one `-a` and/or one `-r`. Use `-a` for flags that match MLC flags. |
| `llm add [FLAGS] ID MODEL` | Save a launcher. `-L` selects llama-server and `-O` selects Ollama. `-p` reserves a port at launch. |
| `llm grp -c NAME ID::ID` | Create or **replace** a launcher group. Omit `-c` to extend it. |
| `llm srv [FLAGS] -- NAME MEMBER ...` | Create or extend a server. A local file becomes an anonymous llama-server model. |
| `llm srv --rm ID ... NAME` | Remove directly attached named launchers or groups. Anonymous files have no ID. |
| `llm run [-c] [--dry-run] NAME` | Serve, prepare the cache only, or inspect the resolved plan. |
| `mcp add ID URL` | Register an HTTP or HTTPS Streamable HTTP endpoint. |
| `mcp grp NAME ID::ID` | Create or extend an endpoint group. |

Use `-l/--largs`, `-o/--oargs` and `-m/--mcp` on launchers, groups or
servers. Repeat a flag or join IDs with `::`. For each category, the first
nonempty setting wins, starting at the server, then the launcher group,
then the launcher. The lower-level data stays intact. Identical references
to a launcher run once. Conflicting overrides for the same launcher are an
error. Use separate launcher IDs to run multiple instances.

IDs are case sensitive. Use names like `work-model`. Dots delimit paths and
colons delimit lists, so neither belongs in an ID. Model names and URLs can
contain both. Each launcher saves a port. When you omit `-p`, MLC chooses
an unused number starting at 8080 for llama-server or 11434 for Ollama.
It checks the saved port again at startup. If another process has taken
the port, release it or use a different launcher. Anonymous files and chat
endpoints get session ports starting at 8080 and 12000 respectively.
A preview shows candidate ports and does not probe the network.

## Models and caching

- For a local file, use `-L`. A bare filename is looked up in the current
  directory and then in `MLC_MODEL_DIR`. Without a backend flag, existing
  files and GGUF names select llama-server. Other names select Ollama.
- Use `llm add -H ID owner/repo:Q4_K_M` for Hugging Face models. Hugging Face mode selects llama-server
  unless `--owner` selects Ollama or an explicit backend overrides it.
- For llama-server, MLC downloads a matching GGUF and all its numbered
  shards under `$MLC_MODEL_DIR/huggingface`. Without a quantization it
  prefers Q4_K_M, then the first available GGUF. Set `HF_TOKEN` in the
  environment if needed. Cached snapshots can be reused offline.
- Managed Ollama daemons share `$MLC_MODEL_DIR/ollama`. Their option sets
  are passed to `ollama run` during preload. The default keepalive is
  indefinite. Run options do not set inference parameters for other
  clients' subsequent requests.
- `--cache-only` runs launch preparation for every model, including port
  checks, backend discovery, local file checks, Hugging Face GGUF downloads,
  resource checks, MCP configuration and both Bash adapters. Each adapter
  stops just before executing its backend. No daemon, preload or chat
  listener starts. Saved settings stay intact and no existing Ollama daemon
  is needed. Downloads performed internally by `ollama run` still happen on
  the first real run. Backend-specific options are checked by the engine
  only when it runs. Use `--dry-run` for a preview without preparation.
- The model directory defaults to `~/.cache/mlc/models`.

```bash
llm add -H quant owner/repo:Q4_K_M
llm add -H --owner owner via-ollama repo:Q4_K_M
llm srv -- prep quant
llm run --cache-only prep
```

## Model information

MLC registers a model when you add a launcher or attach a local file to a
server. It looks for descriptions, strengths, types, technical details,
download links, sizes and machine requirements in public Hugging Face
and Ollama listings. Unknown fields stay empty. This information is
descriptive. A publisher's RAM figure does not guarantee that a group
of models fits on the host.

For a local GGUF, MLC can send the filename stem to Hugging Face search
during registration. It keeps a result only when one returned filename
matches and its byte count agrees. The model file and local directory
are never submitted. Renamed files may have only local metadata.
Set `MLC_METADATA_OFFLINE=1` before registration to skip public lookups.
This keeps metadata local while allowing explicit model downloads.
`HF_HUB_OFFLINE=1` also turns off public metadata lookups.

```bash
mlc lookup launchers.local.model-id
mlc lookup launchers.local.model-id.run-requirements
mlc lookup -j models
```

## Inspect saved objects

```bash
mlc lookup objects
mlc lookup -j objects.launchers
mlc lookup launchers.local.port
mlc lookup -j models
mlc lookup launchers.local.model-id.size-bytes
mlc lookup -j models.local
mlc lookup objects.servers.mixed.launcher-groups.pair.launchers.local.model-name
mlc lookup -r launcher-groups.pair
mlc lookup -i
```

Queries start with `objects` or directly with an object type. Supported
types are `models`, `launchers`, `launcher-groups`, `servers`, `llargs`, `olargs`,
`mcp-servers` and `mcp-server-groups`. End with a type for a collection,
an ID for its record, or a field for its value. Use `-r` to expand
references and `-j` to print JSON.

In the interactive browser choose **Objects**, then **All IDs** or **By
Type**. Click or use arrow keys and Enter to navigate. Open an item under
**:ITEMS:** to expand its details in place. Left or Escape goes back, Page
Up and Page Down scroll, and Q quits. A session reads a snapshot. Reopen
the browser to pick up later edits.

## MCP chat

```bash
mcp add docs http://127.0.0.1:9000/mcp
mcp grp tools docs
llm srv -m tools -- assistant small
llm run assistant
```

An MCP group on a launcher is resolved into its endpoint IDs at creation.
On a group or server it remains a live reference. The model keeps its native
inference endpoint. A separate **loopback-only** chat endpoint connects
configured MCP tools to either engine. Use the printed `/v1` URL and read
the bearer key from the printed session-only file. A tool-capable model
and reachable Streamable HTTP servers are required.

The companion supports authenticated `GET /tools`, `GET /v1/models` and
non-streaming `POST /v1/chat/completions`. Requests use
`Authorization: Bearer <key>`. The companion exposes tool definitions but
returns proposed calls to the client by default. Send
`X-MLC-Allow-Tools: yes` **only for trusted requests and endpoints** to let
the model execute configured tools and send results back for up to four
rounds, at most eight calls each. This can cause changes on remote systems.
The native backend port has its own access rules and receives no MCP calls
automatically. Session keys are removed on shutdown.

## Resource limits

MLC checks available memory before each child starts and during startup
and serving. On Linux it also checks cgroup v2 working memory. It samples
system CPU and the summed resident memory of the managed process trees.
RSS can double-count shared pages. CPU pressure produces a warning. Memory
pressure or an RSS limit can stop the session. These checks are best-effort
and do not measure GPU VRAM or prevent all out-of-memory conditions.

| Environment variable | Default | Meaning |
| --- | ---: | --- |
| `MLC_MEMORY_WARN` | 85 | Warn at this percentage of system or cgroup RAM used. |
| `MLC_MEMORY_STOP` | 95 | Stop the session at this percentage. Must exceed the warning threshold. |
| `MLC_MAX_RSS_MB` | 0 | Optional total session ceiling in MiB. Zero disables this ceiling. |
| `MLC_START_TIMEOUT` | 600 | Seconds allowed per readiness or preload step. |

Warnings are rate-limited. On shutdown MLC signals the process groups it
started, allows three seconds for termination and kills remaining members.

## Design

MLC has two jobs. It keeps a reusable description of a serving setup, and
it runs that setup on demand. A **model** describes the weights and their
source. A **launcher** describes how to run one model, including its engine,
port, option sets and MCP connections. Several launchers can use the same
model with different settings. A **server** names a composition of launchers,
launcher groups and local files. One invocation can manage many small
processes across both llama-server and Ollama.

A saved server is a set of references. At launch, MLC resolves membership
and applies overrides for that run. Editing a group or server leaves each
member's settings intact. The same relationships should be navigable from a
shell script, a human-readable lookup or the interactive terminal.

The controller owns the flow of work. A lookup needs storage and a display
helper. Interactive lookup also needs a terminal session. A launch needs a
plan, model files, engine adapters and a resource monitor. Only the helpers
needed by the selected operation should run. The monitor warns under pressure
and can shut down the session's own processes to protect the host.

**Preview, preparation and serving** share a plan. A preview explains the
plan. Cache-only follows the launch path up to the point where each backend
would begin processing the command, preserving saved configuration. Serving
continues past that point and supervises the running processes.

Model information should retain the publisher's wording, units and hardware
requirements. Local files can lack a known source or have a new name.
Incomplete metadata is valid. A missing description should never prevent
a local model from running. Launcher settings and model facts have
different lifetimes. Changing an option set or choosing a different
port should leave the model's description and requirements intact.

## Implementation

1. The `mlc`, `llm` and `mcp` entry points select a command. Python and
   Click in [src/cli.py](src/cli.py) parse flags and operands into a request.
   [src/controller.py](src/controller.py) chooses the operation, scopes
   storage access and returns results. Each command has its own handler in
   [src/cmds/](src/cmds/STRUCTURE.md).
2. [src/storage.py](src/storage.py) uses the same Python engine as the
   [Click database API](data/API/README.md). Each object type has a file
   under `data/tables/`. A record occupies one line in a fixed field order.
   The field separator is ` <:_:> `. A list is one field formatted as
   `:first::second:` or `::` when empty. Both option tables contain an ID
   and one option list. The API resolves related IDs across tables for dotted
   lookups. Directory locks and atomic file replacement protect updates.
   The launcher table ends in `port` and `model-id`. The stored port drives
   the launch even when the command text omits it. On first access the API
   upgrades the original nine-column table, preserving explicit ports and
   assigning numbers to the remaining records. The [model table](doc/TABLES.md#modelsdb)
   stores descriptions, lists of strengths and types, sizes, technical
   specifications, download URLs and machine requirements.
   [The catalog](lib/models/catalog.py) reuses a model record for the same
   source across ports and option sets. Its ID normally comes from the first
   launcher. Anonymous files get a generated ID. `launchers.ID.model-id`
   gives the actual ID. Use `launchers.ID.model-id.description` for its
   description. Older launchers acquire links on their next preparation.
   [Metadata readers](lib/models/metadata/) inspect GGUF headers, shard
   sizes and local Ollama manifests without loading tensors or starting a
   daemon. Registration, preparation and successful Ollama preloads can
   fill in details as files become available.
   Publisher adapters read public Hugging Face repository metadata, model
   cards, tagged Ollama listings and registry manifests. They preserve
   source units, separate byte counts from memory requirements, and use
   the selected quantization's row when the card supplies a size table.
   GGUF headers and tensor dimensions supply file-specific facts. Source
   metadata is kept under `technical-data`. A Hugging Face download URL
   points to the selected file or first shard. An Ollama URL points to its
   registry manifest. Source lookups run outside database locks.
3. [lib/models/](lib/models/) resolves references, options, model locations
   and ports. It builds argument lists from known command formats. Stored
   commands are never evaluated as shell code. The controller releases its
   database lock before downloads and process supervision.
4. [lib/backends/](lib/backends/) owns the Bash interfaces to llama-server
   and Ollama. Both modes call the same adapters with the resolved arguments
   and environment. Cache-only stops before `exec`. For serving, Python
   manages child lifetimes and readiness checks. [lib/mcp/](lib/mcp/)
   provides an optional authenticated chat endpoint for connected tools.
5. [lib/resources/](lib/resources/) selects a Linux or macOS provider and
   measures the host and child process trees. Linux also checks container
   limits. [lib/display/](lib/display/) formats plain text and JSON.
   [lib/terminal/](lib/terminal/) separates navigation, drawing and the
   lifetime of a curses session.
6. The development tools stay independent of the runtime. The reusable
   [ts framework](lib/infra/ts/README.md) lives entirely under `lib/infra/ts/`
   so it can become a separate project. The project-only `mlcp` utility is
   planned for simple test and version commands. Independent Python tests
   check the framework and MLC alongside tests written in the framework.

### Testing conventions

`ts test` uses Python for discovery and scheduling and Bash for test scripts.
Keep test scripts in `test/unit-tests/` and group and conditional definitions
in `test/groups.json` and `test/runwhen.json`. A `testgroup` shebang marks a
file group. Such groups can nest and can appear in JSON groups. IDs should
be unique. Duplicates warn, a failure does not stop the group and `with`
runs concurrently. Each test gets a child shell. The default working
directory is temporary and lives under `test/`.

Assertions accept Bash strings and variables, `'+ command +'` operands and
operators such as `'- == -'`. A single command passes on exit zero. True
strings are `true`, `one` and `1`, ignoring case. Equality compares text and
ordering compares numbers. A false assertion records failure and returns
zero so the script can continue. A type or syntax error returns nonzero.
Every assertion must pass. A nonzero script exit fails a test. Without
assertions the standalone word `fail` on stdout also fails it.

Each session prints a receipt with a result per test and appends it to
`~/ts/out/sessiondata.log`. Tests and file groups can add files with
`toutput`. Future work includes Click for the expanded ts CLI, fixtures
and dedicated environment shells using the configured working directory.
See [the testing design](doc/TESTING.md) for the longer-term plans.

## Development

```bash
bash data/API/test.sh
python3 lib/infra/ts/compare.py framework database cli
python3 -m unittest discover -s test -v
```

Tests use temporary storage. Integration tests need local loopback sockets
and a pseudo-terminal. They do not require installed engines or downloads.

- [Table layouts](doc/TABLES.md) and [database API](data/API/README.md)
- [Command organization](src/cmds/STRUCTURE.md) and [implementation handoff](doc/BUILD.md)
- [Testing guide](lib/infra/ts/README.md) and [original command specification](doc/README.md)
