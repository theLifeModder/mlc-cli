# Bash reads this once via BASH_ENV in each test process. Do not inject it
# again into programs under test that happen to launch Bash.
unset BASH_ENV

# A NUL-terminated event stream survives exit, subshells and redirected stdout.
_ts_event() {
    printf '%s\0' "$1" >> "$TS_EVENTS"
}

_ts_error() {
    _ts_event error
    printf 'ts: %s\n' "$1" >&2
    return 2
}

toutput() {
    if (( $# != 1 )) || [[ -z $1 ]]; then
        _ts_error 'toutput expects a filename'
        return 2
    fi
    _ts_event "file:$1"
}

# Only explicit +...+ operands contain Bash source. Run them in the test's
# shell context, preserving local variables and functions, but isolate side effects.
_ts_operand() {
    if [[ $1 == +*+ ]]; then
        if [[ ${1:1:${#1}-2} =~ ^[[:space:]]*$ ]]; then
            return 2
        fi
        if _ts_value=$(builtin eval -- "${1:1:${#1}-2}"); then
            _ts_status=0
        else
            _ts_status=$?
        fi
    else
        _ts_value=$1
        _ts_status=0
    fi
}

_ts_assert() {
    local _ts_mode=$1 _ts_pass=0 _ts_value _ts_status _ts_left _ts_right
    local _ts_number='^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)$'
    local -a _ts_args=()
    shift
    # In addition to '+ command +' and '- == -', allow separate delimiter words.
    while (( $# )); do
        case $1 in
            +)
                shift
                local _ts_cmd='' _ts_word
                while (( $# )) && [[ $1 != + ]]; do
                    printf -v _ts_word '%q' "$1"
                    _ts_cmd+="$_ts_word "
                    shift
                done
                if (( ! $# )); then
                    _ts_error 'unclosed command operand'
                    return 2
                fi
                _ts_args+=("+$_ts_cmd+")
                ;;
            -)
                if [[ ${2-} == == && ${3-} == - ]]; then
                    _ts_args+=('==')
                    shift 2
                else
                    _ts_args+=("$1")
                fi
                ;;
            *) _ts_args+=("$1") ;;
        esac
        shift
    done
    set -- "${_ts_args[@]}"
    if [[ $_ts_mode == assert && $# == 3 && $2 =~ ^(-[[:space:]]*==[[:space:]]*-|==)$ ]]; then
        _ts_mode=eq
        set -- "$1" "$3"
    fi
    if [[ $_ts_mode == assert && $# != 1 || $_ts_mode != assert && $# != 2 ]]; then
        _ts_error 'expected one truth operand or two comparison operands'
        return 2
    fi
    if ! _ts_operand "$1"; then
        _ts_error 'empty command operand'
        return 2
    fi
    _ts_left=$_ts_value
    if [[ $_ts_mode == assert ]]; then
        if [[ $1 == +*+ ]]; then
            if (( _ts_status == 0 )); then _ts_pass=1; fi
        elif [[ ${_ts_left,,} == true || ${_ts_left,,} == one || $_ts_left == 1 ]]; then
            _ts_pass=1
        fi
    else
        if ! _ts_operand "$2"; then
            _ts_error 'empty command operand'
            return 2
        fi
        _ts_right=$_ts_value
        if [[ $_ts_mode == eq ]]; then
            if [[ $_ts_left == "$_ts_right" ]]; then _ts_pass=1; fi
        else
            if [[ ! $_ts_left =~ $_ts_number || ! $_ts_right =~ $_ts_number ]]; then
                _ts_error "tassert$_ts_mode expects two numbers"
                return 2
            fi
            # Compare exact decimal values, including long integers and leading zeros.
            if "$TS_PYTHON" -c '
from decimal import Decimal
from sys import argv, exit
a, b = map(Decimal, argv[2:])
exit(0 if {"gt": a > b, "lt": a < b, "ge": a >= b}[argv[1]] else 1)
' "$_ts_mode" "$_ts_left" "$_ts_right"; then
                _ts_pass=1
            fi
        fi
    fi
    if (( _ts_pass )); then
        _ts_event pass
    else
        _ts_event fail
        printf 'Assertion failed at %s:%s (%s)\n' "${BASH_SOURCE[2]}" "${BASH_LINENO[1]}" "$_ts_mode" >&2
    fi
    # A false assertion records a failed test but must not interrupt set -e.
    return 0
}

tassert()   { _ts_assert assert "$@"; }
tasserteq() { _ts_assert eq "$@"; }
tassertgt() { _ts_assert gt "$@"; }
tassertlt() { _ts_assert lt "$@"; }
tassertge() { _ts_assert ge "$@"; }
ta()  { _ts_assert assert "$@"; }
tae() { _ts_assert eq "$@"; }
tag() { _ts_assert gt "$@"; }
tal() { _ts_assert lt "$@"; }
to()  { toutput "$@"; }
