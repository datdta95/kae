#!/bin/bash
# Prepare one new project. A second argument selects a still frame.
set -euo pipefail
samples=$(cd "$(dirname "$0")" && pwd)
name=${1:-ada_wave}
created=$(kae project create "$name" --json)
id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])' <<< "$created")
kae project add-character "$name" --id "$id" --revision 1 --json < "$samples/wave-actor.json" >&2
kae project add-scene "$name" --id "$id" --revision 2 --json < "$samples/wave-stage.json" >&2
kae project add-animation "$name" --id "$id" --revision 3 --json < "$samples/wave.json" >&2
kae project validate "$name" --json >&2
args=()
if [[ $# -gt 1 ]]; then args=(--frame "$2"); fi
kae project preview "$name" --clip wave "${args[@]}" --json < "$samples/wave-camera.json"
