#!/bin/bash
# Use a fresh project name in the workspace containing examples/.
set -euo pipefail
name=${1:-festival}
for item in cow mage rogue pine; do
    kae library import model --json < "examples/$item.json" >&2
done
kae schema validate motion --json < examples/festival-motion.json >&2
id=$(kae project create "$name" --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])')
kae project add-scene "$name" --id "$id" --revision 1 --json < examples/festival.json >&2
kae project animate "$name" --id "$id" --revision 2 --json < examples/festival-motion.json >&2
kae project validate "$name" --json >&2
kae project movie "$name" --clip chorus --json < examples/meadow-movie.json
