# Tiresias AAR Benchmark

Research repository for evaluating head-orientation-driven reinforcement of
separated acoustic sources. The current JAES work focuses on two questions:

- how source geometry should determine the Gaussian attention width;
- how delay, leakage and errors from real source separators affect the complete
  auditory-augmentation output.

The completed SOBRAC implementation and reports are preserved on the
`legacy-sobrac` branch. Active JAES decisions and the minimum experimental scope
are maintained in [`docs/jaes/RESEARCH_PLAN.md`](docs/jaes/RESEARCH_PLAN.md).

Firmware, IMU and BLE characterization are not part of the new primary
experiment. The corresponding modules remain temporarily available while the
JAES pipeline is separated from reusable SOBRAC code.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[ble,metrics]"
python -m unittest discover -s tests
```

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
```

Historical experiment documentation remains available on `legacy-sobrac`.
