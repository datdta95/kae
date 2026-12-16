#!/bin/bash
set -euo pipefail
name=${1:-relay}
for item in mage rogue pine; do
    kae library import model --json < "examples/$item.json" >&2
done
kae library add scene --json < examples/glade.json >&2
kae library add sequence --json < examples/salute.json >&2
id=$(kae project create "$name" --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])')
kae project use-scene "$name" --asset glade --id "$id" --revision 1 --json >&2
kae project animate "$name" --id "$id" --revision 2 --json < examples/relay.json >&2
kae project validate "$name" --json >&2
kae project sample "$name" --clip relay --frame 13 --json
