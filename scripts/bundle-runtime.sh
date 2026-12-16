#!/bin/bash
# Build a local runtime bundle from an existing wheel directory on Debian 13.
set -euo pipefail
wheelhouse=$(realpath -e "${1:?Pass the wheel directory as the first argument}")
cd "$(dirname "$0")/.."
python3 -c 'import platform,sys; sys.exit(0 if (sys.version_info[:2] == (3,13) and platform.machine()=="x86_64" and sys.implementation.name=="cpython") else "Requires CPython 3.13 x86_64")'
version=$(python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml","rb"))["project"]["version"])')
name=kae-$version-debian13-cp313-x86_64
mkdir -p dist
stage=$(mktemp -d dist/.bundle-XXXXXXXX)
trap 'rm -rf -- "$stage"' EXIT
bundle="$stage/$name"
mkdir -p "$bundle/wheels"
# Copy only package sources so stale build outputs never enter the wheel.
mkdir "$stage/src"
cp -R pyproject.toml kae "$stage/src/"
python3 -m pip wheel --no-cache-dir --no-index --find-links="$wheelhouse" \
    --only-binary=:all: --wheel-dir="$bundle/wheels" "$stage/src"
python3 - "$bundle" <<'PYTHON'
from pathlib import Path
import sys
from kae.core.workspace import initialize_workspace
initialize_workspace(Path(sys.argv[1]))
PYTHON
mkdir "$bundle/examples"
cp examples/{character,scene,hosted,performer,stage,motion,preview,wave-actor,wave-stage,wave-camera,wave,portrait}.json examples/{demo,preview,wave,trio}.sh examples/{rio,pip,greet,cheer,delight,greeting,trio,trio-camera,trio-movie}.json "$bundle/examples/"
cp examples/{mage.glb,cow.glb,pine.fbx,mage.json,cow.json,pine.json,turn.json,meadow.json,meadow-movie.json,meadow.sh,ASSETS.md} "$bundle/examples/"
cp examples/{rogue.glb,rogue.json,festival.json,festival-motion.json,festival.sh} "$bundle/examples/"
cp examples/{meet.json,glade.json,glade-motion.json,glade-movie.json,glade.sh} "$bundle/examples/"
cp examples/{parade.json,parade-movie.json,parade.sh,encore.json,surprise.json,relay.json,relay.sh,salute.json} "$bundle/examples/"
cp examples/{ball.sh,ball-film.json,ball-vi.wav,ball-en.wav,bells.wav,ding.wav,lift-ada.json,lift-rio.json,park-ada.json,park-rio.json,speech.py} "$bundle/examples/"
cp examples/{steps.json,follow-ball.json,bounce.json,bounce.sh} "$bundle/examples/"
cp examples/{duet.json,duet.sh,film.json} "$bundle/examples/"
cp examples/{turn-vi.wav,ada-line.json,rio-line.json,profiles.json,voices.py} "$bundle/examples/"
cp examples/showcase.py "$bundle/examples/"
cp examples/{parcel.py,parcel.json,moon_birds.py} "$bundle/examples/"
sed "s|../../examples/|./|g" docs/engine/direction-json.md > "$bundle/examples/direction-json.md"
cp scripts/checks/{film_acceptance,cycles_benchmark}.py examples/cycles_bunny.py "$bundle/examples/"
cp examples/kinetic.json docs/engine/story.md "$bundle/examples/"
cp docs/engine/cycles.md "$bundle/examples/"
cp docs/engine/offline.md "$bundle/INSTALL.md"
(
    cd "$bundle"
    sha256sum wheels/*.whl config/*.json examples/* INSTALL.md > SHA256SUMS
)
tar -czf "$stage/$name.tar.gz" -C "$stage" "$name"
mv "$stage/$name.tar.gz" "dist/$name.tar.gz"
echo "dist/$name.tar.gz"
