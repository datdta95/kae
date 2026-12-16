#!/bin/bash
# Run from a workspace with an activated KAE venv. Use a fresh demo name.
set -euo pipefail
samples=$(cd "$(dirname "$0")" && pwd)
name=${1:-ada_demo}
created=$(kae project create "$name" --json)
id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])' <<< "$created")
kae project add-character "$name" --id "$id" --revision 1 --json < "$samples/character.json" >&2
kae project add-scene "$name" --id "$id" --revision 2 --json < "$samples/hosted.json" >&2
kae project validate "$name" --json >&2
kae project mesh "$name" --scene hosted --json
