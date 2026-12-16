#!/usr/bin/env bash
# MLC resolves local and Hugging Face files before starting this process.
set -eu
source "$(dirname "$0")/launch.sh"
mode=$1
model=$2
port=$3
shift 3
launch_backend "$mode" llama-server --model "$model" --host 127.0.0.1 --port "$port" "$@"
