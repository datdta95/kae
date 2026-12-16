#!/bin/bash
set -euo pipefail
samples=$(cd "$(dirname "$0")" && pwd)
name=${1:-parade}
for file in wave-actor rio pip; do
    kae library add character --json < "$samples/$file.json" >&2
done
for file in greet cheer; do
    kae library add action --json < "$samples/$file.json" >&2
done
kae library add expression --json < "$samples/surprise.json" >&2
created=$(kae project create "$name" --json)
id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])' <<< "$created")
revision=1
for actor in character_ada rio pip; do
    kae project use-character "$name" --asset "$actor" --id "$id" --revision "$revision" --json >&2
    ((revision+=1))
done
kae library add scene --json < "$samples/parade.json" >&2
kae project use-scene "$name" --asset parade --id "$id" --revision 4 --json >&2
kae project perform "$name" --id "$id" --revision 5 --json < "$samples/encore.json" >&2
kae project validate "$name" --json >&2
kae project movie "$name" --clip encore --json < "$samples/parade-movie.json"
