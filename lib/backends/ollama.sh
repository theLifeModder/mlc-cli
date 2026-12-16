#!/usr/bin/env bash
# Keep the daemon and its short-lived preload client independently supervised.
set -eu
action=$1
shift
case "$action" in
    cache) exec ollama pull "$1" ;;
    serve)
        export OLLAMA_HOST="127.0.0.1:$1"
        exec ollama serve
        ;;
    load)
        export OLLAMA_HOST="127.0.0.1:$1"
        model=$2
        shift 2
        exec ollama run "$model" --keepalive=-1s "$@" </dev/null
        ;;
    *) printf 'Unknown Ollama action %s\n' "$action" >&2; exit 2 ;;
esac
