# JAES Research Plan

## Purpose

This branch extends the SOBRAC study into a computational evaluation of
head-orientation-driven reinforcement using real source separators. IMU, BLE,
firmware and telemetry characterization are attributed to the SOBRAC paper and
are not repeated as primary experiments.

The attention model remains monophonic: it assigns one scalar gain to each
source estimate. Binaural processing occurs in the acoustic rendering and
separator stages.

## Scientific Questions

1. Is there a simple geometry-dependent policy for selecting the Gaussian
   attention width, sigma, that remains stable across HATS and real separators?
2. What is the pipeline tolerance surface as a function of source-estimate
   delay and cross-source leakage?
3. Where do the evaluated real separators lie on this controlled tolerance
   surface?
4. How much residual loss is associated with target suppression, distortion,
   spatial-cue error and other effects not represented by the controlled
   delay-and-leakage model?

The final set of separators is deliberately open. Methods are named `PROC-X`
until their implementations, configurations and evaluation contracts are
frozen.

## Main Contributions

1. A spatial operating-envelope analysis across source positions, source
   separations, HATS and microphone configurations from MMHR-HRIR.
2. An end-to-end comparison between controlled separator impairments and real
   separators inside the source-reinforcement architecture.

A real-time demonstration may be reported as supplementary engineering work,
but is not required for the primary claims.

## Signal Model

For ear `e` and sources `A` and `B`, the augmented output is

```text
y_e[n] = x_A,e[n] + x_B,e[n]
       + (g_A[n] - 1) xhat_A,e[n]
       + (g_B[n] - 1) xhat_B,e[n]
```

`x_s,e` is the acoustic image of source `s`, `xhat_s,e` is the corresponding
source estimate and `g_s` is the scalar attention gain. Maximum gain remains
10 dB unless a later documented decision changes it.

## Controlled Reference Conditions

The clean source images are available when synthesizing the benchmark, which
allows idealized oracle references:

- `UNPROC`: no source reinforcement;
- `ORACLE0`: perfect estimates, zero delay and zero leakage;
- `ORACLE-T(tau)`: perfect separation with controlled delay `tau`;
- `ORACLE-L(L)`: zero delay with controlled cross-source leakage `L`;
- `ORACLE-TL(tau, L)`: controlled delay and leakage together;
- `PROC-X`: output of each real separator under evaluation.

For symmetric controlled leakage,

```text
xhat_A[n] = x_A[n - tau] + kappa x_B[n - tau]
xhat_B[n] = x_B[n - tau] + kappa x_A[n - tau]
kappa = 10 ** (-L / 20)
```

`L = infinity` means `kappa = 0`. These oracle conditions characterize the
pipeline rather than any particular separator. A real separator is compared
with the tolerance surface using its measured delay and observed errors.

Controlled leakage does not model target suppression, nonlinear distortion,
source permutation or spatial-cue errors. Those effects must be measured from
the real separator outputs.

## Data

### Speech

EARS is the primary clean-speech corpus. It contains anechoic full-band speech
at 48 kHz from 107 speakers. Training, validation and test partitions must be
speaker-disjoint.

The published speaker metadata are not age-balanced:

| Age range | Speakers |
|---|---:|
| 18-25 | 30 |
| 26-35 | 23 |
| 36-45 | 17 |
| 46-55 | 18 |
| 56-65 | 15 |
| 66-75 | 2 |
| Not reported | 2 |

These are speaker ages, not listener ages. Their relevance is vocal diversity
for separator training and evaluation. The criteria used to balance gender,
voice characteristics, speaking style and age in the selected subset remain an
open design decision. Gender and broad timbral diversity may be more useful
than forcing equal counts across sparsely populated age groups.

### Spatial responses

MMHR-HRIR is the primary spatial corpus. The main analysis uses its high
azimuth resolution, multiple HATS and the B&K behind-the-ear microphone
channels. The measured SOBRAC BRIRs may be retained as a secondary
out-of-distribution room condition, but are not mixed with the anechoic primary
results.

## Geometry And Sigma

The design must vary both angular separation and absolute source position so
that lateral position is not confounded with separation. The exact grid remains
to be frozen after confirming computational cost and separator assumptions.

Sigma selection is evaluated in two stages:

1. Determine `sigma*(separation)` using oracle conditions on validation data.
2. Freeze the resulting policy and compare it with the fixed 30-degree SOBRAC
   baseline on the test data and across real separators.

A simple linear or piecewise policy is preferred over an unconstrained lookup
if its validation performance is comparable.

## Metrics

Primary system metrics:

- target-to-interferer ratio improvement;
- MBSTOI as predicted binaural intelligibility;
- effective source gain and loss relative to the corresponding oracle.

Separator diagnostics:

- SI-SDR or an equivalent decomposition reported with known alignment;
- target retention;
- cross-source leakage;
- ITD/ILD or related spatial-cue errors;
- measured algorithmic delay;
- execution time and real-time factor.

HASPI and HASQI remain optional. If used with a Bisgaard audiogram, the study
must also define presentation level, amplification and any compression. A
normal-hearing condition and a standard moderate-loss profile such as N3 are
candidate conditions, not yet frozen.

## Open Decisions

- Final set of real separators and common input/output contract.
- Causality, look-ahead, sample rate and native delay of every separator.
- Training, validation and test speaker manifests.
- Gender, timbre, speaking-style and age balancing criteria for EARS.
- HATS and source geometries used for training versus held-out evaluation.
- Final source-position and angular-separation grid.
- Validation rule used to derive the adaptive sigma policy.
- Whether HASPI/HASQI and Bisgaard audiograms fit the schedule.
- Whether speech-language-hearing collaborators can take a bounded scientific
  responsibility that reduces rather than increases the core team's workload.
- Whether the real-time prototype is stable enough for supplementary reporting.

## Repository Policy

- `legacy-sobrac`: immutable completed SOBRAC state.
- `main`: stable shared integration branch.
- `codex/jaes-work`: current JAES development branch.
- Generated audio, figures, models and large result tables are not committed.
- Method decisions belong in this document until the manuscript exists.
- New Markdown files require a distinct long-lived purpose; short-lived notes
  belong in issues, commit messages or the manuscript draft.

### Separator Submodule

The repository
[`BrianLahr/jaes-special-issue-nov26`](https://github.com/BrianLahr/jaes-special-issue-nov26)
is mounted at `external/jaes-special-issue-nov26` as a Git submodule. It owns
the separator implementations, model-specific diagnostics, training records
and their upstream development history. This benchmark repository owns the
common spatial scenes, controlled oracle conditions, attention policy,
end-to-end metrics and cross-separator comparisons.

The superproject pins an exact submodule commit. Updating the separator code is
therefore an explicit experimental change: the new upstream commit must be
reviewed, the submodule pointer committed and the affected benchmark results
regenerated. Files from the submodule are not copied into this repository.

The two repositories currently contain overlapping planning material. For the
joint experiment, this document defines the system-level questions and common
evaluation contract. The submodule documentation remains authoritative for
separator-specific implementation and evidence. Contradictory methodological
choices must be resolved before either document is used to generate final
results.

## Immediate Gate

Before full experiments, every real separator must provide:

- implementation and model version;
- training corpus and speaker split;
- HATS, microphone channels and angles seen during training;
- input/output channel convention;
- sample rate, block size, context and look-ahead;
- source-ordering or permutation rule;
- measured algorithmic delay;
- objective function and output normalization;
- weights and reproducible inference configuration.

No final separator ranking is produced until this contract is complete.
