#!/bin/bash
# Run from an initialized workspace containing examples/.
set -euo pipefail
name=${1:-glade}
for item in mage rogue pine; do
    kae library import model --json < "examples/$item.json" >&2
done
kae library add sequence --json < examples/meet.json >&2
kae schema validate motion --json < examples/glade-motion.json >&2
id=$(kae project create "$name" --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])')
kae project add-scene "$name" --id "$id" --revision 1 --json < examples/glade.json >&2
kae project animate "$name" --id "$id" --revision 2 --json < examples/glade-motion.json >&2
kae project validate "$name" --json >&2
kae project movie "$name" --clip arrival --json < examples/glade-movie.json
