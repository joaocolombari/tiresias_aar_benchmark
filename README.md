# Tiresias AAR Benchmark

Head-orientation driven source reinforcement for augmented auditory reality
(JAES special issue on audio for extended reality). A Gaussian attention law
turns the listener's head orientation into one gain per separated source; this
repository measures, with MBSTOI and HASPI, how the attention width, the
source-estimate delay, separation leakage, the gain ceiling, the head-tracking
delay and real causal separators change predicted intelligibility.

Scientific scope and open questions: [`docs/jaes/RESEARCH_PLAN.md`](docs/jaes/RESEARCH_PLAN.md).
Literature review: [`docs/jaes/review/`](docs/jaes/review/).

## Install

```bash
git clone --recurse-submodules <this repository>
bash scripts/setup.sh --data
```

`setup.sh` pins the model submodule `external/jaes-special-issue-nov26`
(Brian Lahr's separator repository, which carries the trained weights), creates
`.venv` with the `intelligibility` (pyclarity, numba) and `networks` (PyTorch,
ONNX, ONNX Runtime) extras, downloads the EARS speakers p090–p101 and the
MMHR-HRIR `KEMAR_s.sofa` when they are missing (`--data`), and runs
`aar-benchmark doctor`, which checks the speech manifest checksums, the SOFA and
the SHA-256 of the six network checkpoints.

## Run

One configuration produces every result of the manuscript into one directory:

```bash
.venv/bin/aar-benchmark plan    --config configs/jaes.yaml          # stages and metric-call counts
.venv/bin/aar-benchmark run-all --config configs/jaes.yaml --run-dir outputs/<id>
```

`run-all` is resumable: every stage writes content-addressed checkpoints, so the
same command continues after an interruption and recomputes only what is
missing. A run directory is bound to its configuration (SHA-256); a different
configuration needs a new run directory. `--only <stage ...>` runs a subset of
stages in the same directory; `--workers N` sets the worker processes.

| Stage | Output | Figures/tables |
|---|---|---|
| `envelope` | `metrics/sigma_physical_envelope.csv` | Fig. 1 (analytical ΔTIR, no audio) |
| `sigma_grid` | `metrics/sigma_robustness_*` | Fig. 2, supplementary leave-one-dyad-out check |
| `surface` | `impairment_surface/` | Figs. 3–5 (τ × leakage at the analytical σ) |
| `gain_sweep` | `gain_sweep/` | Fig. 7 (gain ceiling G) |
| `haspi_separator` | `metrics/haspi_separator_*` | Fig. 6 (HASPI, NH/N3/S2, raw and B) |
| `control_path` | `metrics/control_path_*`, `metrics/haspi_control_*` | supplementary head-tracking delay |
| `networks` | `networks/` | Fig. 8, `networks/tables/*.{csv,tex}` |
| `figures` | `paper_figures/` | every figure, from this run only |

Rebuild figures or tables of a finished run without recomputing:
`aar-benchmark paper-figures --run-dir outputs/<id> --config configs/jaes.yaml`,
`aar-benchmark network-tables --run-dir outputs/<id>`.

## Protocol

- **Speech:** six speaker-disjoint EARS dyads (p090–p101, regular style, 4 s of
  Brian's 6 s scene excerpts), frozen in
  `configs/manifests/jaes_kemar_g20_brian_val6_speech.json` with file checksums.
  These are all the validation speakers; every stage evaluates the same six
  dyads and every interval is across dyads (±1 SEM in the figures).
- **Spatial rendering:** KEMAR (MMHR-HRIR, `KEMAR_s.sofa`), target and
  interferer at equal level, 44.1 kHz.
- **Attention law:** g = 10^(G a / 20), a = exp(−Δθ² / 2σ²), G = 20 dB,
  analytical width σ = 0.4 Δ (circular correction above 120°). Remix
  y = x + (g_T − 1) ŝ_T + (g_I − 1) ŝ_I.
- **Notation:** ΔMBSTOI and ΔHASPI are differences against UNPROC (y = x),
  ORACLE0 (ideal estimates, τ = 0) or, for HASPI B, the unprocessed scene
  amplified to the output level.
- **Real separators:** the six diagnostic-013 causal MIMO TasNets (best
  checkpoint within 60 epochs) are exported to ONNX (fp32, fp16, dynamic int8),
  timed on one CPU thread and evaluated in the attention law with ŝ_I = D(x) − ŝ_T.
  Their equivalent leakage places them on the leakage axis of the oracle figures.

## Layout

```
configs/jaes.yaml                 the study (single source of truth)
configs/manifests/                frozen speech manifest
src/aar_benchmark/                stages (runner.py orchestrates them)
external/jaes-special-issue-nov26 model code and weights (submodule, pinned)
external/jaes-paper               manuscript (submodule)
scripts/setup.sh                  installation
scripts/build_brian_scene_manifest.py  rebuilds the speech manifest from Brian's scenes
tests/                            pytest (fast; synthetic signals)
```
