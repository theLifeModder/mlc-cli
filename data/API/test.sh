#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export MLC_DATA_DIR
MLC_DATA_DIR=$(mktemp -d)
trap 'rm -r -- "$MLC_DATA_DIR"' EXIT
export MLC_SCHEMA="$PWD/schema.json"
cp ../tables/*.db "$MLC_DATA_DIR/"
cd "$MLC_DATA_DIR"
api=$(dirname "$MLC_SCHEMA")/db.py
# Start with just the shipped launcher header, even on an installed database.
python3 - "$MLC_SCHEMA" <<'PY'
import json
import pathlib
import sys
schema = json.loads(pathlib.Path(sys.argv[1]).read_text())
for name in schema["tables"]:
    path = pathlib.Path(name)
    assert path.is_file()
    header = schema["headers"].get(name)
    if header:
        assert path.read_text().splitlines()[0] == header
    path.write_text(header + "\n" if header else "")
PY

expect_error() {
    if "$api" "$@" >out.log 2>error.log; then
        echo "Unexpected success for $*" >&2
        exit 1
    fi
    grep -q '^Error:' error.log
}

[[ -z $("$api" read launchers.db) ]]
"$api" add llargs '{"option_arg":["--ctx-size 8192","--name \"two words\"","--url http://localhost:80"],"id":"cpu"}'
[[ $(cat llargs.db) == 'cpu <:_:> :--ctx-size 8192::--name "two words"::--url http://localhost:80:' ]]
[[ $("$api" get llargs cpu option_arg) == '["--ctx-size 8192", "--name \"two words\"", "--url http://localhost:80"]' ]]
echo '{"id":"gpu","option_arg":["--gpu 1"]}' | "$api" add olargs
"$api" add mcp-servers '{"id":"one","url":"https://one:8443/api"}'
"$api" add mcps.db '{"id":"two","url":"https://two"}'
"$api" add mcp-server-groups '{"id":"tools","mcp-id":["two","one"]}'
"$api" add models '{"id":"weights","strengths":["math","coding"],"types":["chat"],"run-requirements":"8 GB RAM"}'
"$api" add launchers '{"model-id":"weights","model-name":"Test Model","launch-cmd":"llama-server -m \"Test Model\"","info-cmd":"show model","id":"demo","llargs-id":["cpu"],"olargs-id":["gpu"],"mcp-id":["two","one"]}'
[[ $(tail -n 1 launchers.db) == 'demo <:_:> llama-server -m "Test Model" <:_:> show model <:_:> Test Model <:_:> no-repo <:_:> no-owner <:_:> :gpu: <:_:> :cpu: <:_:> :two::one: <:_:> 8080 <:_:> weights' ]]
[[ $("$api" get launchers demo port) == 8080 ]]
[[ $("$api" get launchers demo model-id.run-requirements) == "8 GB RAM" ]]
[[ $("$api" query objects.launchers.demo.models.weights.strengths) == '["math", "coding"]' ]]
expect_error add launchers '{"id":"bad","port":65536}'
[[ $("$api" read launchers) == "$("$api" get launchers demo)" ]]
"$api" add launcher-groups '{"id":"team","launcher-id":["demo"]}'
[[ $(cat launchergrps.db) == 'team <:_:> :demo: <:_:> :: <:_:> :: <:_:> :: <:_:> ::' ]]
"$api" add servers '{"id":"local","launchergrp-id":["team"],"mcpgrp-id":["tools"],"modelfile":["/tmp/my file.gguf"]}'
[[ $("$api" get launchers demo mcp-id) == '["two", "one"]' ]]
[[ $("$api" get launchers demo mcp-id.url) == '["https://two", "https://one:8443/api"]' ]]
[[ $("$api" query objects.servers.local.launcher-groups.team.launchers.demo.llargs.cpu.option_arg) == "$("$api" get llargs cpu option_arg)" ]]
[[ $("$api" query objects.servers.local.mcp-server-groups.tools.mcp-servers.one.url) == 'https://one:8443/api' ]]
[[ $("$api" query objects.launcher-groups.team.launchers) == "[$("$api" get launchers demo)]" ]]
[[ $("$api" query objects.olrgs) == "[$("$api" get olargs gpu)]" ]]
"$api" add launchers '{"id":"unrelated"}'
expect_error query objects.launcher-groups.team.launchers.unrelated
expect_error get servers local missing
expect_error get llargs unknown
expect_error read ../llargs.db
expect_error add launchers '{"id":"demo"}'
expect_error add llargs bad
expect_error add llargs '{"id":"bad","option_arg":["a::b"]}'
expect_error add llargs '{"id":"bad","option_arg":["a <:_:> b"]}'
expect_error add llargs '{"id":"bad","option_arg":["a\nb"]}'
expect_error add llargs '{"id":"bad","option_arg":"flag"}'
expect_error add llargs '{"id":"bad","unknown":"flag"}'
[[ $(wc -l < llargs.db) == 1 ]]
[[ $(wc -l < launchers.db) == 3 ]]
printf 'manual <:_:> :--first::--second two words:' > llargs.db
"$api" add llargs '{"id":"empty"}'
[[ $(wc -l < llargs.db) == 2 ]]
[[ $("$api" get llargs manual option_arg) == '["--first", "--second two words"]' ]]
[[ $("$api" get llargs empty option_arg) == '[]' ]]
expect_error get launchers demo llargs-id.option_arg
echo 'incorrect <:_:> missing colons' >> llargs.db
expect_error read llargs
grep -q 'llargs.db:3:' error.log
echo PASS
