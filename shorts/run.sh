#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" = skills ]; then exec python3 freshstack.py; fi
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for tool in python3 g++ ffmpeg ffprobe; do command -v "$tool" >/dev/null || { echo "Missing $tool. See shorts/README.md"; exit 1; }; done
[ -f /usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf ] || { echo "Install fonts-dejavu-extra"; exit 1; }
if [ ! -f .venv/bin/python ]; then python3 -m venv .venv; fi
source .venv/bin/activate
if ! cmp -s requirements.txt .venv/installed; then
  python -m pip install -r requirements.txt
  cp requirements.txt .venv/installed
fi
case "${1:-demo}" in
  demo|make)
    src=example.json
    if [ "${1:-demo}" = make ]; then src=episode.json; fi
    mkdir -p out
    rm -f out/previous.mp4 out/comparison.jpg out/direction.json out/listen.wav
    if [ -f out/verified.json ] && [ -f out/episode.mp4 ]; then
      cp out/episode.mp4 out/previous.mp4
      cp out/timings.json out/previous.json
    fi
    rm -f out/verified.json out/review.json out/episode.mp4
    python prep.py "$src"
    if command -v blender >/dev/null && [ dial.py -nt .cache/dial.png ]; then
      blender -b -t 4 --python-exit-code 1 -P dial.py
    fi
    python looks.py
    python render.py --preview
    python render.py
    python inspect_video.py
    python compare.py
    ;;
  compare) python compare.py out/previous.mp4 ;;
  plan|publish|auth) python publisher.py "$@" ;;
  clips) shift; python clips.py "$@" ;;
  test) python -m unittest -v ;;
  *) echo "Use clips, skills, demo, make, compare, plan, publish, auth or test"; exit 1 ;;
esac
