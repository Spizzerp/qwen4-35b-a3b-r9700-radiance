#!/usr/bin/env bash
# Builds the radiance image this repository measures: radiance 2.5.0 (codeberg.org/StillDeadcode/radiance, tag
# v2.5.0) with the six patches in patches/ applied, compiled for gfx1201 by the project's own docker/build.sh.
# usage: ./build.sh            needs git, Docker with buildx, about 25 GB of disk and (first time) about an hour
# Settings (environment):
#   IMAGE    tag for the result (default radiance-qwen4-r9700:0.1.0)
#   TARGETS  GPU architectures to compile for (default gfx1201)
#   BUDGET   multiplies the CPU-time budget of radiance's tests in the build's test stage (default 3; the budgets
#            were set on a faster host than a desktop CPU)
#   SRC      where the radiance source is cloned (default ./src)
# The build runs radiance's test suite (244 tests on this version); a failing test fails the build.
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
src="${SRC:-$here/src}"; image="${IMAGE:-radiance-qwen4-r9700:0.1.0}"
base=e96d7d3f0f510e583c915d0cf1e2752199064b24          # tag v2.5.0
tree=93a6857f2075b17b4bcb940f57b7b6681c920650          # the source tree the published numbers were measured on
if [[ ! -d "$src/.git" ]]; then
  git clone --branch v2.5.0 --depth 1 https://codeberg.org/StillDeadcode/radiance "$src"
fi
cd "$src"
[[ "$(git rev-parse HEAD^{tree})" == "$tree" ]] || {
  [[ "$(git rev-parse HEAD)" == "$base" ]] || { echo "build.sh: $src is not at radiance v2.5.0 ($base) or already-patched; remove it and run again" >&2; exit 1; }
  git -c user.name=build -c user.email=build@localhost am "$here"/patches/*.patch
}
[[ "$(git rev-parse HEAD^{tree})" == "$tree" ]] || { echo "build.sh: the patched source tree is not the tested one" >&2; exit 1; }
docker/build.sh -t "${TARGETS:-gfx1201}" -B "${BUDGET:-3}"
docker tag "radiance:$(git rev-parse --short=12 HEAD)" "$image"
cp deploy/compose/seccomp-radiance.json "$here/seccomp-radiance.json"      # radiance's own seccomp profile, for run.sh
echo "built $image"
