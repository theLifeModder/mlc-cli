# Run each scenario in an isolated project with a private log.
set -eu
child=$(mktemp -d "$PWD/child.XXXXXX")
units="$child/test/unit-tests"
mkdir -p "$units" "$child/home"
receipt="$child/receipt"
errors="$child/errors"
log="$child/home/ts/out/sessiondata.log"
inputs="$TS_PROJECT_DIR/test/inputs"
export HOME="$child/home" PATH="$TS_PROJECT_DIR:$PATH"
unset TS_TESTS_DIR
cd "$child"

check_command() {
    local expected=$1 status=0
    shift
    "$@" > "$receipt" 2> "$errors" || status=$?
    tasserteq "$status" "$expected"
    ta '+ ! grep -q Traceback "$errors" +'
}

run_child() {
    local expected=$1
    shift
    check_command "$expected" ts test "$@"
}
