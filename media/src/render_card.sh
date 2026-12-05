#!/usr/bin/env bash
# Renders NAME.html to ../NAME.gif (1280x912, 20 fps, endless loop) and ../NAME.png (a
# still of the finished picture, 1600x1140): one headless Chromium screenshot per frame (?t=SECONDS), eight at a
# time, then ffmpeg with its own palette. The GIF starts on the finished picture (3 s into the page's loop), so a
# preview that shows only the first frame has its bars; they then run back to zero, grow again and hold.
# usage: render_card.sh [NAME]      NAME is qwen4-build (default; one
#        build's capabilities): it reads NAME.html and NAME-data.js and writes ../NAME.gif and ../NAME.png
set -euo pipefail
cd "$(dirname "$0")"
fps=20; offset=3; name=${1:-qwen4-build}
loop=$(grep -o 'loop: [0-9.]*' $name-data.js | cut -d' ' -f2)
frames=$(python3 -c "print(round($loop*$fps))")
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export tmp fps loop offset page="file://$PWD/$name.html"
# Now and then a headless Chromium hangs instead of exiting: give each frame 20 s and up to three tries.
shot() { f=$1; t=$(python3 -c "print(round(($f/$fps+$offset)%$loop,4))"); png="$tmp/$(printf 'f%05d.png' "$f")"
  for try in 1 2 3; do
    timeout -k 2 20 chromium --headless --disable-gpu --hide-scrollbars --force-device-scale-factor=0.8 --window-size=1600,1140 \
      --user-data-dir="$tmp/p$SLOT" --screenshot="$png" "$page?t=$t" >/dev/null 2>&1 || true
    [ -s "$png" ] && return 0
  done; return 0; }
export -f shot
seq 0 $((frames - 1)) | xargs -P 8 --process-slot-var=SLOT -I{} bash -c 'shot {}'
n=$(ls "$tmp"/f*.png | wc -l); [ "$n" = "$frames" ] || { echo "only $n of $frames frames rendered" >&2; exit 1; }
ffmpeg -y -loglevel error -framerate $fps -i "$tmp/f%05d.png" \
  -filter_complex "split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle" \
  -loop 0 ../$name.gif
timeout 30 chromium --headless --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --window-size=1600,1140 \
  --user-data-dir="$tmp/still" --screenshot="$PWD/../$name.png" "$page?t=$offset" >/dev/null 2>&1
echo "../$name.gif: $frames frames, $loop s loop, $(du -h ../$name.gif | cut -f1)"
