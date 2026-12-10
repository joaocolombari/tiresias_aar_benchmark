#!/usr/bin/env bash
# Set up a fresh clone: model submodule at the pinned commit (with the network
# weights), Python environment and, with --data, the EARS speakers and KEMAR SOFA.
#
#   bash scripts/setup.sh            # submodule + venv + checks
#   bash scripts/setup.sh --data     # also download the datasets that are missing
#
# Then:  .venv/bin/aar-benchmark run-all --config configs/jaes.yaml --run-dir outputs/<id>
set -euo pipefail
cd "$(dirname "$0")/.."

PY=${PY:-python3}
DATA=0
[ "${1:-}" = "--data" ] && DATA=1

echo "== model submodule (pinned commit, includes the diagnostic-013 best.pt weights)"
git submodule sync -- external/jaes-special-issue-nov26
git submodule update --init -- external/jaes-special-issue-nov26
echo "   at $(git -C external/jaes-special-issue-nov26 rev-parse --short HEAD)"

echo "== Python environment (.venv)"
if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements-dev.txt

if [ "$DATA" = "1" ]; then
  echo "== datasets"
  EARS=datasets/EARS
  mkdir -p "$EARS/.downloads" datasets/MMHR-HRIR
  for speaker in p090 p091 p092 p093 p094 p095 p096 p097 p098 p099 p100 p101; do
    if [ ! -d "$EARS/$speaker" ]; then
      echo "   EARS $speaker"
      curl -fL --retry 3 -o "$EARS/.downloads/$speaker.zip" \
        "https://github.com/facebookresearch/ears_dataset/releases/download/dataset/$speaker.zip"
      unzip -q "$EARS/.downloads/$speaker.zip" -d "$EARS"
      rm "$EARS/.downloads/$speaker.zip"
    fi
  done
  if [ ! -f datasets/MMHR-HRIR/KEMAR_s.sofa ]; then
    echo "   MMHR-HRIR KEMAR_s.sofa"
    curl -fL --retry 3 -o datasets/MMHR-HRIR/KEMAR_s.sofa \
      "https://zenodo.org/records/3767044/files/KEMAR_s.sofa"
  fi
fi

echo "== checks (configuration, speech manifest checksums, SOFA, network weights)"
.venv/bin/aar-benchmark doctor --config configs/jaes.yaml > /dev/null
echo "setup complete"
