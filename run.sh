#!/usr/bin/env bash
# Starts Qwen4-35B-A3B on one Radeon AI PRO R9700 with the image ./build.sh makes. OpenAI-compatible server on
# http://127.0.0.1:18999, model name `qwen4`. Ready when GET /health answers 200 (about 9 s).
# Stop it with: docker stop -t 60 $NAME
# Settings (environment):
#   MODEL_DIR  directory with the .rad file (default ~/models/radiance)
#   FILE       the container (default qwen4-35b-a3b-iq4r-v4-df2.rad, davetha's four-bit file with the DFlash2 drafter)
#   DRAFTER    dflash2 (default): the file's drafter at its trained 8-row block under a 16-row verify window,
#              prompt lookup taking the wide rows where the drafter's first token agrees with the copy, and the
#              drafter's window kept in the prompt checkpoints. Needs this repository's image (patches 4 to 6).
#              dflash2-plain: the drafter with the adaptive window only, 7 tokens a step. Works on stock radiance
#              2.5.0 as well (IMAGE=stilldeadcode/radiance:2.5.0), which is how the stock figures were measured.
#              mtp: for a file with the MTP head instead (e.g. zihaomu's qwen4-35b-a3b-iqr-v4.rad): 2 tokens ahead
#              plus suffix decoding, the fastest setting measured for that head
#              none: no drafting lines; put your own in EXTRA
#   REASONING  default reasoning effort for requests that name none: unset = the model's own (thinking on, `high`);
#              none turns thinking off; low, high, xhigh are the template's levels
#   CTX, SEQS  context per conversation (default 200000) and conversations at once (default 4)
#   EXTRA      extra YAML lines for the model entry, indented 4 spaces
#   PORT (18999), NAME (radiance-qwen4), IMAGE (radiance-qwen4-r9700:0.1.0), HEADROOM (768, MiB of VRAM left free)
#   DOCKER_ARGS  extra `docker run` options, e.g. "--group-add video --group-add render" where the GPU devices need it
# The card should not drive a display: the server takes about 29.5 of 32 GB. The host needs about 23 GiB of free
# RAM that can be pinned (the model's 19 GiB n-gram table, the token embedding and the prompt checkpoints).
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
name="${NAME:-radiance-qwen4}"; port="${PORT:-18999}"; dir="${MODEL_DIR:-$HOME/models/radiance}"
file="${FILE:-qwen4-35b-a3b-iq4r-v4-df2.rad}"
[[ -f "$dir/$file" ]] || { echo "run.sh: no such model file: $dir/$file" >&2; exit 1; }
case "${DRAFTER:-dflash2}" in
  dflash2) draft=$'    num-speculative-tokens: 15\n    draft-window: adaptive\n    draft-short-from: 1\n    draft-hybrid: on\n    draft-hybrid-agree: 1\n    checkpoint-draft-window: true' ;;
  dflash2-plain) draft="    draft-window: adaptive" ;;
  mtp)     draft=$'    num-speculative-tokens: 2\n    draft-suffix: on' ;;
  none)    draft="" ;;
  *) echo "run.sh: DRAFTER is dflash2, dflash2-plain, mtp or none" >&2; exit 1 ;;
esac
reasoning=""; [[ -n "${REASONING:-}" ]] && reasoning="    reasoning-effort: $REASONING"
cfg="$here/$name.generated.yaml"
cat >"$cfg" <<YAML
server:
  host: 127.0.0.1
  port: $port
memory:
  gpu-headroom-mib: ${HEADROOM:-768}
models:
  qwen4:
    aliases: [qwen4-35b-a3b]
    model: /models/$file
    tp: 1
    max-num-seqs: ${SEQS:-4}
    max-model-len: ${CTX:-200000}
    kv-cache-dtype: i8
$draft
$reasoning
${EXTRA:-}
YAML
# Checkpoints are left to the engine (automatic). The `checkpoint-slots: 0` of some published configs turns
# prompt caching off: every turn then re-reads the whole conversation.
sec=(--security-opt seccomp=unconfined)
if [[ -f "$here/seccomp-radiance.json" ]]; then sec=(--security-opt "seccomp=$here/seccomp-radiance.json")
else echo "run.sh: no seccomp-radiance.json here (build.sh copies it); running with seccomp unconfined" >&2; fi
# Pinned memory should be locked against swap; rootless Docker cannot raise the limit, and the server then
# warns once and runs.
lock=(--ulimit memlock=-1:-1)
if docker info --format '{{.SecurityOptions}}' 2>/dev/null | grep -q rootless; then lock=(); fi
docker rm -f "$name" >/dev/null 2>&1 || true
# The name is free only once the old container is gone, which can lag the command by a moment.
for _ in $(seq 1 100); do docker container inspect "$name" >/dev/null 2>&1 || break; sleep 0.2; done
# -v /sys: rootless Docker gives containers an empty /sys and ROCm then finds no GPU (harmless otherwise).
exec docker run -d --name "$name" --network host --init \
  -v /sys:/sys:ro --device /dev/kfd --device /dev/dri "${sec[@]}" "${lock[@]}" \
  -v "$dir:/models:ro" -v "$cfg:/etc/radiance/radiance.yaml:ro" ${DOCKER_ARGS:-} \
  "${IMAGE:-radiance-qwen4-r9700:0.1.0}" --config /etc/radiance/radiance.yaml
