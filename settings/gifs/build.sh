#!/bin/sh
# Builds the stale GIFs: each shot in shots/ whose stamp (a hash of the shot
# plus model.py, timeline.py and render.py) differs, or whose GIF is missing.
#
#   settings/gifs/build.sh                  # rebuild the stale GIFs
#   settings/gifs/build.sh --model-checked  # also re-stamp the model: model.py
#                                           # was checked against src/core and
#                                           # tests/core after they changed
#   settings/gifs/build.sh NAME...          # rebuild these shots anyway
#
# Needs Python 3 with Pillow and NumPy, the JetBrains Mono Nerd and Noto Sans
# fonts, and ffmpeg. An app GIF over 705 KB fails the build and stays unstamped.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
cd "$here/../.."
stamps="python3 -B settings/gifs/stamps.py"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

python3 -B settings/gifs/test_model.py > /dev/null
if [ "${1-}" = --model-checked ]; then
    shift
    $stamps model-checked
fi
if [ $# -gt 0 ]; then
    for name in "$@"; do $stamps target "$name"; done
else
    $stamps stale
fi > "$work/todo"

while read -r name width out; do
    (cd "$here" && PYTHONPATH=. python3 -B "shots/$name.py" "$width" "$work/$name.pkl")
    (cd "$here" && python3 -B render.py "$work/$name.pkl" "$work/$name")
    ffmpeg -nostdin -loglevel error -y -framerate 25 -i "$work/$name/%05d.png" -vf palettegen=stats_mode=diff "$work/$name-pal.png"
    ffmpeg -nostdin -loglevel error -y -framerate 25 -i "$work/$name/%05d.png" -i "$work/$name-pal.png" \
        -lavfi "paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle" -loop 0 "$out"
    ls -l "$out"
    $stamps stamp "$name"
done < "$work/todo"
[ -s "$work/todo" ] || echo "build.sh: every GIF is up to date"
