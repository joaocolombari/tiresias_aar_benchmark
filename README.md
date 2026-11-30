# Tiresias AAR Benchmark

Integration repository for the JAES study of source separation inside a
head-orientation-driven Augmented Auditory Reality system.

The active study focuses on two contributions:

1. spatial characterization of the attention width across source geometries
   and measured HATS responses;
2. end-to-end evaluation of real source separators and controlled oracle
   impairments inside the source-reinforcement pipeline.

The complete scientific scope, conditions and open decisions are maintained in
[`docs/jaes/RESEARCH_PLAN.md`](docs/jaes/RESEARCH_PLAN.md). Methodological notes
should be consolidated there until the manuscript is created.

## Repository State

The completed SOBRAC implementation, measurements and reports are preserved on
the `legacy-sobrac` branch. They are deliberately absent from the active JAES
branch, including the former IMU/BLE experiments, measured room-response
campaign, LibriSpeech subset, scripts, Python package and tests.

The JAES integration pipeline has not yet been implemented in this repository.
Its planned stages are:

```text
EARS speech manifest
  -> MMHR-HRIR scene synthesis
  -> common separator input
  -> oracle or real separator output
  -> monophonic AAR gain per source
  -> direct-scene-plus-reinforcement output
  -> common metrics and statistical analysis
```

## Separator Repository

Separator implementations and their upstream development history are included
as a Git submodule at
[`external/jaes-special-issue-nov26`](external/jaes-special-issue-nov26).
The superproject records an exact upstream commit so every benchmark run can be
associated with a fixed separator revision.

Clone both repositories with:

```bash
git clone --recurse-submodules <repository-url>
```

For an existing checkout:

```bash
git submodule update --init --recursive
```

Upstream separator changes must be reviewed before updating and committing the
submodule pointer. A normal pull of this repository does not silently select a
new separator revision.

## Branches

- `legacy-sobrac`: immutable snapshot of the completed SOBRAC benchmark;
- `main`: stable shared integration branch;
- `codex/jaes-work`: active JAES restructuring and implementation branch.

Generated datasets, audio, model weights and full experimental outputs remain
outside version control. Small manifests, configurations, tests and aggregate
results may be committed when the new pipeline is implemented.
