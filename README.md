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

### Current execution contract

Use a **new run-id** for this revision. Earlier pilot outputs remain evidence of
the earlier method and are not silently reused. Preparation compatibility,
content hashes, metric versions and cell-level atomic caches now govern resume.

The experiment hierarchy is **controller envelope → analytical circular sigma
policy → MBSTOI validation → temporal requirements → leakage requirements →
real separators**. HASPI complements control-delay and leakage evaluation only.
All operational stages use the analytical circular optimum, not an empirical
MBSTOI lookup table. “Attention” is a geometric control proxy.

Fast real-model and grid validation (one-hour budget):

```bash
python -m aar_benchmark validate-local \
  --config configs/validation.yaml \
  --output outputs/local_validation_v2 \
  --max-seconds 3600
```

A failed audit exits nonzero; passing validates only its recorded grid. The
full campaign is not launched by this command. For a larger audit, use the
versioned `configs/validation_overnight.yaml` with an explicit budget and an
exhaustive sigma reference:

```bash
python -m aar_benchmark validate-local \
  --config configs/validation_overnight.yaml \
  --output outputs/local_validation_overnight_v1 \
  --max-seconds 43200 \
  --dense-angle-step 5 \
  --dense-sigma-step 2
```

`--dense-sigma-step` replaces the configured sigma values with a uniform
exhaustive grid for the dense reference; the default compares against the
configured values plus the analytical optimum. The dense head step must be no
coarser than the reduced search step (currently 20 degrees), otherwise the
score difference reflects angular quadrature rather than the sigma reduction;
the command rejects such a configuration. The dense reference always includes
the reduced winner, so regret is defined even when it lies off the uniform grid. The overnight configuration has
four within-dyad styles but only one local dyad, because six speakers cannot
form two dyads plus training and test partitions. Its result therefore audits
the grid, not population precision.

Plan test precision from development-only paired differences:

```bash
python -m aar_benchmark precision-plan \
  --input outputs/<development-run>/metrics/sigma_policy_contrasts.csv \
  --metric paired_policy_loss \
  --output outputs/precision_plan.json \
  --half-width 0.005 --margin 0.01 --max-dyads 50
```

The result is a variance-based planning approximation, not proof that 30 dyads
are enough. Frozen validation/test comparators and an adequate independent
sample are required for confirmatory noninferiority. Bootstrap repetitions
cannot replace independent dyads.

Before definitive training/evaluation, set `pair_selection_mode: speaker_disjoint`,
choose the test count from the precision plan, then freeze shared partitions:

```bash
python -m aar_benchmark freeze-manifests \
  --config configs/<definitive>.yaml --output outputs/frozen_speech.json
```

Set `speech.frozen_manifest` in that configuration to the manifest path (relative
to its YAML). Brian must use its training speakers and exclude every validation/
test speaker. The six-speaker pilot cannot supply three validation dyads plus
an independent test cohort and training set.

HATS entries have `comparison_groups: [cross_hats_intra]` for ear microphones.
For HBK ear microphones use `[cross_hats_intra, hbk_microphone]`; HBK BTE uses
`[hbk_microphone]`. Receiver indices must be verified, not guessed. Rankings and
uncertainty stay separate per HATS/microphone; group CSVs are comparison views.

## Repository State

The completed SOBRAC implementation, measurements and reports are preserved on
the `legacy-sobrac` branch. They are deliberately absent from the active JAES
branch, including the former IMU/BLE experiments, measured room-response
campaign, LibriSpeech subset, scripts, Python package and tests.

The JAES integration pipeline is implemented in `src/aar_benchmark`. Its
stages are:

```text
EARS speech manifest
  -> MMHR-HRIR scene synthesis
  -> common separator input
  -> oracle or real separator output
  -> monophonic AAR gain per source
  -> direct-scene-plus-reinforcement output
  -> common metrics and statistical analysis
```

CEC2 and the former LibriSpeech subset are not inputs to this branch. The local
pilot uses clean EARS speech and MMHR-HRIR spatial responses. CEC2 must not be
reintroduced until its role and provenance are reviewed in a separate change.

## Local Pilot

Python 3.11--3.13 is supported. Install once:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

On Windows, create the environment with `py -3.11 -m venv .venv` and activate
it with `.venv\Scripts\Activate.ps1`. All benchmark commands below are otherwise
the same on macOS, Linux and Windows.

For a Windows analysis server, install the runtime without the test-only tools:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
.\.venv\Scripts\Activate.ps1
```

The setup installs the benchmark dependencies first and then installs
`pyclarity==0.9.0` without its unrelated optional runtime stack. The benchmark
imports only `clarity.evaluator.mbstoi`, which depends on NumPy, SciPy and
PyYAML already installed by the project. A normal dependency-resolved
`pyclarity` installation also pulls `pyflac`; on Windows, pip may try to compile
that package with Microsoft Visual C++ even though FLAC I/O is not used here.
The setup script avoids that unnecessary build and verifies the MBSTOI import.
The current analyses run MBSTOI on the CPU; a GPU is not required for the
oracle campaign.

## Complete Campaign Command

The `campaign` command runs or resumes all currently integrated stages:

1. Phase A scene preparation and controlled oracles;
2. analytical and rendered-speech sigma validation;
3. spatial operating-envelope analysis;
4. resumable control-path and separator-SDR coarse-to-fine analyses;
5. resumable HASPI analysis over its prespecified hearing-loss subgrid;
6. Phase B evaluation of every supplied real-separator output directory;
7. figures and consolidated reports.

On the Windows server, the complete pilot without real-separator estimates is
started with one PowerShell command:

```powershell
python -m aar_benchmark campaign `
  --config configs/pilot.yaml `
  --run-id jaes_pilot_001 `
  --workers 8 `
  --log-file outputs\logs\jaes_pilot_001.log
```

When the configured data are absent, the command asks whether to download the
six-speaker smoke bundle, download the full EARS/MMHR-HRIR bundle, or use
existing custom paths. If the configured paths already work, no question is
asked. After the choice, the same command executes every enabled oracle,
sigma, MBSTOI, HASPI, report and figure stage. It is resumable and safe to run
again with the same `run-id`.

For the full database, use the same command with `--data full` and a definitive
configuration selecting all required HATS. For a non-interactive server with
data already stored on another drive, supply the paths explicitly:

```powershell
python -m aar_benchmark campaign `
  --config configs/pilot.yaml `
  --run-id jaes_pilot_001 `
  --data custom `
  --ears-root F:\EARS `
  --mmhr-root F:\MMHR-HRIR `
  --workers 8 `
  --log-file outputs\logs\jaes_pilot_001.log
```

`--mmhr-root` accepts either the directory containing the SOFA files or the
primary SOFA file itself. Every HATS path in the configuration is redirected
by filename to that directory. The versioned YAML is not modified.

Real separators can be added later to the same run:

```powershell
python -m aar_benchmark campaign `
  --config configs/pilot.yaml `
  --run-id jaes_pilot_001 `
  --data custom `
  --ears-root F:\EARS `
  --mmhr-root F:\MMHR-HRIR `
  --workers 8 `
  --separator STAT=D:\aar_estimates\statistical `
  --separator NN=D:\aar_estimates\neural `
  --log-file outputs\logs\jaes_pilot_001.log
```

Each separator directory must contain one subdirectory per prepared `scene_id`,
with `estimate_A.wav`, `estimate_B.wav` and `result.json` following the Phase B
contract described below. Until those estimates are available, omit both
`--separator` arguments. The command will finish Phase A; rerunning the same
command later with the separator arguments reuses the prepared scenes and all
pair/HATS checkpoints, then executes only the missing Phase B evaluations.

`--data smoke` downloads the six-speaker local subset and KEMAR. `--data full`
downloads the complete EARS/MMHR bundle, but note that the
scientific scope is still defined by the selected YAML file. A definitive
multi-HATS campaign therefore needs its final configuration file rather than
only changing the download option.

`--workers 0` selects up to eight workers automatically. An explicit value,
such as `--workers 8`, makes the server allocation reproducible. The console
shows MBSTOI progress, while `--log-file` preserves stage starts, completed
checkpoints and failures. Repeating the command is resumable. `--restart` is
the only option that deletes and rebuilds the run directory.

The ready-to-run `configs/pilot.yaml` uses the ignored local `datasets/` and
`outputs/` directories, so no path editing or configuration copy is required
when commands are run from the repository. The pilot needs only six speakers
and the configured short MMHR-HRIR SOFA file
(`KEMAR_s.sofa` by default). Download them without locating files manually:

```powershell
python -m aar_benchmark data-download-smoke --config configs/pilot.yaml
```

For the complete local corpus bundle:

```powershell
python -m aar_benchmark data-download-full --config configs/pilot.yaml
```

The full command downloads all 107 official EARS speaker archives and the
short `KEMAR`, `HEAD acoustics`, `DADEC` and `B&K with hearing-aid microphones`
SOFA files from MMHR-HRIR. It intentionally uses the short impulse responses
selected for efficient scene synthesis, rather than also downloading the much
larger 100 ms MMHR variants.

Downloads are resumable and existing speakers/files are skipped unless
`--overwrite` is provided. EARS comes from the official
`facebookresearch/ears_dataset` GitHub releases; MMHR-HRIR comes from Zenodo
record 3767044.

`campaign` performs the same check automatically. In an interactive terminal,
missing or incomplete data produce the smoke/full/custom prompt described
above. In a non-interactive server job, paths must be valid or supplied with
`--ears-root` and `--mmhr-root`; the command fails before processing instead of
waiting indefinitely for input. The lower-level `doctor`, `prepare` and
`run-oracles` commands retain their simpler download prompt for debugging and
manual use.

The generated run contains deterministic, speaker-disjoint manifests,
rendered binaural source images, mixtures, a spatial operating-envelope table
and the controlled `UNPROC`, `ORACLE0`, `ORACLE-T`, `ORACLE-L` and
`ORACLE-TL` conditions.

The spatial operating-envelope analysis uses head forward as the angular
reference and selects the closer source as the target. When both sources have
the same absolute angle, both target assignments are evaluated with equal
weight. This rule is explicit and does not depend on BMI270 or application
sign conventions. The separate `spatial.geometries_deg` and
`attention.head_yaw_mode` settings define the small common scenes delivered to
real separator adaptors.

The `--overwrite` option deliberately replaces a complete generated run. It is
never implied.

### JAES manuscript campaign (KEMAR) and paper figures

`configs/jaes_kemar.yaml` is identical to `configs/pilot.yaml` for every pilot
stage (KEMAR only, same dyads, styles and grids) and adds the HASPI
estimate-delay stage and four runs of the sigma-robustness engine:
`sigma_robustness` (absolute sigma grid x tau in {0, 5, 10} ms, Fig. 2),
`impairment_surface` (full tau x leakage grid at every separation, Figs. 5 and
6) and `gain_sweep` (gain ceiling G x tau x leakage, Fig. 8); an optional `delay_surface` block (tau
only) is also supported. The pilot tables can therefore be reused and only the
new stages computed (about 9.4 h on 8 workers at the Mac throughput, HASPI tau
about 3.9 h of it):

```bash
python -m aar_benchmark sigma-robustness --config configs/jaes_kemar.yaml --run-dir outputs/jaes_kemar_local_001 --workers 8
python -m aar_benchmark sigma-robustness --config configs/jaes_kemar.yaml --study impairment_surface --run-dir outputs/jaes_kemar_local_001/impairment_surface --workers 8
python -m aar_benchmark sigma-robustness --config configs/jaes_kemar.yaml --study gain_sweep --run-dir outputs/jaes_kemar_local_001/gain_sweep --workers 8
python -m aar_benchmark haspi-requirements --config configs/jaes_kemar.yaml --run-dir outputs/jaes_kemar_local_001 --stage estimate_delay --workers 8
python -m aar_benchmark paper-figures --run-dir outputs/pilot_001 --sigma-run outputs/jaes_kemar_local_001 --surface-run outputs/jaes_kemar_local_001/impairment_surface --haspi-run outputs/jaes_kemar_local_001 --gain-run outputs/jaes_kemar_local_001/gain_sweep --output outputs/jaes_kemar_local_001/paper_figures
```

`campaign --config configs/jaes_kemar.yaml` runs everything from scratch (the
engine studies go to `<run>/impairment_surface`, `<run>/delay_surface` and
`<run>/gain_sweep`).
`paper-figures` writes the manuscript set (`fig01`-`fig08`) and a
`supplementary/` folder from existing tables, for one primary HRIR
(`--hrir`, default `KEMAR:ears`). Conventions: every comparison is a signed
difference (condition minus reference) against UNPROC, ORACLE0 (ideal
separation, tau = 0) or instantaneous control; tau is the source-estimate delay
and is never confused with the control (head-tracking) delay; bands are over
dyads after averaging styles within each dyad.

### Multi-HATS server campaign (no real separators)

`configs/server_multihats.yaml` runs the same campaign over KEMAR, HEAD
acoustics, DADEC, B&K ears (`cross_hats_intra`) and B&K ears versus the B&K
front BTE pair (`hbk_microphone`), with separations every 20 degrees, a reduced
HASPI (Bisgaard N4 and S2 at 60 and 180 degrees), the sigma-robustness study and
the gain-ceiling sweep (`<run>/gain_sweep`). `campaign` first runs
`hrir-preflight` (receiver map, lateralization, direction grid and comparison
groups) and refuses to start if it fails. The smoke download also fetches every
SOFA referenced by the configuration. On the Windows server (set `--workers` to
the number of physical cores; it applies to every stage):

```powershell
python -m aar_benchmark data-download-smoke --config configs/server_multihats.yaml
python -m aar_benchmark hrir-preflight --config configs/server_multihats.yaml
python -m aar_benchmark campaign `
  --config configs/server_multihats.yaml `
  --run-id jaes_multihats_002 `
  --workers 8 `
  --log-file outputs\logs\jaes_multihats_002.log
python -m aar_benchmark robustness-report `
  --sigma-run outputs\jaes_multihats_002 `
  --gain-run outputs\jaes_multihats_002\gain_sweep `
  --output outputs\jaes_multihats_002\robustness_figures
```

Planning estimate at the throughput measured on an 8-core Mac (about 3.6
MBSTOI calls/s/core for 2 s and 1.8 for 4 s signals; HASPI from the KEMAR
pilot): sigma validation plus control/leakage about 5 h, sigma robustness
about 2.8 h (146k MBSTOI calls), gain sweep about 2.4 h (122k calls) and the
reduced HASPI about 1.3 h per HATS (6.5 h), i.e. about 17 h on 8 workers. Time
scales roughly inversely with the worker count. Measure the first stage on the
server before relying on it.

### Sigma robustness, gain-ceiling sweep and report

`sigma-robustness` evaluates the estimate-delay x leakage x sigma-multiplier
grid at the frozen gain ceiling; with `--study gain_sweep` it runs the
`gain_sweep` block instead (analytical sigma, ceilings `maximum_gains_db`, and
optionally the reinforcement-only oracle without the direct path). MBSTOI always
uses the clean target on the direct-path clock as reference. Tasks are split
per dyad, HATS and separation and checkpointed. `robustness-report` turns one or
two such runs into figures and tables; with several HATS every figure shows the
mean across HATS and the between-HATS SD separately:

```bash
python -m aar_benchmark sigma-robustness --config configs/sigma_robustness_local.yaml \
  --run-dir outputs/sigma_robustness_local_v1 --workers 8
python -m aar_benchmark sigma-robustness --config configs/gain_sweep_local.yaml \
  --study gain_sweep --run-dir outputs/gain_sweep_local_v1 --workers 8
python -m aar_benchmark robustness-report --sigma-run outputs/sigma_robustness_local_v1 \
  --gain-run outputs/gain_sweep_local_v1 --output outputs/robustness_figures
```

## Phase A: Spatial Envelope And Controlled Oracles

This phase is independent of every real separator and has three analyses.

### Experiment I. Geometry-dependent attention width

The first experiment tests whether the useful Gaussian width depends on source
separation. The intended source is placed at 0 degrees and the interferer is
evaluated at both `-separation` and `+separation`. Mirroring removes a
left/right bias that would otherwise allow TIR to improve merely by turning
away from an interferer located on one side.

For every separation and sigma, head error is swept over
`[-separation/2, +separation/2]`. This is the common angular region in which
the intended source remains closer than either mirrored interferer. The
balanced controller score has the closed form

```text
r = sigma / separation
J(r) / maximum_gain_db = r sqrt(pi/2)
  * [3 erf(1/(2 sqrt(2) r)) - erf(3/(2 sqrt(2) r))].
```

For separations through 120 degrees, it is maximized at `r=0.399820...`,
defining the rounded policy `sigma=0.4 * separation`. Above 120 degrees,
circular wrapping changes the interferer integral; the implementation uses its
exact error-function form and obtains a progressively smaller ratio. The
sampled trapezoidal result is retained as `angular_mean_delta_tir_db` to verify
both regimes.

This score captures the proposed tradeoff: a narrow sigma has strong on-axis
selectivity but little tolerance to head error, whereas a broad sigma retains
target gain over a wider angle but increasingly reinforces the interferer.
The aligned benefit, boundary target gain and minimum benefit are retained as
separate diagnostics. The first result panel presents this analytical
objective; the second checks whether the policy retains the MBSTOI benefit of
the best tested sigma after binaural speech rendering.

The presentation figure uses a physical scene with the target at
`-separation/2`, the interferer at `+separation/2` and head orientation swept
from -90 to +90 degrees. Source positions are marked directly in every panel.
This visualization is deterministic and contains no corpus average.

Outputs are `metrics/sigma_physical_envelope.csv`,
`metrics/sigma_operating_envelope.csv`,
`metrics/sigma_policy_by_separation.csv` and
`sigma_experiment_summary.json`. A compact table is written to
`sigma_experiment_results.md`.

The pilot now adds a rendered-speech validation stage. It deterministically
selects three fixed speaker dyads and repeats each dyad in the seven lexical
EARS production styles used by the pilot: `regular`, `loud`, `whisper`, `slow`,
`fast`, `lowpitch` and `highpitch`. This produces three independent dyad units
and 21 within-dyad style conditions. Nonverbal, vegetative and melodic
recordings are excluded because they do not provide a meaningful
speech-intelligibility reference. With integer complete control cycles this
selection additionally requires at least 12 s of natural speech in every
requested style, which the locally downloaded subset does not provide for all
seven styles. The checked-in pilot therefore cannot run on that subset; use
`configs/validation.yaml` locally and the full corpus for the pilot.

The controller stage covers separations from 10 to 180 degrees in 10-degree
steps and sigma from 2 to 90 degrees in 2-degree steps. At 180 degrees, the two
mirrored interferer placements coincide and are evaluated once. The MBSTOI
stage uses a coarse-to-fine search: it first tests a
4-degree sigma grid, always including the geometric candidate and grid
endpoints, and then evaluates the missing 2-degree candidates
within 4 degrees of the coarse winner. Head orientation spans
`[-separation/2, +separation/2]` in 4-degree steps, with the center and both
endpoints always retained. The target is at zero degrees and the interferer is
evaluated on both sides. Each perfect, zero-delay source-object output is
compared with the clean binaural target using the official pyClarity MBSTOI
implementation.

The two interferer sides are first averaged at each head angle. MBSTOI is then
integrated over head angle with the trapezoidal rule and normalized by angular
width, producing one angular-mean score per speaker dyad, separation, sigma and
HATS configuration. Only then are pairs aggregated. A deterministic bootstrap
over dyads supplies the 95% confidence interval; styles, angles and sides are never
treated as independent observations.

The MBSTOI stage produces
`metrics/sigma_intelligibility_trials.csv`,
`metrics/sigma_intelligibility_pair_scores.csv`,
`metrics/sigma_intelligibility_ranking.csv`,
`metrics/sigma_intelligibility_convergence.csv`,
`sigma_intelligibility_summary.json` and
`sigma_intelligibility_results.md`. Noninferiority uses the upper 95% bound of
paired dyad loss relative to the empirical winner, with a configurable 0.01
margin. Practical equivalence additionally requires the lower bound to exceed
-0.01. Neither test uses overlap of marginal confidence intervals. Development
comparisons against a winner selected on the same data are not confirmatory
held-out evidence. This is predicted binaural intelligibility, not a listening test. Temporal
misalignment remains a separate experiment.

The reduced search is audited automatically at 60 degrees using the same three
dyads and all configured within-dyad styles, every sigma in 2-degree steps and
a 2-degree head-angle grid. The audit reports the exhaustive and adaptive winners and the
MBSTOI loss caused by the adaptive choice. It passes when that loss is no more
than 0.005 for every configured HATS. Failure stops the analysis. The additional
`validate-local` command audits several prespecified sentinel separations;
efficiency gains must be measured rather than assumed to be 60%.

The complete MBSTOI grid is intentionally a server-scale analysis. It can be
run or resumed independently after the geometric sigma files have been
created:

```bash
python -m aar_benchmark sigma-intelligibility \
  --config configs/pilot.yaml \
  --run-dir outputs/<run-id>
```

One atomic table checkpoint is written after every completed speech pair and HATS
configuration under `checkpoints/sigma_intelligibility/`. Repeating the command
with the same configuration loads those checkpoints; changing any material
analysis setting produces a different checkpoint fingerprint. Content-addressed
scalar metric checkpoints also preserve completed cells inside interrupted tasks.

In an interactive terminal, the coarse, refinement and convergence stages each
display a weighted progress bar based on completed MBSTOI calls. It advances
after each head-angle/interferer-side cell rather than waiting for an entire
speech pair to finish. Cached pairs are included in the initial percentage.

### Experiment II. Spatial operating envelope

The second analysis crosses source position, source separation, attention
width, HATS and microphone configuration. For every geometry it records:

- the source positions and selected MMHR-HRIR directions;
- the Gaussian gain assigned to each source;
- controller selectivity `delta_tir_db`;
- input and output TIR for the left ear, right ear and binaural energy sum;
- better-ear and worse-ear output TIR.

The operational HATS/microphone comparison uses the frozen analytical circular
policy. Empirical MBSTOI winners are validation references only. The older
spatial-envelope grid is a mechanistic diagnostic, not the factorial separator
interchange manifest.

`delta_tir_db` is the difference between the target and interferer gains. With
perfect scalar source objects it depends on geometry and sigma, but not on the
HRIR. This is a property of the controller, not a missing acoustic effect.
HATS and microphone effects appear in input TIR, absolute output TIR,
ear-specific results and, later, in real-separator performance.

The ready pilot samples scene centers from -60 to +60 degrees in 10-degree
steps, source separations from 10 to 180 degrees and sigma values from 2 to 90
degrees in 2-degree steps. It currently uses KEMAR ear channels so it can run
after the small download. The full study adds independent
`hrir_configurations` entries
for the other MMHR-HRIR HATS and the B&K behind-the-ear channels after their
receiver indices have been verified from the SOFA metadata.

### Experiment III. Delay and leakage tolerance

The third analysis evaluates controlled, interpretable separator impairments:

- `UNPROC`: direct acoustic scene without reinforcement;
- `ORACLE0`: perfect source images, zero delay and no leakage;
- `ORACLE-T`: perfect source images with controlled source-estimate delay;
- `ORACLE-L`: zero-delay estimates with controlled cross-source leakage;
- `ORACLE-TL`: controlled delay and leakage together.

Run the complete Phase A smoke test with one command:

```bash
python -m aar_benchmark run-oracles --config configs/pilot.yaml --run-id pilot_001
```

If the corpora are absent, this command offers to download the smoke or full
bundle before continuing. Repeating the same run intentionally requires
`--overwrite`.

The ready pilot crosses source-estimate delays from 0 to 50 ms in 5 ms steps
with a dense leakage grid from ideal separation through 0 dB nominal
cross-source leakage SDR.
This range concentrates resolution around the latency region that can inform a
real separator requirement. The finite leakage settings use 2.5 or 5 dB
spacing, with more resolution in the range where degradation is expected.
Both grids remain configurable in YAML.

The primary outcome for this surface is MBSTOI loss relative to `ORACLE0`.
Both the ideal and degraded outputs are scored against the same clean binaural
target image:

```text
MBSTOI_loss = MBSTOI(target, ORACLE0) - MBSTOI(target, output)
```

Projected waveform TIR is retained only as a diagnostic because projection
onto undelayed references misclassifies delayed target energy as an
unmodelled residual. Component selectivity remains suitable for zero-delay
leakage analysis.

The diagnostic projection fits `y = c_A x_A + c_B x_B + r` and calculates TIR
only from `c_A x_A` and `c_B x_B`. A delayed source image is not a scalar
multiple of its undelayed reference, so its energy moves into the excluded
residual `r`. Projected TIR therefore cannot be used to infer delay tolerance.
With the configured 10 dB target gain, the reinforcement term has amplitude
`g_A - 1 = 2.162`; MBSTOI captures the intelligibility consequence of adding
this strong delayed copy to the live scene.

Oracle conditions can be regenerated after changing only their delay/leakage
grid without deleting scenes, MBSTOI results or checkpoints:

```bash
python -m aar_benchmark oracles-evaluate \
  --config configs/pilot.yaml \
  --run-dir outputs/pilot_001
```

### System requirements: control path and nominal cross-source leakage

The paper-facing requirement analysis is run separately from the diagnostic
source-estimate-delay oracle grid:

```bash
python -m aar_benchmark system-requirements \
  --config configs/pilot.yaml \
  --run-dir outputs/pilot_001 \
  --stage coarse

python -m aar_benchmark system-requirements \
  --config configs/pilot.yaml \
  --run-dir outputs/pilot_001 \
  --stage fine

python -m aar_benchmark haspi-requirements \
  --config configs/pilot.yaml \
  --run-dir outputs/pilot_001 \
  --stage all \
  --workers 8 \
  --log-file outputs/logs/pilot_001_haspi.log

python -m aar_benchmark figures \
  --run-dir outputs/pilot_001 \
  --formats png pdf \
  --overwrite
```

The first analysis delays only the orientation used by the Gaussian
controller. The binaural source images follow the actual head trajectory, the
source estimates remain perfectly separated and time aligned, and sigma uses
the frozen circular analytical policy. This equals approximately
`0.4 * source separation` through 120 degrees and includes the wrapped-angle
correction above it. A repeated constant-speed triangular sweep
spans `[-separation/2, +separation/2]`. For each condition,

```text
control_loss = MBSTOI(clean target, instantaneous-control output)
             - MBSTOI(clean target, delayed-control output)
```

is reported together with component-energy TIR loss. Projected waveform TIR
is not used because time-varying gains cannot be represented exactly by one
scalar projection coefficient.

The second analysis fixes control delay and source-estimate delay at zero,
aligns the head with the target, and varies only symmetric cross-source
leakage. The same sigma policy is frozen before this analysis. It reports both

```text
separator loss = MBSTOI(clean target, ideal-separator output)
               - MBSTOI(clean target, finite-SDR output)

system benefit = MBSTOI(clean target, finite-SDR output)
               - MBSTOI(clean target, unprocessed scene).
```

Interferers are rendered on both sides and styles are averaged within each
fixed speaker dyad before uncertainty is estimated across dyads. Separate results are
retained for every HATS/microphone configuration. Pair/HATS checkpoints allow
the MBSTOI run to resume after interruption.

The HASPI command is a separate resumable pass over the same pairs, geometry,
sigma policy, control conditions and the separator-SDR values retained by the
coarse/fine analysis. It uses the clean rendered target as the intrusive
reference and evaluates `UNPROC`, `ORACLE0` and impaired oracle outputs. The
ears are scored independently with symmetric Bisgaard audiograms. No CAMFIT,
NAL-R, WDRC, openMHA processing or other hearing-aid fitting is applied. The
pooled clean-target binaural RMS is mapped to the configured presentation
level, and that calibration is held fixed across every condition derived from
the scene.

The checked-in pilot prespecifies a smaller HASPI grid to keep the auditory
model tractable: source separations 30, 60, 90, 120 and 180 degrees; control
delays 0, 20 and 40 ms; and nominal leakage SDR values ideal, 20, 10, 5 and 0 dB.
This subset is configured in YAML rather than selected after inspecting HASPI
results.

The checked-in `pilot.yaml` uses three fixed speaker dyads repeated across the
seven EARS speech styles used by sigma validation. Styles are averaged within
dyad, leaving three independent pilot units. This `reuse_sigma_validation` mode
is necessary for the reduced corpus because six speakers cannot supply both
three validation dyads and disjoint training/test partitions. A full EARS
campaign should change `pair_selection_mode` to `speaker_disjoint` and freeze
the partitions with `freeze-manifests`. The selected files and speaker
identities are recorded in `metrics/system_requirements_pairs.csv`.

**Local corpus limit (measured on 2026-12-07).** The downloaded subset has six
speakers and 72 `regular` files, but only two speakers (`p002`, `p103`) have at
least 12 s of natural `fast` speech (maximum 14.28 s) and five have at least
12 s of `highpitch`. Since `complete_cycles: true` with a 180-degree separation
at 30 deg/s requires 12 s in every requested style, `select_ears_style_pairs`
raises `EARS subset needs 6 speakers ... found 2` for `configs/pilot.yaml`.
This is an intentional fail-closed check, not a numerical bug: the pilot
requires the full EARS corpus, or a versioned subset configuration with fewer
styles and dyads that is reported as such. Any run on six speakers remains a
local pilot and its bootstrap interval is not the definitive population
uncertainty.

The `coarse` stage evaluates ideal separation and the configured sparse SDR
grid. It already writes a complete preliminary surface. For each source
separation, the `fine` stage finds the adjacent coarse points with the largest
mean MBSTOI-loss slope and evaluates only the configured SDR values inside that
interval. The selected intervals are recorded in
`metrics/separator_sdr_refinement.json`. Existing pair/HATS checkpoints are
loaded rather than recalculated. `--stage all` performs both stages in sequence.

`workers: 0` selects the same automatic policy used by sigma validation: up to
eight pair/HATS workers, bounded by the available CPUs and pending tasks. A
positive value fixes the worker count explicitly. The terminal progress bar
counts MBSTOI evaluations, while completion messages identify the checkpoint
written by each worker. Each worker loads its own HRIR database, so a smaller
explicit value may be preferable on a memory-limited machine. Each process now
reuses a bounded HRIR/render cache; the database need not be reopened for every
task. BLAS/Numba thread defaults are restricted for newly spawned workers unless
explicitly configured in the environment.

Outputs are:

```text
metrics/control_path_trials.csv
metrics/control_path_pair_scores.csv
metrics/control_path_summary.csv
metrics/separator_sdr_trials.csv
metrics/separator_sdr_pair_scores.csv
metrics/separator_sdr_summary.csv
metrics/system_requirements_pairs.csv
figures/control_path_mbstoi_<hats-microphone>.{png,pdf}
figures/separator_sdr_mbstoi_<hats-microphone>.{png,pdf}
figures/haspi_separator_benefit_<hats-microphone>.{png,pdf}
figures/haspi_control_delay_<hats-microphone>.{png,pdf}
system_requirements_summary.json
system_requirements_results.md
```

Phase A produces:

```text
outputs/pilot_001/
  scenes/<scene-id>/
    source_A.wav
    source_B.wav
    mixture.wav
    scene.json
  metrics/
    sigma_operating_envelope.csv
    sigma_policy_by_separation.csv
    sigma_intelligibility_trials.csv
    sigma_intelligibility_pair_scores.csv
    sigma_intelligibility_ranking.csv
    spatial_envelope_metrics.csv
    spatial_leakage_metrics.csv
    oracle_separator_metrics.csv
    oracle_system_metrics.csv
    oracle_comparison.csv
  spatial_envelope_summary.json
  sigma_experiment_summary.json
  sigma_intelligibility_summary.json
  spatial_scene_manifest.csv
  oracle_summary.json
```

`spatial_scene_manifest.csv` is the legacy head-forward spatial diagnostic.
**`factorial_scene_manifest.csv`** is the target-centred separator interchange
grid over the configured system-test dyads/styles, source separations, mirrored
sides and HATS/microphones. Create and materialize bounded batches:

```bash
python -m aar_benchmark factorial-manifest --config configs/pilot.yaml --run-dir outputs/<run>
python -m aar_benchmark materialize-batch --config configs/pilot.yaml --run-dir outputs/<run> --offset 0 --size 16
python -m aar_benchmark run-adapter --batch-dir outputs/<run>/batches/batch_000000_0016 \
  --spec configs/<brian-adapter>.json --estimates-dir outputs/<estimates>/batch_000000_0016
python -m aar_benchmark run-separator --config configs/pilot.yaml \
  --run-dir outputs/<run>/batches/batch_000000_0016 --separator PROC-X \
  --estimates-dir outputs/<estimates>/batch_000000_0016
```

Repeat offsets without overlaps, then `collect-batches --run-dir outputs/<run>
--separator PROC-X`. Collection rejects missing or duplicate scenes. The
initial `scenes/` directory remains an adaptor smoke test, never a complete
factorial experiment. No upstream model/adaptor is invented by the parent.

Controlled oracle audio is evaluated in memory and is not duplicated on disk
for every delay/leakage cell. The clean rendered scenes are retained, while
the complete condition grid is preserved in the metric tables.

The oracle evaluations are deliberately split into two levels:

1. **Estimate diagnostics**, after removing the known artificial delay over the
   valid overlap: SI-SDR for A and B, target retention and cross-source leakage.
2. **Complete AAR output**, without delay compensation: TIR improvement over
   `UNPROC`, TIR loss relative to `ORACLE0`, effective-gain errors, and output
   SNR/SI-SDR relative to the `ORACLE0` waveform.

The current pilot reports MBSTOI for normal hearing and HASPI for the configured
Bisgaard audiograms. Both are model predictions; listening-test evidence and
final inferential statistics remain outside this software-validation run.

## Phase B: Real Separators

Phase B reuses the exact scenes and `ORACLE0` outputs created by Phase A. Brian
must adapt each separator to read every `scenes/<scene-id>/mixture.wav` and
write the contract below. Training and inference remain in the separator
repository; the common AAR equation and evaluation remain here.

## Separator Contract

Each separator receives the same `mixture.wav` from every generated scene and
returns this structure outside the Git repository:

```text
<estimates-root>/
  test_0001/
    estimate_A.wav
    estimate_B.wav
    result.json
```

Both WAV files must be stereo, use the benchmark sample rate and represent
independent binaural estimates of sources A and B. `estimate_B.wav` must not be
constructed as `mixture - estimate_A`. The metadata contract is:

```json
{
  "sample_rate_hz": 44100,
  "delay_samples": 882,
  "model_revision": "git-or-model-identifier",
  "output_kind": "independent_binaural_source_estimates"
}
```

Factorial outputs additionally carry `mixture_sha256` (written by `run-adapter`).
Optional `delay_measurement: {"status": "measured", "method": "..."}` and
`runtime: {"rtf": 0.5, "scope": "steady_state_inference"}` must describe actual
measurements. Missing measurements remain explicitly unknown/declaration-only.
The adapter launcher measures process wall time including startup; this is not
algorithmic latency or per-hop real-time performance.

The adapter spec is a JSON command array, executed without a shell:

```json
{
  "command": ["python", "/path/to/brian_adapter.py",
              "--scene-dir", "{scene_dir}", "--output-dir", "{output_dir}"],
  "scene_timeout_s": 600
}
```

SI-SDR, target retention, leakage, unexplained projected energy and broadband
ITD/ILD error are common diagnostics. Residual energy is not a causal
decomposition of model-specific artifacts. ITD is whole-utterance GCC-PHAT
within ±1 ms; ILD is broadband energy ratio. These are not localization tests.

After one separator has produced all estimates, run its complete evaluation:

```bash
python -m aar_benchmark run-separator \
  --config configs/pilot.yaml \
  --run-dir outputs/pilot_001 \
  --separator PROC-X \
  --estimates-dir /path/to/proc-x-estimates
```

Two comparisons are intentionally kept separate:

- separator diagnostics remove the declared fixed delay over the valid overlap
  and compare each estimate with its clean source image;
- system metrics preserve the actual delay, form the complete
  direct-scene-plus-reinforcement output and compare it with `ORACLE0`.

This distinction prevents a separator with good aligned SI-SDR but excessive
latency from appearing equivalent to the ideal AAR system.

Repeat `run-separator` for every adapted real method. The command updates the
shared comparison after each successful method. Regenerate it explicitly at
any time with:

```bash
python -m aar_benchmark report --run-dir outputs/pilot_001
```

This writes `metrics/separator_comparison.csv` with mean and standard deviation
by separator and split, including clean-image diagnostics, TIR improvement over
the unprocessed scene and final-output loss relative to `ORACLE0`.

The full execution order is therefore:

```text
run-oracles
  -> inspect oracle_comparison.csv
  -> run each separator in its own repository/adaptor
  -> run-separator once per method
  -> report
  -> inspect separator_comparison.csv and summary.json
```

## Figures

Generate every figure supported by the results currently present in a run:

```bash
python -m aar_benchmark figures --run-dir outputs/pilot_001
```

The default output formats are PNG for rapid inspection and PDF for the
manuscript. SVG is also available:

```bash
python -m aar_benchmark figures \
  --run-dir outputs/pilot_001 \
  --formats png pdf svg \
  --overwrite
```

The command adapts to both pipeline phases:

- after `run-oracles`, it creates `spatial_sigma_envelope`,
  `sigma_policy_by_separation`, `spatial_hats_microphones`,
  `oracle_tolerance_curves` and `oracle_tolerance_heatmap`;
- after one or more `run-separator` calls, it additionally creates
  `separator_system_comparison` and `separator_diagnostics`.
- after `haspi-requirements`, it creates a six-audiogram separator-benefit
  figure and a spatial-mean control-delay figure for every available
  HATS/microphone configuration. Confidence intervals are estimated across
  speech pairs; audiograms remain separate conditions rather than repetitions.

The legacy analytical spatial diagnostic uses scene-center position on the
horizontal axis. The paper-facing sigma, leakage, MBSTOI and HASPI analyses are
target centered: the intended source is fixed at zero degrees and the
interferer is evaluated at both sides of each source separation. The same code
expands to every configured HATS, microphone pair and real separator. Figures are written under
`<run-dir>/figures/` and are protected against accidental replacement unless
`--overwrite` is used.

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
