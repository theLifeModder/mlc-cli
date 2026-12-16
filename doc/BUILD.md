# MLC implementation handoff

## Resume here

Use the latest main branch on theLifeModder/mlc-cli. Read this file first,
then doc/README.md for user workflows, doc/TABLES.md and data/API/schema.json
for the fixed database format. Push each working increment to main, updating
this checklist and verifying a fast-forward. Write descriptive commit
subjects and explain the behavior changed and checks run in each body.
Keep the root README's **Design** and **Implementation** sections current
whenever the user gives new design or implementation information. Record
intent and program flow under Design, concrete module contracts and
implementation decisions under Implementation. Mark deferred work clearly. Keep the current version until
asked to change it. Use isolated data for tests. No production data belongs
in commits.

- [x] Shared table engine and application store (00e9ef6). Database API smoke test and isolated create, replace and traversal checks pass.
- [x] CLI, controller, display, named arguments, MCP records and queries.
- [x] Launchers, groups, server membership and overrides.
- [x] Model resolution, port allocation, cache preparation and backend scripts.
- [x] Process supervision, resource monitoring and MCP integration.
- [x] Interactive lookup and display helpers.
- [x] Integration tests and user documentation.

The main implementation is complete. See the checkpoint index for validation.
The original Bash-controller proposal in src/cmds/STRUCTURE.md is superseded by the user's Python design.
The existing ts framework, its independent unittest suite and mlcp are
separate development tools. This task covers the main program only.

## Components and contracts

1. **Shell entry points.** bin/mlc is a small executable that finds the repo
   from its own path. Direct llm and mcp invocations are equivalent to
   mlc llm and mlc mcp. Allow symlink use from other working directories.
2. **Parsing.** src/cli.py owns Click commands, flags, positional data,
   argument validation and help. Pass a structured request to src/controller.py.
   Only the controller chooses which application handlers and helpers to run.
   The controller formats successes, routes interactive requests and makes
   failures readable on stderr with a nonzero exit. Print lscmds with one
   line per command. Load terminal and monitoring dependencies on demand.
3. **Storage.** src/storage.py exposes Store over data/API/database.py and
   storage.py. Hold a single directory transaction around multi-table reads
   and changes. Validate references before writing. Keep the original
   launcher header, one record per line and every field in schema order.
   Never run text from a database as a shell command. Only the API touches
   table contents. MLC_DATA_DIR overrides the data/tables directory.
4. **Commands.** Use one Python handler per command under src/cmds/llm/
   (arg, add, grp, srv, run) and src/cmds/mcp/ (add, grp). Put shared
   list parsing, ID validation, reference checks and deduplication in a
   common helper. Keep order and spaces in option strings. Split list
   arguments on double colons. Create l or o option sets, edit them by ID
   with one add and/or remove clause, or append a bare option string.
   Save HTTP(S) MCP URLs and allow group creation and extension.
5. **Launchers.** Use -L for llama-server, -O for Ollama, -H for Hugging
   Face. HF alone selects llama-server unless --owner selects Ollama.
   Combine HF with either explicit engine. Store model, repository, owner,
   launch and information commands and option/MCP IDs in launchers.db.
   Persist a numeric port in its own column for every launcher. The column
   is authoritative. The descriptor also records an explicitly supplied port. Decode only known
   layouts and pass an argv vector to fixed scripts. A launcher may store
   MCP IDs only. Resolve MCP groups to their members there.
6. **Composition.** llm grp --create creates or replaces membership. Without
   it extend an existing group. llm srv accepts direct launchers, groups
   and anonymous local model files. Support llm srv --rm ID... SERVER.
   Expand references at run time. Higher nonempty settings replace lower
   settings by category (server, then launcher group, then launcher).
   Do not change child records. Resolve MCP group membership dynamically
   for groups and servers. Validate ambiguous IDs, missing members, file
   paths and port conflicts before spawning.
7. **Model planning.** lib/models/ owns model references, safe shlex
   tokenization, port allocation and effective plans. Prefer explicit
   ports, otherwise assign available loopback ports. Use MLC_MODEL_DIR for
   caches. For Hugging Face GGUF models select a quantization, cache its
   files including shards and load by path. Local files use llama-server.
   Cache-only follows the full preparation path and calls the same Bash
   adapters. lib/backends/launch.sh gates exec after argv and environment
   setup. No Ollama daemon, pull, engine or gateway runs in this mode.
8. **Backend execution.** lib/backends/llama-server.sh and ollama.sh are
   the only shell adapters to the engines. Pass arrays without eval.
   Start one private loopback daemon per Ollama model with OLLAMA_HOST
   and OLLAMA_MODELS. Wait for readiness before a noninteractive ollama
   run preload. Probe llama-server /health. Print the effective endpoints,
   support a preview without launching and stay in the foreground while
   supervising the children. Clean up the entire session on Ctrl-C,
   termination, startup failure or unexpected child exit.
9. **Resource protection.** lib/resources/ selects the OS memory provider.
   Use psutil for process trees, RSS, CPU and available memory. Account for
   Linux container memory limits. Warn before the critical threshold and
   stop only owned process groups under critical pressure. Support a memory
   budget, graceful termination, bounded escalation and cleanup of helpers.
   Use Unix process groups on Linux/macOS, WSL for Windows. Never stop an
   existing external daemon. Keep resource checks active during startup.
10. **MCP.** lib/mcp/ handles attached HTTP endpoints. Ollama has no native
    MCP flag and llama-server's current native config expects stdio. Use
    a dedicated optional loopback chat adapter for configured models with
    the MCP Python client and backend OpenAI-compatible chat endpoints.
    Keep raw inference endpoints available. Advertise only configured
    tools, require explicit authorization for calls, bound tool rounds
    and protect the companion endpoint. No tool execution during cache-only.
11. **Presentation.** lib/display/ owns human and JSON rendering. Support
    objects.TYPE.ID paths, related type/member paths, collections, individual
    fields, recursive expansion, -j and -r. lib/terminal/ separates interactive
    state, terminal drawing and session control. Start with Objects, then
    All IDs or By Type. Support nested expandable items, mouse and keyboard,
    scrolling, resize and terminal restoration. Use the gray theme with
    outlined buttons, red unvisited, orange visited and green detail text.

## Verification and delivery

Run bash data/API/test.sh and python3 lib/infra/ts/compare.py framework
database. Add CLI-level tests for creation, editing, traversal, precedence,
both engine paths, cache-only, isolation and errors. Use temporary tables,
small fake backend executables with loopback health endpoints, actual
process cleanup checks, synthetic resource readings, MCP protocol tests
and a pseudo-terminal session. Cover real model inference only where a
backend and small model are available. The cloud image has no preinstalled model engines. CPU builds were
verified in temporary directories only. Explicitly state any unverified live integrations.
Add a root README with dependencies, examples, data and model directories,
MCP usage and limits, startup, resource thresholds and teardown. Leave a
verified GitHub commit for the user.

## Current changes

- Cache-only now validates backend availability, ports and resources,
  prepares files and MCP configuration and reaches the execution boundary
  for each command. No process is raced against a stop signal. Ollama's
  internal weight download still occurs at real preload. All 19 tests passed.
- 889e717 fixed cache-only. 8c1c08f added README design and implementation
  sections. The API now migrates legacy launcher rows, assigns stable ports
  and supports a scalar model-id link to the eighth table, models.db.
  API smoke checks and 23 tests passed. Port probes allow prompt restarts
  after TIME_WAIT.
- ec92ceb added the schema and port migration. Models are now registered
  during llm add and for anonymous server files. Model inspection happens
  outside storage locks, including after Ollama preload. Tests cover GGUF
  headers with tokenizer arrays first, split files, both Ollama manifest
  layouts and shared sources. All 26 tests passed.
- 67b3637 registered model identities and local readers. Publisher lookups
  now cover Hugging Face cards, label and quantization tables, Ollama
  listings and registry manifests. Local matching requires a unique
  filename and matching size. Set MLC_METADATA_OFFLINE=1 for private tests.
  No hardware estimate is inferred from file size. The CLI and paired
  catalog tests passed with the rest of the suites (34 unittest cases and
  18 paired cases, some overlapping). Verified a real Ollama listing,
  registry manifest, Hugging Face RAM table and offline cache-only run.
  An initial repository-level parameter count belonged to a different file.
  Header dimensions confirmed 24,407,712 elements for stories15M-q4_0.
  Both live engines returned HTTP 200 and stopped after one interrupt.

## Checkpoint index

- 00e9ef6 extracted the reusable table engine and added the application store.
- 47939b8 recorded the cross-component design and handoff procedure.
- 7315925 added the entry points, Click parser, controller, MCP and option
  handlers, plain output and recursive lookup. Smoke checks used temporary rows.
- 931b1d3 added launcher descriptors, group and server mutations and override
  references. Verified group extension, member removal and a nested field read.
- d4f0e87 delivered the plan builder, cache resolver and two Bash adapters.
- lib/resources now supplies Monitor.check(pids) for supervised sessions.
  Call it before each spawn and on every wait. Synthetic warning and
  critical pressure checks passed. Darwin still requires a live macOS test.
- 5d48655 implemented the resource guard. 93e7d3c added llm run, health
  checks, Ollama preload and process-group cleanup.
- lib/mcp now starts an authenticated companion only on plans with MCP
  references. Four launch integration tests pass with loopback allowed.
  See 2b33b32 for the complete adapter and protocol test.
- lib/terminal provides a snapshot browser, separate curses renderer and
  session controller. Navigation and pseudo-terminal restoration tests pass.
  Remaining work covers the full command matrix, documentation and final
  packaging checks.
- 4229814 implemented the terminal UI. Live Linux tests subsequently loaded
  stories15M-q4_0.gguf with llama.cpp b13361 and Ollama 0.40.22, obtained
  generated tokens from both backends simultaneously, and verified both
  ports closed on Ctrl-C. The temporary Ollama CPU setup used llama-server
  beside the ollama binary. A real Hugging Face cache-only run uncovered
  an offline snapshot bug. The fix passed online then HF_HUB_OFFLINE=1.
- 4ca6ce9 fixed GGUF cache reuse and shard resolution. Paired ts and
  unittest application checks now cover option editing (including a bare
  "-c 4096" option), atomic group edits, anonymous files and inherited MCP
  settings. Run python3 lib/infra/ts/compare.py framework database cli.
- e3ef044 paired the main CLI tests. The resource supervisor now includes
  transient Ollama clients in RSS reporting and ends a signal-requested
  session cleanly. In a fresh venv, pip check and all 18 application tests
  passed with loopback sockets enabled. Finalize documentation and verify
  the pushed tree and combined suites.
- 6bc79f1 finalized signal handling, process accounting and resource tests.
  The root README now documents setup, usage, cache requirements, security
  and limits. src/cmds/STRUCTURE.md maps responsibilities to actual files.
  Validate new changes with the three commands under Development in README.md.
  macOS hardware and third-party production MCP endpoints remain untested.
- a279a49 added the setup guide and updated module map. A clean checkout
  passed the database smoke suite, all 17 paired cases (12 framework,
  2 database, 3 command) and 18 application unittests. Some tests overlap.
  The live mixed-server check generated six tokens through each engine,
  received HTTP 200 twice and confirmed both listening ports closed after
  one Ctrl-C. No table changes remained. The clean install also exposed a
  deprecated Click stdin helper, now replaced with sys.stdin.read().

## Repeating the live Linux check

Use a temporary MLC_DATA_DIR and MLC_MODEL_DIR and a small, trusted GGUF.
Create an Ollama model from the same weights in a separate setup daemon
with OLLAMA_MODELS set to the MLC model directory's ollama subfolder.
Stop the setup daemon. Add one -L file launcher and one -O named Ollama
launcher, group them and run that server. Send a small non-streaming
request to /completion on llama-server and /api/generate on Ollama.
Check both responses for generated tokens. Interrupt MLC and verify both
ports close. The repository contains no model weights or engine binaries.
