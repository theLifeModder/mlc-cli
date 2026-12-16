#!/usr/bin/env bash
# Keep the daemon and its short-lived preload client independently supervised.
set -eu
source "$(dirname "$0")/launch.sh"
mode=$1
action=$2
export OLLAMA_HOST="127.0.0.1:$3"
shift 3
case "$action" in
    serve) launch_backend "$mode" ollama serve ;;
    load)
        model=$1
        shift
        launch_backend "$mode" ollama run "$model" --keepalive=-1s "$@" </dev/null
        ;;
    *) printf 'Unknown Ollama action %s\n' "$action" >&2; exit 2 ;;
esac
