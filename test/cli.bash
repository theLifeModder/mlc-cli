set -eu
export MLC_DATA_DIR
MLC_DATA_DIR=$(mktemp -d "$PWD/cli.XXXXXX")
export MLC_SCHEMA="$TS_PROJECT_DIR/data/API/schema.json"
export PATH="$TS_PROJECT_DIR/bin:$PATH"
export MLC_METADATA_OFFLINE=1
