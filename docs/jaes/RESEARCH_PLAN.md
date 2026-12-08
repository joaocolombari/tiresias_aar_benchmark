# JAES Research Plan

## Execution hierarchy and frozen decisions

The extended submission deadline is **14 December 2026** (author-confirmed
extension; the archived call retains the original date). The integration target
is Friday, leaving three days for writing. The pilot is not a definitive result.

The scientific narrative and execution dependencies are:

1. **Controller envelope:** demonstrate selectivity versus directional-error
   tolerance. This is a mechanistic result, not a listening experiment.
2. **Analytical circular policy:** derive the angular-mean optimum. This is the
   sole operational policy in oracles, control/leakage requirements and real
   separator evaluation.
3. **Predicted-intelligibility validation:** compare that low-complexity policy
   against an empirical MBSTOI-best candidate separately for each HATS/microphone.
   The empirical winner is a reference, never a condition-specific operational
   lookup table. A favourable result validates a model prediction, not human
   attention or clinical benefit.
4. **Temporal requirements:** distinguish delayed orientation from delayed source
   estimates. The former changes the gain controller; the latter adds delayed
   reinforcement to the direct scene.
5. **Leakage requirements:** isolate symmetric cross-talk with both delays zero.
6. **Real separators:** Brian owns training and model-specific inference. The
   parent materializes common batches, invokes an explicit adapter command and
   evaluates independent binaural A/B estimates with the same analytical policy.

HASPI is a complementary outcome for **control delay and leakage**, using the
same relevant signal conditions. It is not a detached experiment and does not
currently evaluate source-estimate delay. No fitting/compression is applied in
the primary analysis, to avoid confounding source reinforcement with WDRC gain.

“Attention model” means a **deterministic geometric proxy for orientation-driven
control**, not a validated cognitive model.

### Independent units, comparison families and precision

- The independent sampling unit is the speaker dyad. Average styles and mirrored
  sides within dyad; never count angles, HATS or audiograms as independent speech
  observations.
- Retain separate HATS/microphone rankings and paired differences. The
  `cross_hats_intra` family includes intra-aural microphones only. The
  `hbk_microphone` family compares HBK intra-aural and BTE within the same HATS.
  HBK ears can enter both *views*, never twice as independent observations.
- Use the upper 95% dyad-bootstrap confidence bound of paired MBSTOI loss for
  noninferiority against a margin initially set to **0.01**. Two-sided practical
  equivalence requires the whole paired interval inside ±0.01; marginal CI
  overlap is not an equivalence test. Development comparisons against a winner
  selected on those data are exploratory; confirmatory comparisons must freeze
  alternatives on development data and evaluate held-out speakers.
- Size the definitive test sample from development-only paired variance, seeking
  a 95% interval half-width of **0.005** on prespecified primary contrasts.
  `precision-plan` reports a Student-t planning approximation and corpus-cap
  feasibility. It is not a power guarantee. Three pilot dyads give an unstable
  variance estimate, so inspect sensitivity. Thirty dyads is a planning example,
  not an automatically adequate N. Freeze N before examining test outcomes.
- Validation and test need not have equal dyad counts. `freeze-manifests` records
  disjoint training/validation/test speakers, relative input paths and content
  hashes. Configure `speech.frozen_manifest` before definitive processing. Give
  the identical manifest to Brian; do not create independent model-specific splits.

### Complete trajectories and natural speech

For separation Delta and speed v, the triangular trajectory period is
`T = 2 Delta / v`. With `complete_cycles: true`, duration is the smallest
integer number of periods at least `evaluation_duration_s`. Short cycles are
repeated as motion, **not as repeated speech**. The current full grid requires
up to 12 seconds of natural speech. Select sufficiently long recordings before
processing. A shared natural master window fixes starting sample and level
normalization across control conditions; each condition takes the required
prefix. Report condition duration explicitly. Velocity comparisons remain
conditional on these different observation durations.

### Reproducibility and bounded validation

- Preserve old runs. New fingerprints intentionally reject legacy preparation
  without provenance; use a new run-id rather than relabelling earlier outputs.
- Cell-level, content-addressed metric checkpoints preserve completed work even
  if a pair task is interrupted. Task tables use atomic replacement. Relevant
  signal inputs, file contents, implementation and metric versions participate
  in invalidation; worker counts do not.
- `validate-local --config configs/validation.yaml --output outputs/local_validation_v2`
  audits real metrics and reduced versus dense grids with a one-hour budget.
  `configs/validation_overnight.yaml` prespecifies a larger audit with four
  within-dyad styles, six sentinel separations and a 5-degree head grid; passing
  `--dense-sigma-step 2` makes the reference grid exhaustive in sigma.
  Passing applies only to that explicit grid/corpus/HATS. A larger audit needs
  its own frozen configuration and budget, not a claim inferred from the small
  audit.
- Only one speaker dyad is available locally with complete cycles and all four
  long-enough styles, because six speakers must also supply two training and two
  test speakers. The overnight audit therefore measures grid regret, not
  population precision; its bootstrap is descriptive.
- A failed convergence audit is a gate, not a warning to ignore. Keep dense
  evaluation or revise the development search; never silently adopt a failed
  approximation.
- **Local audit result (2026-12-07).** `configs/validation.yaml` (SHA-256
  `1db23d10…27ea90`) passed on the single available KEMAR intra-aural
  configuration: MBSTOI identity 1.0, HASPI identity 0.99999, zero-delay
  control loss 0.0, and reduced-versus-dense regret 0.0/2.6e-6/0.0/0.0 for 20,
  60, 130 and 180 degrees. The dense audit used a 10-degree head grid and one
  dyad in one style, so this result does **not** generalize to other HATS,
  styles, durations or the full coarse-to-fine search. It only shows that the
  prespecified local reduction did not alter the selected sigma there.
- The written summary is produced after all stages, and numpy scalar types are
  canonicalized before JSON serialization; the first audit attempt completed
  the metrics but failed while writing `validation_summary.json`. A regression
  test now covers that path. Cached metric cells made the corrected rerun take
  33 s instead of roughly eight minutes.
- A probe with a 30-degree dense head grid failed the score-difference gate
  (0.0098 at 60 degrees) even though its regret was zero. That probe was
  coarser than the 20-degree reduced grid, so the difference measured angular
  quadrature, not the sigma reduction. `validate-local` now rejects a dense
  step coarser than the reduced step and includes the reduced winner in the
  dense reference. The failed probe output is retained as evidence; it is not
  an adopted configuration.
- Full-campaign normal-hearing and hearing-loss results remain model predictions.
  Do not infer clinical benefit or perceptual equivalence from them.

### Optional fitting investigation (not on the critical path)

Inspected `joaocolombari/tiresias-eval` at
`309a644599c4455050583ec56da9f8092b1243a9`, particularly
`experiments/prescriptions/README.md`. Reusable pieces include Bisgaard listeners,
CAMFIT gain tables and the CEC1 openMHA chain with ADM bypassed
(`one_mic_reference`). However, its calibration is **100 dB SPL per 0 dBFS at
input and 120 dB SPL at output**, whereas this benchmark maps clean-target RMS
to scene presentation SPL. Copying tables alone would be incorrect.
Integration additionally needs the openMHA executable, four-channel duplication
for that chain, level conversion, filter-bank/attack/release checks, and
latency treatment. No compression code or generated prescriptions were copied.
If implemented later, use a separately calibrated supplementary condition, not
an implicit modification of the primary HASPI analysis.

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
 noninferior to the winner when the upper confidence bound of paired dyad loss
 is at most 0.01. The analytical operational policy is checked on validation data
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

This surface uses a separately configured, precision-planned number of fixed
speaker dyads. Each dyad is evaluated in the configured EARS production styles, which
are treated as repeated conditions and averaged within dyad before bootstrap.
The local pilot reuses the sigma-validation dyads because its reduced EARS
subset has no second speaker-disjoint sample spanning every style. The full
campaign uses `speaker_disjoint` selection. With complete cycles, that reduced
subset must also supply at least 12 s per requested style; the currently
downloaded subset does not, so local validation uses one dyad in one style and
does not exercise the multi-style pilot. A coarse pass evaluates ideal
separation and a sparse finite-SDR grid. Independently for each source
separation, the resumable fine pass identifies the adjacent coarse points with
the largest mean MBSTOI-loss slope and evaluates only the configured SDR values
inside that interval. Both passes contribute to the same pair-level table and
preserve identical geometry, signals and HATS conditions.

The reduced pipeline uses six speakers forming three fixed dyads, each repeated
across seven styles. It is therefore a three-unit implementation pilot rather
than a 21-pair inferential sample. Since complete control cycles require at
least 12 s of natural speech in every selected style, the *currently downloaded*
six-speaker subset cannot satisfy that selection: only two speakers have >=12 s
of `fast` material. The pilot therefore needs the full corpus (or a versioned
reduced-style configuration reported as such); locally only
`configs/validation.yaml` (one dyad, one style) is executable. Paper-facing
uncertainty and separator conclusions use the larger speaker-disjoint campaign.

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

## Analytical-Sigma Robustness, Reinforcement Scale And Benefit Decomposition

`sigma-robustness` crosses source-estimate delay `tau` with symmetric leakage
`L` and evaluates `sigma = m * sigma_analytical` over the target-nearest head
interval (MBSTOI integrated over angle, sides and styles averaged within dyad).
It answers whether the analytical optimum degrades under joint impairments and
whether another width predicts higher MBSTOI inside a cell. The empirical best
multiplier is a reference, never a lookup table. Local configurations:
`configs/sigma_robustness_local.yaml` (tau {0,5,10,20,40} ms x L {ideal,20,10}
dB x m {0.5..2}, five HATS/microphone configurations) and
`configs/reinforcement_scale_local.yaml` (analytical width only).

The output generalizes to `y = x + lambda * sum (g_i - 1) xhat_i[n - tau]`.
`lambda = 1` is the frozen protocol, `lambda = 0` is `UNPROC` and `.inf`
removes the direct path (`*_ONLY`). `lambda > 1` exceeds the +10 dB target-gain
ceiling; because MBSTOI is level invariant it is equivalent to attenuating the
direct path by `1/lambda` (occlusion), which changes the open-listening
contract. It is a sensitivity analysis unless João decides otherwise.

At the analytical width and for every `lambda`, the surface reports
`B = Q(cell) - Q(UNPROC)`, `L_delay = Q(ORACLE0) - Q(tau, ideal)` and
`L_res = Q(tau, ideal) - Q(cell)`, so `Q(ORACLE0) - Q(UNPROC) = B + L_delay +
L_res` by construction (arithmetic consistency, not independent causes), plus
the number of dyads with `B > 0`. For a real separator, its measured delay
selects the `ORACLE_D` row and `L_res` becomes the separator residual.

MBSTOI reference alignment is configurable: `q0` (reference on the direct
clock; primary, comparable with SOBRAC and the rest of the benchmark), `qd`
(reference shifted by the known `tau`, one lag for both ears, audio unchanged)
and `qstar = max(Q0 on the common support [tau, N), QD)`. The lag set {0, tau}
is fixed before scoring and applied identically to `UNPROC`, oracles and real
separators. Under `qd`/`qstar`, `Q(UNPROC)` depends on `tau`. Adding `qd` or
`qstar` costs two extra MBSTOI calls per nonzero-delay condition.

**Local result (2026-12-08, model prediction, 3 dyads, `regular`).** At
`tau = 0` the analytical width was the discrete MBSTOI winner in 60/60 cells
(KEMAR, HEAD, DADEC, HBK ears, HBK front BTE x 30/60/120/180 deg x ideal/20/10
dB leakage); refined vertex 0.96-1.10 x sigma_analytical; B = +0.075 to +0.099
with ideal separation, positive in every dyad. Leakage costs L_res ~0.005 (20
dB) and ~0.019 (10 dB). Any estimate delay >= 5 ms makes B <= 0 under Q0 at
lambda = 1 (L_delay 5-20x L_res). Under Q*, lambda >= 2 keeps B > 0 up to 40 ms
(KEMAR), so the delay conclusion depends on the alignment convention. Details:
`outputs/jaes_overnight_report/ANALYSIS.md` (not versioned).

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

### Focus switching (A to B)

- [ ] Evaluate transitions of intended source (head turn from A to B) as a
  separate robustness condition: time to reinforce the new target, transient
  reinforcement of the previous target, and its dependence on sigma, angular
  velocity and control/estimate delay. Kept outside the primary
  target-centered sigma, delay and leakage experiments.

## Literature Review TODO

- [ ] Gaze- and head-steered hearing aids and beamformers: Kidd and
  colleagues (visually guided beamforming), Best and colleagues (benefit and
  limitations of gaze/head-steered directionality in dynamic conversations),
  Favre-Félix and colleagues (eye-gaze steering, EOG-based control),
  Hendrikse and colleagues (head and gaze behaviour in virtual audiovisual
  scenes and its effect on hearing-aid algorithms). Extract steering latency,
  angular selectivity, behavioural orientation error and reported benefit to
  position the Gaussian controller and its sigma policy.
- [ ] Auditory attention decoding (AAD) for gain control: Geirnaert and
  colleagues (EEG-based AAD reviews, decision-time versus accuracy trade-off,
  gain-control models of switching). Contrast decision latency with the
  orientation-control delays tested here and cite AAD as an alternative or
  complementary source of the attention signal.
- [ ] Verify every citation against the original publication (authors, year,
  venue, DOI) before it enters the manuscript; do not cite from memory.

## Definitive-Campaign TODO

### Multi-HATS and microphone configurations

- [x] Inspect `KEMAR_s.sofa`, `Head_s.sofa`, `DADEC_s.sofa` and
  `BKwHA_s.sofa` (MMHR-HRIR v1.3.1, Zenodo 3767044, MD5 verified). All are
  `SimpleFreeFieldHRIR`, 44.1 kHz, 12722 measurements x 294 taps, 2-degree
  horizontal grid, positive azimuth to the left. KEMAR/HEAD/DADEC have two
  receivers; B&K has eight.
- [x] Freeze the left/right receiver map: index 0 is left (`y > 0`) and index 1
  right for KEMAR, HEAD acoustics, DADEC and the B&K ears.
- [x] B&K BTE pairs from `ReceiverPosition`: (2,3), (4,5), (6,7) at
  x = -13.6, -21.2 and -28.5 mm (front, middle and rear BTE microphones;
  front/middle/rear is inferred from the x coordinate, not a metadata label).
  The front pair (2,3) is the representative BTE configuration.
- [x] Cross-HATS intra-aural configuration and `hbk_microphone` group
  (HBK ears versus HBK `bte_front`) are in `configs/sigma_robustness_local.yaml`.
  The KEMAR pilot is intentionally unchanged.
- [x] Preflight report: `python -m aar_benchmark hrir-preflight --config <yaml>`
  checks receiver count, indices, nearest requested directions, comparison
  groups and lateralization; `campaign` runs it as a gate and writes
  `hrir_preflight.json`.
- [x] Lateralization sanity check (SOFA +/-90 deg: level and lag at the left
  receiver) passed for all four HATS ears and all three B&K BTE pairs
  (ILD 9.8-21.6 dB; ITD sign correct).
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
   configuration count is set by development-only precision planning.
- [x] Treat speaker dyad as the independent sampling unit. Average repeated
  styles within dyad before inference and use dyad-level bootstrap; do not
  count the seven style observations as independent speech pairs.
- [ ] Freeze separate validation and test speaker manifests. The definitive
  test dyads must exclude every speaker used to validate the sigma policy or
  choose implementation thresholds.
- [ ] Freeze the definitive number of speaker-disjoint target/interferer dyads
  from the development precision plan and corpus feasibility, not a fixed 30.
- [ ] Create a versioned definitive YAML configuration with the full EARS root,
  all verified MMHR-HRIR HATS/microphone configurations, the frozen sigma
   policy, the precision-planned test dyads, and the prespecified HASPI subgrid.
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
- MBSTOI reference-alignment convention for the paper (proposed: Q0 primary,
  Q* as sensitivity).
- Whether the reinforcement scale lambda is a paper parameter or only a
  sensitivity analysis (lambda > 1 exceeds the +10 dB ceiling).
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
