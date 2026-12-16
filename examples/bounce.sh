#!/bin/bash
# Run once in a fresh workspace, then use queue run to continue.
set -euo pipefail
name=${1:-bounce}
id=$(kae project create "$name" --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])')
kae project add-character "$name" --id "$id" --revision 1 --json < examples/wave-actor.json >&2
kae project add-scene "$name" --id "$id" --revision 2 --json < examples/steps.json >&2
kae project add-animation "$name" --id "$id" --revision 3 --json < examples/follow-ball.json >&2
kae episode add "$name" --json < examples/bounce.json >&2
kae queue add bounce-01 --json
