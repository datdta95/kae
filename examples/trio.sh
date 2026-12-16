#!/bin/bash
set -euo pipefail
samples=$(cd "$(dirname "$0")" && pwd)
name=${1:-trio}
for file in wave-actor rio pip; do
    kae library add character --json < "$samples/$file.json" >&2
done
for file in greet cheer; do
    kae library add action --json < "$samples/$file.json" >&2
done
kae library add expression --json < "$samples/delight.json" >&2
created=$(kae project create "$name" --json)
id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])' <<< "$created")
revision=1
for actor in character_ada rio pip; do
    kae project use-character "$name" --asset "$actor" --id "$id" --revision "$revision" --json >&2
    ((revision+=1))
done
kae project add-scene "$name" --id "$id" --revision 4 --json < "$samples/trio.json" >&2
kae project perform "$name" --id "$id" --revision 5 --json < "$samples/greeting.json" >&2
kae project validate "$name" --json >&2
args=()
if [[ $# -gt 1 ]]; then args=(--frame "$2"); fi
kae project preview "$name" --clip hello "${args[@]}" --json < "$samples/trio-camera.json"
