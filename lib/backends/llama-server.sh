#!/usr/bin/env bash
# MLC resolves local and Hugging Face files before starting this process.
set -eu
model=$1
port=$2
shift 2
exec llama-server --model "$model" --host 127.0.0.1 --port "$port" "$@"
