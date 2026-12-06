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
selects three speaker-disjoint dyads and repeats each dyad in the seven lexical
EARS production styles available in the smoke subset: `regular`, `loud`,
`whisper`, `slow`, `fast`, `lowpitch` and `highpitch`. This produces three
independent dyad units and 21 within-dyad style conditions. Nonverbal,
vegetative and melodic recordings are
excluded because they do not provide a meaningful speech-intelligibility
reference.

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
`sigma_intelligibility_results.md`. A sigma is marked practically equivalent
to the best candidate in the configured grid when its mean MBSTOI is within
the configurable 0.01 margin and its confidence interval overlaps that of the
winner. This is predicted binaural intelligibility, not a human listening test. Temporal
misalignment remains a separate experiment.

The reduced search is audited automatically at 60 degrees using the same three
dyads and all configured within-dyad styles, every sigma in 2-degree steps and
a 2-degree head-angle grid. The audit reports the exhaustive and adaptive winners and the
MBSTOI loss caused by the adaptive choice. It passes when that loss is no more
than 0.005. This preserves the pair count used in the principal analysis while
reducing redundant parameter evaluations by about 60%.

The complete MBSTOI grid is intentionally a server-scale analysis. It can be
run or resumed independently after the geometric sigma files have been
created:

```bash
python -m aar_benchmark sigma-intelligibility \
  --config configs/pilot.yaml \
  --run-dir outputs/<run-id>
```

One atomic checkpoint is written after every completed speech pair and HATS
configuration under `checkpoints/sigma_intelligibility/`. Repeating the command
with the same configuration loads those checkpoints; changing any material
analysis setting produces a different checkpoint fingerprint.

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

The HATS/microphone comparison is conditioned on the MBSTOI-selected sigma for
each source separation. Runs without the MBSTOI validation fall back to the
geometry-selected policy. No fixed 30-degree slice is used.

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
dyad, leaving three independent pilot units. This `reuse_sigma_validation` mode is necessary for the local
subset because it has no second speaker-disjoint set spanning every style. A
full EARS campaign should change `pair_selection_mode` to `speaker_disjoint`.
The selected files and speaker identities are recorded in
`metrics/system_requirements_pairs.csv`.

In the currently downloaded subset, the 21 style-conditioned observations come
from six speakers arranged as three fixed dyads. Reports therefore label this
configuration as a local pilot; its bootstrap interval is not the definitive
population uncertainty.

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
explicit value may be preferable on a memory-limited machine.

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

`spatial_scene_manifest.csv` is the deterministic factorial scene definition
that real-separator evaluation must follow. The current materialized `scenes/`
set is intentionally a small adaptor smoke test; a batched materializer is the
remaining integration step before running real separators over the complete
factorial manifest. Controlled oracle audio is evaluated in memory and is not duplicated on disk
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
