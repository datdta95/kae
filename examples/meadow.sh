#!/bin/bash
# Run from the workspace containing examples/.
set -euo pipefail
name=${1:-meadow}
for item in cow mage pine; do
    kae library import model --json < "examples/$item.json" >&2
done
kae schema validate scene --json < examples/meadow.json >&2
id=$(kae project create "$name" --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])')
kae project add-scene "$name" --id "$id" --revision 1 --json < examples/meadow.json >&2
kae project add-animation "$name" --id "$id" --revision 2 --json < examples/turn.json >&2
kae project validate "$name" --json >&2
kae project movie "$name" --clip turn --json < examples/meadow-movie.json
