# Handoff: Separator Integration Contract

## What changed

The parent `tiresias_aar_benchmark` repository now owns the common experimental
pipeline. It creates EARS/MMHR-HRIR scenes, controlled oracle conditions, the
attention gains, final AAR outputs and cross-separator metrics. The separator
submodule continues to own model training, inference and model-specific
diagnostics.

The parent phase now has two explicit parts: a factorial spatial envelope over
source center, separation, sigma, HATS and microphone configuration, and a
dense controlled delay-by-leakage surface. A fixed 10 dB leakage example is no
longer an adequate representation of the experiment.

`factorial_scene_manifest.csv` is the authoritative **target-centred** factorial
scene list for the separator comparison. `spatial_scene_manifest.csv` belongs
to the older head-forward diagnostic and must not be substituted for it.
The parent now exposes `factorial-manifest`, `materialize-batch`, `run-adapter`
and `collect-batches`; see the README for executable commands. Each materialized
batch is accepted by `run-separator` as its `--run-dir`. Full collection rejects
missing and overlapping scenes. The small initial `scenes/` directory remains
an adaptor smoke test.

All evaluations use the **analytical circular sigma optimum**. The empirical
MBSTOI winner only validates the simplification; do not implement a competing
per-condition sigma lookup.

The shared definitive partition is produced by `freeze-manifests` and selected
with `speech.frozen_manifest`. Consume its training speaker list, exclude every
validation/test speaker, and record the manifest digest with weights. Pilot
results using reused validation speakers must not be reported as held-out tests.

CEC2 is intentionally ignored in the current parent pipeline. It appeared in
the submodule without an agreed role and should not be reintroduced here until
its use is discussed and committed again with the intended provenance and
split.

## Corrections required in the separator repository

1. The AAR output is not `direct_scene + gain * estimate`. The common signal
   model is:

   ```text
   output = direct_scene
          + (gain_A - 1) * estimate_A
          + (gain_B - 1) * estimate_B
   ```

   With gain equal to one, the output must remain the unprocessed direct scene.
   The previous expression duplicated a source at unity gain.

2. SI-SDR, SIR and STOI computed directly on separator estimates are useful
   separator diagnostics, but they do not answer the system question. Each
   real separator must also be passed through the common attention and
   reinforcement pipeline and its final output compared with `ORACLE0`.

3. The separator must return two independent binaural source estimates.
   Constructing source B as `mixture - estimate_A` is not accepted because it
   imposes complementary residual structure and hides independent target
   suppression, leakage and distortion.

4. Declared fixed delay is removed only for source-estimate diagnostics. It is
   preserved in the end-to-end output comparison because latency is part of
   the experimental question.

## Required output per scene

```text
<estimates-root>/<scene-id>/
  estimate_A.wav
  estimate_B.wav
  result.json
```

The WAV files are stereo, have the same sample rate as the prepared scene and
retain the separator's native delay. `result.json` must contain:

```json
{
  "sample_rate_hz": 44100,
  "delay_samples": 0,
  "model_revision": "commit-or-model-id",
  "output_kind": "independent_binaural_source_estimates"
}
```

Source ordering must follow the A/B identities in each scene manifest. Any
permutation strategy belongs to the separator implementation and must be
reported.

For factorial estimates, record the input `mixture_sha256`; `run-adapter` adds
it after invoking the command. Report `delay_measurement.status` and `.method`
separately from `delay_samples`. Supply `runtime.rtf` and `.scope` from actual
inference instrumentation when available. Missing values remain unknown.
Parent launcher wall time includes process startup, so it is not a measurement
of block deadlines or algorithmic latency.

Common diagnostics include whole-utterance broadband ITD/ILD errors and
unexplained projection energy. These describe observable consequences, not the
internal cause of every embedding-dependent or nonlinear artifact.

**Upstream synchronization required:** the pinned submodule README still uses
`direct + gain * estimate`. Its formula and residual-source pilots are not the
joint experimental contract. Brian must update those descriptions together
with his adapter; the parent does not silently update the submodule revision.

## Authority and change control

`docs/jaes/RESEARCH_PLAN.md` and the executable pipeline in the parent
repository define the current experiment. In particular, they own:

- EARS partitions and scene manifests;
- MMHR-HRIR receiver and geometry selection;
- oracle definitions;
- Gaussian attention and source-reinforcement equations;
- separator interchange format;
- common metrics and final cross-separator comparisons.

The submodule owns separator architecture, training data preparation, weights,
inference and separator-specific diagnostics. Changes to the common signal
model, corpora, splits, geometry, source ordering, delay treatment, metrics or
file contract must be flagged and discussed before implementation. They must
not arrive implicitly in a submodule update, because such changes alter the
experiment rather than only the separator.

The immediate integration target is a small local EARS/MMHR-HRIR pilot. Once
the contract passes locally, the same manifests and evaluation commands can be
run on the server without changing the scientific pipeline.

The parent pipeline is executed in two independent phases:

```text
python -m aar_benchmark run-oracles \
  --config configs/pilot.yaml \
  --run-id pilot_001

# Run the separator adaptor over outputs/pilot_001/scenes in the separator repo.

python -m aar_benchmark run-separator \
  --config configs/pilot.yaml \
  --run-dir outputs/pilot_001 \
  --separator PROC-X \
  --estimates-dir <separator-output-directory>
```

`run-oracles` must pass before integrating a real method. The adaptor must not
regenerate scenes, change gains or calculate a competing system output. Its
responsibility ends after writing `estimate_A.wav`, `estimate_B.wav` and
`result.json`; the parent pipeline performs the common output construction and
comparison against `ORACLE0`.
