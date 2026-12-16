#!/bin/bash
set -euo pipefail
name=${1:-show}
id=$(kae project create "$name" --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])')
rev=1
for actor in ada rio; do
    file=$actor
    if [[ $actor == ada ]]; then file=wave-actor; fi
    for kind in character scene animation; do
        case $kind in
            scene) file=park-$actor ;;
            animation) file=lift-$actor ;;
        esac
        kae project "add-$kind" "$name" --id "$id" --revision "$rev" --json < "examples/$file.json" >&2
        ((rev+=1))
    done
done
kae project validate "$name" --json >&2
kae episode add "$name" --json < "${2:-examples/duet.json}" >&2
kae queue add "${3:-duet}" --json
