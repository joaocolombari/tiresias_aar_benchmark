# Run jaes-2026-12-10

`aar-benchmark run-all --config configs/jaes.yaml` at commit 383ae15 (clean tree),
model submodule `external/jaes-special-issue-nov26` at 8a3dfd5, config SHA-256
4884f9ea…e537 (see `provenance.json`). Run on the two lab RTX machines (Windows 10,
Python 3.11, 32 logical cores, CPU only), through the GpuQueue, with `--workers 28`.

Only text results, tables and figures are here. Checkpoints (content-addressed
cells), ONNX graphs and audio stay on RTX-A in
`D:\brian\Python\jaes\tiresias-run\outputs\jaes-2026-12-10`.

| Stage | Machine | Job | Time |
|---|---|---|---|
| envelope | RTX-B | #3 | < 0.1 min |
| sigma_grid | RTX-B | #3 | 33.7 min |
| surface | RTX-B | #3 | 2.9 min |
| gain_sweep | RTX-B | #3 | 6.8 min |
| haspi_separator | RTX-A | #227 | 32.0 min |
| control_path | RTX-A | #227 | 41.4 min |
| networks | RTX-A | #230 | ~46 min (failed in the table step, see below) |
| figures | RTX-A | #231 | 0.2 min |

RTX-B's run directory (same config) was copied into RTX-A's before `figures`.

## Deviations from `scripts/setup.sh` (environment only; no code was changed)

- `external/jaes-paper` was not cloned (private, not used by the pipeline).
- The model submodule needs `core.longpaths=true` on Windows, otherwise its checkout
  fails silently; the six checkpoint SHA-256 were verified by `doctor`.
- `pyflac` (a pyclarity dependency) needs a C++ compiler on Windows; pyclarity 0.9.0
  was installed with `--no-deps` plus its other dependencies (pyflac is unused).
- Data through a `datasets` junction, so `configs/jaes.yaml` is unchanged.

## Pipeline errors found (João's code, not fixed here)

1. `src/aar_benchmark/networks.py:254` uses `os.uname()`, which does not exist on
   Windows (`AttributeError`, job #227). Worked around without touching the repo by
   the launcher `run_tiresias.py`, which gives that one module an `os.uname()` built
   from `platform.uname()` (so `machine` in `network_timing.csv` reads "AMD64 Windows").
   Suggested fix: `platform.machine()` / `platform.system()`.
2. `src/aar_benchmark/network_tables.py:114` reads
   `ideal_haspi_gain_over_unprocessed_mean`, which `network_haspi.csv` does not have
   (it has `ideal_haspi_mean` and `unprocessed_haspi_mean`; job #230, `KeyError`).
   The network evaluation itself finished (`networks/network_scores.csv`,
   `network_haspi.csv`, `network_timing.csv`, `network_models.csv`), but
   `networks/tables/` was not written. After the fix,
   `aar-benchmark network-tables --run-dir <run>` rebuilds it without recomputing.
