# Tiresias AAR Benchmark

Research repository for evaluating head-orientation-driven reinforcement of
separated acoustic sources. The current JAES work focuses on two questions:

- how source geometry should determine the Gaussian attention width;
- how delay, leakage and errors from real source separators affect the complete
  auditory-augmentation output.

The completed SOBRAC implementation and reports are preserved on the
`legacy-sobrac` branch. Active JAES decisions and the minimum experimental scope
are maintained in [`docs/jaes/RESEARCH_PLAN.md`](docs/jaes/RESEARCH_PLAN.md).

The shared separator implementations and their upstream development history
are included as the Git submodule
[`external/jaes-special-issue-nov26`](external/jaes-special-issue-nov26). The
superproject records an exact upstream commit so that benchmark results remain
reproducible.

Firmware, IMU and BLE characterization are not part of the new primary
experiment. The corresponding modules remain temporarily available while the
JAES pipeline is separated from reusable SOBRAC code.

## Quick Start

```bash
git submodule update --init --recursive
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[ble,metrics]"
python -m unittest discover -s tests
```

For a new checkout, `git clone --recurse-submodules <repository-url>` performs
the first step automatically. Upstream separator changes are incorporated
deliberately: update the submodule, review the new commit and then commit the
changed submodule pointer in this repository. A normal `git pull` does not
silently replace the pinned separator revision.

BLE is optional. All experiment commands accept replay or offline data.

## Legacy CLI Examples

```bash
python -m tiresias_benchmark telemetry-record --output experiments/exp01_orientation_characterization/raw/session.csv
python -m tiresias_benchmark exp01-guided-acquire --config experiments/exp01_orientation_characterization/config.yaml --run all
python -m tiresias_benchmark telemetry-replay --input experiments/exp01_orientation_characterization/raw/session.csv --delay-ms 80
python -m tiresias_benchmark sweep-generate --config configs/acquisition.yaml --output experiments/exp02_brir_measurement/raw/sweep.wav
python -m tiresias_benchmark experiment-run --experiment 1 --config experiments/exp01_orientation_characterization/config.yaml
python -m tiresias_benchmark experiment-run --experiment 4 --config experiments/exp04_latency_sensitivity/config.yaml
```

## Repository Layout

```text
src/tiresias_benchmark/
  telemetry/     BLE packet decoding, logging and replay
  orientation/   Quaternion convention, yaw extraction and tare calibration
  attention/     Monophonic Gaussian attention and simple baselines
  acoustics/     Sweeps, deconvolution, BRIR loading and rendering
  separation/    Leakage and source-estimate delay emulation
  metrics/       Orientation, telemetry, audio and transition metrics
  experiments/   Reproducible experiment entry points
external/
  jaes-special-issue-nov26/  Shared separator implementations and evidence
```

Historical experiment documentation remains available on `legacy-sobrac`.
