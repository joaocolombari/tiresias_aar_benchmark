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
azimuth resolution and multiple HATS. Cross-HATS comparisons use intra-aural
channels; B&K intra-aural and behind-the-ear channels form a separate
within-HATS microphone-placement comparison. The measured SOBRAC BRIRs may be retained as a secondary
out-of-distribution room condition, but are not mixed with the anechoic primary
results.

The dry EARS signals are modeled as point-source inputs with digitally
controlled relative level. Source distance and the measurement loudspeaker's
directional response are inherited from MMHR-HRIR. The benchmark does not add
a separate human-mouth directivity model. This keeps the primary factors to
source geometry, HATS, microphone placement and separator behavior. A later
sensitivity study may add talker orientation with a published speech
directivity database, but it must be reported as a distinct factor rather than
silently folded into the HRIR rendering.

The primary MMHR-HRIR analysis is an anechoic spatial reference. Generalization
to rooms will be tested later by repeating the frozen pipeline with measured
BRIR sets at controlled reverberation conditions. Relative input SIR is held at
0 dB in the pilot and should be expanded to -5, 0 and +5 dB in the definitive
campaign.

## Geometry And Sigma

Experiment I evaluates sigma before introducing HATS or separator-specific
effects. The intended source is fixed at zero degrees and the interferer is
balanced across the two mirrored positions at plus and minus the source
separation. Head error is evaluated from minus half to plus half the
separation, the common region in which the intended source remains the nearest
source for both mirrored scenes.

Let `Delta` denote source separation, `x` head error, and `B` the maximum gain
in dB. With the target at zero and mirrored interferers at plus and minus
`Delta`, the balanced controller benefit is

```text
D(x) = B exp[-x^2/(2 sigma^2)]
       - B/2 {exp[-(x-Delta)^2/(2 sigma^2)]
              + exp[-(x+Delta)^2/(2 sigma^2)]}.
```

Its angular mean over the common target-nearest region is

```text
J(sigma, Delta) = (1/Delta) integral[-Delta/2, Delta/2] D(x) dx.
```

For separations no greater than 120 degrees, writing `u=x/Delta` and
`r=sigma/Delta` removes absolute separation and gives

```text
J(r)/B = r sqrt(pi/2) [3 erf(1/(2 sqrt(2) r))
                       - erf(3/(2 sqrt(2) r))].
```

The maximum is at `r=0.399820...`, yielding `sigma=0.4 Delta`; for `B=10 dB`,
the maximum angular-mean controller benefit is 6.8495 dB. Above 120 degrees,
part of the interferer-distance interval crosses the circular discontinuity.
If `F(a,b;sigma)` denotes the Gaussian integral from `a` to `b`, the wrapped
objective becomes

```text
J = (B/Delta) {F(-Delta/2, Delta/2; sigma)
               - F(360-3 Delta/2, 180; sigma)
               - F(Delta/2, 180; sigma)},       Delta > 120 degrees.
```

Each `F` has the usual error-function antiderivative. Numerical maximization of
this exact one-dimensional expression decreases the optimum ratio from 0.399
at 130 degrees to 0.330 at 180 degrees. This result is conditional on the
Gaussian dB-domain gain, mirrored interferer average and chosen angular
interval. Experiment I validates this circular analytical policy with rendered
speech instead of estimating an unrelated optimum for every separation.

The reduced validation uses three speaker-disjoint dyads. Each dyad is repeated
in all seven lexical EARS production styles: regular, loud, whisper, slow,
fast, low pitch and high pitch. The controller stage evaluates sigma from 2 to 90 degrees
in 2-degree steps. MBSTOI uses a coarse-to-fine search: a 4-degree sigma grid
followed by 2-degree refinement within 4 degrees of the coarse winner. The
interferer is evaluated on both sides and head orientation spans minus
half-separation to plus half-separation in 4-degree steps. The output under
perfect, zero-delay source estimates is compared with the clean binaural
target using MBSTOI.

Mirrored interferers are averaged at each angle, after which the MBSTOI curve
is integrated by the trapezoidal rule and normalized by angular width. The
same fixed speaker dyads are repeated across all configured speech-production
styles. Styles are averaged within dyad before inference, producing one score
per independent dyad, sigma, separation and HATS. A deterministic bootstrap
over dyads gives a 95% confidence interval. A sigma is
practically equivalent to the winner when its mean differs by at most 0.01 and
their confidence intervals overlap. The policy is selected on validation data
and later reported on held-out speakers, HATS, microphone configurations and
real separators. Control/source-estimate delay remains excluded from
Experiment I so geometric width and temporal alignment are not conflated.

An automatic convergence audit uses the same three complete dyads, including
all within-dyad styles, at 60-degree source separation. It restores the exhaustive 2-degree
sigma and head-angle grids and compares their winner with the adaptive search.
The adaptive search is accepted when the exhaustive MBSTOI penalty at its
selected sigma is no greater than 0.005.

The primary operating-envelope analysis is target centered. The intended
source is assigned before rendering and placed at zero degrees relative to the
head; the interferer is placed at plus or minus the tested separation. Head
alignment is therefore a prespecified system condition, not a post-hoc rule for
inferring which source was intended. The scientific claim is conditional:
given that the listener orients toward the intended source, the model controls
its reinforcement. The benchmark does not claim to infer auditory intent from
orientation alone.

Rotating the complete target-aligned geometry around the HATS would only change
the coordinate origin. The useful spatial factors are therefore source
separation, interferer side, HATS and microphone placement. Head-target
misalignment and transitions between intended sources are robustness
conditions and remain outside the primary sigma and leakage experiments.

For the perfect scalar-gain controller, `delta_tir_db` equals target gain minus
interferer gain. It is therefore the geometry-dependent selectivity of the
attention law and is mathematically independent of HATS. The HATS and
microphone comparisons use input TIR and absolute output TIR, including
left/right, better-ear and worse-ear values. Real-separator comparisons add
the effects of spatially dependent separation errors.

The executable pilot uses separations from 10 to 180 degrees in 10-degree
steps and sigma values
from 2 to 90 degrees in 2-degree steps. The two-degree sigma grid matches the
azimuth resolution of the primary MMHR-HRIR corpus. At 180 degrees, plus and
minus 180 degrees are the same circular rear direction and are evaluated once.

Sigma selection is evaluated in two stages:

1. Derive the controller policy analytically by maximizing normalized
   angular-mean delta TIR.
2. Check the circular analytical policy against MBSTOI on validation speech
   and freeze it.
3. Evaluate the frozen policy on held-out speech, HATS, microphone
   configurations and real separators.

A simple linear or piecewise policy is preferred over an unconstrained lookup
if its validation performance is comparable.

## Control-Path Delay And Nominal-Leakage Surface

The paper-facing temporal analysis delays only the head orientation used to
calculate attention gains. Source estimates remain perfectly separated and
time aligned. Actual head yaw drives the time-varying HRIR rendering, whereas
the controller uses `theta(t - control_delay)`. This isolates the control path
from source-estimate latency and tests the earlier SOBRAC conclusion using
predicted binaural intelligibility instead of projected TIR.

Control delay is crossed with source separation and nominal angular velocity.
Sigma follows the frozen circular analytical policy, including its correction
above 120 degrees. The primary outcome is MBSTOI loss
relative to otherwise identical instantaneous control. Component-energy TIR
is retained as a mechanistic secondary measure.

Separator quality is evaluated independently with both delays fixed at zero.
Symmetric cross-source leakage spans ideal separation and finite nominal
cross-source leakage SDR values from 40 to 0 dB. This parameter is the imposed
ratio in the controlled mixing model, not the measured output SDR of a real
separator. It isolates symmetric cross-talk only and does not represent target
suppression, uncorrelated artifacts, spectral or phase distortion, source
swaps, or algorithmic delay. Real separators are therefore evaluated with
separate diagnostics for target retention, leakage, distortion and delay, as
well as end-to-end intelligibility. For every source separation, the target is head aligned
and sigma follows the frozen circular analytical policy. MBSTOI loss relative to ideal
separation quantifies distance from the oracle, while MBSTOI gain over the
unprocessed scene establishes whether enhancement remains useful.

This surface uses the same number of fixed speaker dyads as the sigma-policy
experiment. Each dyad is evaluated in all seven EARS production styles, which
are treated as repeated conditions and averaged within dyad before bootstrap.
The local pilot reuses the three sigma-validation dyads because its reduced EARS
subset has no second speaker-disjoint sample spanning every style. The full
campaign uses `speaker_disjoint` selection. A coarse pass evaluates ideal
separation and a sparse finite-SDR grid. Independently for each source
separation, the resumable fine pass identifies the adjacent coarse points with
the largest mean MBSTOI-loss slope and evaluates only the configured SDR values
inside that interval. Both passes contribute to the same pair-level table and
preserve identical geometry, signals and HATS conditions.

The reduced pipeline uses six speakers forming three fixed dyads, each repeated
across seven styles. It is therefore a three-unit implementation pilot rather
than a 21-pair inferential sample. Paper-facing uncertainty and separator
conclusions use the larger speaker-disjoint campaign.

Interferer sides and speech styles are averaged within fixed speaker dyad before
deterministic dyad-level bootstrap. HATS and microphone
configurations are never treated as statistical repetitions and are reported
separately. Real separators are later placed against the controlled SDR surface
using their measured leakage, target retention and final AAR output.

The old source-estimate-delay grid remains an implementation diagnostic. It is
not one of the two primary paper-facing requirement analyses because delayed
reinforcement introduces direct-plus-delayed comb filtering as a separate
mechanism.

Specifically, the projected metric fits
`y = c_A x_A + c_B x_B + r` using undelayed binaural references and computes
`10 log10(||c_A x_A||^2 / ||c_B x_B||^2)`. The residual `r` is excluded. When
the output contains `x_A[n-tau]`, short-lag waveform decorrelation transfers
physically present target energy into `r`, creating a delay-dependent TIR loss
that reflects reference misalignment as well as system behavior. It therefore
cannot define the separator latency requirement.

At the configured 10 dB maximum gain, delayed target reinforcement has
amplitude `g_A - 1 = 2.162` relative to the direct target image. The delayed
copy can thus cause real comb filtering and envelope distortion. MBSTOI is used
to quantify the resulting predicted binaural-intelligibility loss without
discarding delayed target energy solely because of waveform misalignment.

The main presentation consists of three control-delay heatmaps, one per
angular velocity, and a separator-SDR figure combining a
separation-by-SDR loss heatmap with benefit-over-unprocessed curves.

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

MBSTOI remains the primary binaural intelligibility prediction for the
normal-hearing rendering analysis. HASPI is the complementary
hearing-loss-aware intelligibility outcome. No hearing-aid fitting,
amplification, compression, CAMFIT, NAL-R or WDRC is applied: the evaluated
signals differ only through the AAR source-reinforcement pipeline. Presentation
level and the selected Bisgaard standard audiograms must be frozen before the
definitive run.

The HASPI requirement analysis does not compare source separations using a
fixed attention width. For every separation, sigma is selected by the frozen
circular analytical policy before the output signals are rendered. In the
pilot, separations of 30, 60, 90, 120 and 180 degrees used sigma values of
11.99, 23.99, 35.98, 47.98 and 59.41 degrees, respectively. Consequently, the
HASPI curves evaluate whether this adaptive geometric policy remains useful
across source configurations; they are not an independent search for sigma.
The relatively small variation with source separation is therefore expected.
Residual differences arise from the KEMAR HRIRs, binaural acoustic cues and
the nonlinear auditory and intelligibility stages of HASPI.

The separator HASPI figure places gain over `UNPROC` and loss relative to
`ORACLE0` in the same figure for each audiogram. Controller-delay results remain
in a separate figure because they isolate a different system path.

## Future Work

### Reverberant environments

- [ ] Repeat the frozen target-centered pipeline with measured BRIR sets at
  prespecified reverberation times and direct-to-reverberant ratios.
- [ ] Keep anechoic MMHR-HRIR and reverberant BRIR results as separate domains;
  do not pool them as statistical repetitions.
- [ ] Test whether the analytical sigma policy, leakage tolerance and real-
  separator ranking transfer from the anechoic reference to rooms.

### Talker directivity

- [ ] Add frequency-dependent human speech directivity as a separate source
  model using a published, versioned directivity database.
- [ ] Prespecify talker orientation relative to the listener and normalize the
  directivity model to its frontal response before combining it with HRIRs or
  BRIRs.
- [ ] Evaluate frontal, oblique and lateral talker orientations without
  silently mixing source directivity with HATS or separator effects.
- [ ] Report the mismatch between the EARS speaker and the external directivity
  pattern as a limitation; do not present the pattern as speaker specific.

## Definitive-Campaign TODO

### Multi-HATS and microphone configurations

- [ ] Inspect `KEMAR_s.sofa`, `Head_s.sofa`, `DADEC_s.sofa` and
  `BKwHA_s.sofa`, recording `Data.IR` dimensions, receiver metadata, sampling
  rate, source-position convention and available azimuths.
- [ ] Freeze and document the left/right receiver map for KEMAR, HEAD acoustics
  and DADEC ear channels.
- [ ] Identify the B&K ear-channel pair and every valid left/right BTE pair from
  SOFA metadata or the MMHR-HRIR documentation. Receiver indices must not be
  inferred from array order alone.
- [ ] Add a definitive cross-HATS configuration using intra-aural channels for
  KEMAR, HEAD acoustics, DADEC and B&K. Analyze B&K ears versus a representative
  B&K BTE pair separately so microphone placement is changed while the HATS is
  held fixed.
- [ ] Add a preflight report that confirms receiver count, selected indices,
  sample rate, nearest requested source directions and left/right orientation
  before expensive processing starts.
- [ ] Run a short polarity and lateralization sanity check for every receiver
  pair before launching the full campaign.
- [ ] Run the frozen sigma policy, control-delay analysis and nominal-leakage
  analysis for every configured HATS/microphone condition. Report conditions
  separately; HATS and microphone configurations are not statistical
  repetitions.
- [ ] Test whether the analytical sigma policy remains practically equivalent
  to the MBSTOI-best candidate across HATS and microphone configurations.
- [ ] Keep the completed KEMAR pilot as an implementation check. Paper-facing
  multi-HATS inference must use the frozen full-corpus manifests and not relabel
  the KEMAR-only run as the definitive campaign.

### HASPI

- [x] Select and pin one validated HASPI implementation and record its
  version, reference and parameterization. Confirm whether the minimal
  `pyclarity` installation used for MBSTOI provides the required modules and
  dependencies on Windows.
- [x] Define the mapping from digital level to acoustic presentation level.
  HASPI results must not be generated from an arbitrary dBFS value.
- [x] Freeze the pilot hearing-loss conditions: normal hearing plus a small,
  justified set of Bisgaard standard audiograms. Record the left and right
  audiograms explicitly even when they are symmetric. Reuse the versioned
  Bisgaard table and listener representation from `tiresias-eval`.
- [x] Keep hearing-aid processing outside this analysis. Do not apply CAMFIT,
  NAL-R, WDRC, openMHA processing or any other fitting-dependent gain.
- [x] Define references consistently: the clean rendered target is the speech
  reference, while `UNPROC`, `ORACLE0`, impaired oracles and real-separator AAR
  outputs are evaluated conditions.
- [x] Because HASPI is monaural, calculate both ears independently
  and retain left, right, better-ear, worse-ear and prespecified binaural
  aggregation fields. Do not describe this aggregation as a binaural auditory
  model.
- [x] Exclude HASQI. Its standard hearing-loss workflow introduces a
  fitting-dependent reference and would confound the isolated contribution of
  AAR reinforcement with the selected prescription.
- [x] Use a prespecified representative subgrid rather than the complete
  factorial grid because HASPI is computationally expensive.
- [x] Add validation tests covering identical reference/processed signals,
  deterministic repeated execution, channel exchange and controlled
  degradation before launching the server run.
- [x] Add trial, pair-level and summary tables with audiogram, ear,
  presentation level, processing rule (`none`), separator, HATS, microphone configuration,
  source separation and delay as explicit fields.
- [ ] Update figures and manuscript language so MBSTOI and HASPI are
  presented as model predictions rather than listening-test outcomes.

### Expanded definitive campaign

- [x] Make deterministic EARS sentence selection depend only on paths relative
  to the configured corpus root. Mac, Windows and server installations must
  produce identical manifests from the same seed and corpus version.
- [x] Select fixed speaker dyads once and repeat every dyad in each configured
  EARS production style. The reduced pipeline uses three dyads; the definitive
  configuration should increase this to approximately 30 dyads.
- [x] Treat speaker dyad as the independent sampling unit. Average repeated
  styles within dyad before inference and use dyad-level bootstrap; do not
  count the seven style observations as independent speech pairs.
- [ ] Freeze separate validation and test speaker manifests. The definitive
  test dyads must exclude every speaker used to validate the sigma policy or
  choose implementation thresholds.
- [ ] Increase the definitive configuration to approximately 30
  speaker-disjoint target/interferer dyads.
- [ ] Create a versioned definitive YAML configuration with the full EARS root,
  all verified MMHR-HRIR HATS/microphone configurations, the frozen sigma
  policy, approximately 30 test dyads, and the prespecified HASPI subgrid.
- [ ] Use a new run identifier such as `jaes_definitive_001`. Preserve
  `jaes_pilot_001` as implementation evidence and never merge pilot and
  definitive metric tables.
- [ ] Generate and compare the Mac and Windows pair manifests before starting
  expensive processing. Require identical relative paths, speaker IDs,
  sentence IDs, styles and pair IDs.
- [ ] Estimate the definitive MBSTOI and HASPI call counts from the frozen
  configuration, verify available storage and wall-clock time, then launch the
  resumable server campaign.

## Open Decisions

- Final set of real separators and common input/output contract.
- Causality, look-ahead, sample rate and native delay of every separator.
- Training, validation and test speaker manifests.
- Gender, timbre, speaking-style and age balancing criteria for EARS.
- HATS and source geometries used for training versus held-out evaluation.
- Final source-position and angular-separation grid.
- Validation rule used to derive the adaptive sigma policy.
- Final Bisgaard audiograms and presentation level for HASPI.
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
joint experiment, this document and the executable parent pipeline define the
system-level questions and common evaluation contract. The submodule
documentation remains authoritative for separator-specific implementation and
evidence. Proposed changes to corpora, splits, geometry, signal model, delay
treatment, metrics or interchange files must be flagged and discussed before
implementation; they must not enter implicitly through a submodule update.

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
