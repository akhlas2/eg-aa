#!/usr/bin/env bash
# Renders the C4 diagrams in docs/diagrams/c4 to SVG and PNG (folder c4/out) with PlantUML in
# Docker. Usage: bash docs/diagrams/render.sh
#
# The image is pinned by digest and runs without network access: C4-PlantUML comes from
# PlantUML's built-in standard library, so nothing is fetched while rendering.
set -euo pipefail

IMAGE="plantuml/plantuml:1.2026@sha256:2cf2f097652701319e29b9e6a809e68d4ddb06fbeeb696705c097da8fa6d0507"
DIR="$(cd "$(dirname "$0")/c4" && pwd)"

# Git Bash on Windows: leave container paths alone and pass the host folder in Windows form.
export MSYS_NO_PATHCONV=1
HOST_DIR="$DIR"
if command -v cygpath > /dev/null; then HOST_DIR="$(cygpath -w "$DIR")"; fi

# PLANTUML_LIMIT_SIZE: PlantUML cuts PNGs above 4096 pixels by default.
render() {
  docker run --rm --network none -e PLANTUML_LIMIT_SIZE=8192 -v "$HOST_DIR:/data" -w /data \
    "$IMAGE" "$@" -o out '*.puml'
}

render -tsvg
render -tpng -Sdpi=150

echo "written: $(cd "$DIR/out" && ls | tr '\n' ' ')"
