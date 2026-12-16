# ts test

Run named Bash tests and groups with Python 3.9+ and Bash 4+ on a Unix
system. The runner uses only the Python standard library. Run trusted
projects only. A temporary directory isolates working files, but scripts
and command operands have the same permissions as your shell.

Add **this directory** to PATH so both `ts` and the `testgroup` interpreter
are available. The directory can be copied to another project intact.
From the MLC project root, try the two example tests with the database
API's Click dependency installed.

```bash
export PATH="$PWD/lib/infra/ts:$PATH"
ts test option-roundtrip
ts test database
ts test framework
ts test mcp-lookup option-roundtrip
```

## Discovery and execution

`ts test ID [ID ...]` looks upward from the current directory for
`test/unit-tests/`. Set `TS_TESTS_DIR` to override that directory. Its parent
contains the optional `groups.json` and `runwhen.json`. That parent's parent
is the project root. The runner sets `TS_PROJECT_DIR` and `TS_TESTS_DIR`
to absolute paths for tests.

Each extensionless file in `test/unit-tests/` supplies its own ID. Use
lowercase words separated by hyphens. Hidden files are ignored. Each test
gets a fresh noninteractive Bash process and can be a plain text file
without execute permission. Tests share a temporary working directory
under `test/` for the session. It is removed at the end. Use unique names
for files that concurrent tests should keep separate.

Targets execute in argument order, including repeats. A failure does not
stop a group or prevent later targets from running. Exit statuses are
`0` for success, `1` for failed tests and `2` for usage, configuration or
receipt errors. Supply at least one ID. Fixtures, run orders, manifests
and `ts configure` are deferred. A group requesting a fixture is rejected
before running any tests.

## Bash tests

For example, save this as `test/unit-tests/arguments`.

```bash
#!/usr/bin/env bash
set -eu
value='two words'
ta 'TRUE'
tassert '+ test -d "$TS_PROJECT_DIR" +'
tae '+ printf "%s" "$value" +' "$value"
ta '+ printf 42 +' '- == -' '42'
tag '+ printf 42 +' 41
tal -0.5 1
to 'reports/arguments.log'
```

| Keyword | Short name | Passes when |
| --- | --- | --- |
| `tassert VALUE` | `ta` | The string is `true`, `one` (case insensitive) or `1`, or a single command exits zero |
| `tassert A '- == -' B` | `ta` | Both operands have identical text |
| `tasserteq A B` | `tae` | Both operands have identical text |
| `tassertgt A B` | `tag` | A is numerically greater than B |
| `tassertlt A B` | `tal` | A is numerically less than B |
| `tassertge A B` | | A is numerically greater than or equal to B |
| `toutput FILE` | `to` | Adds another destination for the whole receipt |

Use regular Bash strings and variables. Quote variables to preserve spaces.
A value wrapped in plus signs, such as `'+ printf 42 +'`, runs as Bash code
in a subshell with access to test variables and functions. Never supply
untrusted input in that form. Separate delimiter words also work for simple
commands, e.g. `ta + test -f file +`. Use a single quoted command operand
for pipelines and redirection. Equality also accepts `==` and `'-==-'`.

Comparisons use command stdout with trailing newlines removed. Numeric
comparisons accept signed integers and decimals. A false assertion records
a failure and returns zero, even under `set -e`. A malformed assertion or
wrong operand type records a failure and returns 2. All assertions must pass.
A nonzero script exit fails the test. Without assertions, the standalone word
`fail` on stdout also fails the test, regardless of case. Stderr is captured
for diagnostics.

## Group files

A JSON group lists tests and can include a file group. For example,
`test/groups.json` can contain the following.

```json
{
  "groups": [
    {"id": "checks", "fixture": "none", "tests": ["arguments", "smoke"]}
  ]
}
```

A file group can call other groups, including JSON groups. Save the next
example as `test/unit-tests/smoke`, alongside tests named `startup` and
`shutdown`.

```bash
#!/usr/bin/env testgroup
toutput 'reports/smoke.log'
ts test startup shutdown
```

File groups are lists of calls. Each line can use `ts test ID ...`, a bare
ID, `./ID`, `bash ID`, `testgroup ID` or `toutput FILE` / `to FILE`.
Comments and shell quoting work. Arbitrary shell statements belong in the
individual tests. Run with `ts test smoke` or make the group executable
and run it directly using its shebang.

Keep IDs unique. A duplicate emits a warning. Files take precedence over
JSON definitions, then the first JSON definition wins. Missing targets and
dependency cycles are rejected before tests start.

## Conditional runs

In `test/runwhen.json`, the entry's `id` names what to run. Each array
lists targets that trigger it. Omit unused keys or set them to `"none"`.

```json
{
  "tests": [
    {"id": "prepare", "run-conditions": {"before": ["checks"]}},
    {"id": "monitor", "run-conditions": {"with": ["startup"]}},
    {"id": "diagnose", "run-conditions": {"onfail": ["startup", "shutdown"]}},
    {"id": "verify", "run-conditions": {"onpass": ["checks"]}},
    {"id": "cleanup", "run-conditions": {"after": ["checks"]}}
  ]
}
```

Each matching occurrence triggers independently. Before hooks finish first.
With hooks run concurrently with the target. After both finish, the runner
runs after hooks, then the matching outcome hooks. A hook listed for both
after and the matching outcome runs once. A group's outcome reflects its
members. Hook failures count toward the session and do not change the
target's own outcome.

## Receipts

A session prints one receipt to stdout and appends it to
`~/ts/out/sessiondata.log`. Every test invocation appears with PASSED or
FAILED, followed by its captured output. Concurrent tests appear in
completion order. `toutput` adds files for the same full session receipt.
Relative paths resolve from the project root, so they survive temporary
directory cleanup. Parent directories are created as needed.

## Verifying the runner

Run `./ts test framework` from this directory to test ts with ts. The
`framework` file group launches small temporary projects, including tests
that deliberately fail. The outer tests verify assertions, exit codes,
conditional execution, group completion and the contents of the logs.
Each child has a temporary home, keeping expected failures out of your
normal session history. MLC also exposes this suite from its project root.

For a check independent of ts, run `python3 -m unittest discover -s tests -v`
from this directory.
These tests launch real subprocesses in temporary projects with isolated
home directories. They use Python's unittest assertions to check ts.

## Comparing the two suites

Run `python3 compare.py` from this directory to see each framework case
alongside its Python unittest counterpart. From the MLC root, include
the database cases with the following command.

```bash
python3 lib/infra/ts/compare.py framework database
```

The two suites exercise the same cases in separate temporary projects.
For the assertion tests, both run the exact Bash snippets in `test/inputs/`.
The ts suite checks the results using its own assertions. Python checks
the subprocess status, output and files with unittest directly. The
comparison reads the current run and keeps its logs in a temporary home.

For a project group named `database`, define counterparts in
`test/test_database.py`. A method called `test_mcp_lookup` pairs with the
ts test `mcp-lookup`. Use each ID once per comparison. The built-in
`framework` group always uses this directory's `tests/test_ts.py`.

The command exits zero only when every case in both suites passes and
pairs uniquely. The report distinguishes a disagreement from two failures,
and flags missing, repeated or incomplete cases. Diagnostics go to stderr.
