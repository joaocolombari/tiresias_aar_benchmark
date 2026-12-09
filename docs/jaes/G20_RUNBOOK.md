# G = 20 dB campaign (figs. 2, 5, 6, 7, 8) — runbook

Decided 2026-12-08: the fixed reinforcement ceiling of figs. 2, 5, 6, 7 and 8 is
G = 20 dB (was 10 dB). The 10 dB run `outputs/jaes_kemar_local_001` is kept for
comparison; the 20 dB campaign writes to a new run directory.

## What changed in the code

* `configs/jaes_kemar_g20.yaml`: `attention.maximum_gain_db: 20`; the Fig. 2
  sigma grid spans the full tau grid (0–50 ms) so that sigma*(separation, tau)
  exists for every Fig. 5 column; `impairment_surface` evaluates on
  speaker-disjoint test dyads. `configs/jaes_kemar_g20_smoke.yaml` is a
  one-dyad, coarse-grid smoke version (not for the manuscript).
* `sigma-robustness --sigma-star-run <run>`: selects
  sigma*(separation, tau) = argmax over the absolute sigma grid of the
  angular-mean ΔMBSTOI vs UNPROC (ideal separation, direct path, G of the config)
  in `<run>` (validation dyads), writes `metrics/sigma_star_selection.csv` and
  evaluates that width as an extra policy (`sigma_policy = sigma_star`). A
  winner at the grid minimum (σ = 2°) is flagged `at_grid_minimum`, and
  `no_reinforcement` (shown as "none" in Fig. 5) when its mean ΔMBSTOI vs UNPROC
  is also below the practical margin (0.01); at 10° separation σ = 2° can be a
  genuine optimum. Ranking/surface tables keep using the grid widths only.
  `--pair-selection-mode` overrides the dyad selection of the block.
* HASPI level control (`haspi_requirements.py`, `HASPI_LEVEL_CONTROL_VERSION = 1`,
  part of every HASPI checkpoint token): for each output y and unprocessed u,
  k = rms_pooled(u) / rms_pooled(y) (one scalar for both ears, ILD preserved),
  `output_level_gain_db = -20 log10 k`. Variant A = HASPI(target, k·y),
  variant B = HASPI(target, u/k), both with the scene's level1; raw is kept.
  New columns (`{agg}` ∈ left, right, mean, better, worse):
  `output_levelmatched_haspi_{agg}`, `haspi_levelmatched_gain_over_unprocessed_{agg}`,
  `unprocessed_amplified_haspi_{agg}`, `haspi_gain_over_amplified_unprocessed_{agg}`,
  `haspi_levelmatched_loss_vs_ideal_{agg}` and the same for ORACLE0
  (`ideal_levelmatched_haspi_{agg}`, `ideal_unprocessed_amplified_haspi_{agg}`, …,
  `ideal_level_gain_db`). The prespecified HASPI subgrid is unchanged.
* New HASPI stage `--stage gain_sweep`: the gain-sweep tau × leakage grid at the
  HASPI separations, frozen G, head toward the target, gain-sweep dyads.
  (`haspi_requirements.gain_sweep_gains_db` adds further ceilings.)
* `paper-figures --frozen-gain-db 20` (default 20): figs. 2/5/6/7 and the
  highlighted line of Fig. 8 use that G and fail loudly if it is absent.
  Fig. 7/7b: (a) raw, (b) A, (c) B ΔHASPI per Bisgaard profile ("Bisgaard
  audiogram profiles, no fitting"), (d) raw ΔHASPI vs ORACLE0. Fig. 8: second
  row HASPI per profile (raw solid, B dashed); A in
  `supplementary/figS_haspi_gain_ceiling_levelmatched`.
  To redraw the old 10 dB figures pass `--frozen-gain-db 10`.

## Windows run (PowerShell, repository root)

Data that must exist (paths are relative to `configs/`):
`datasets/EARS/<speaker>/sentences_*_regular.wav` (and the other styles for the
HASPI stages) and `datasets/MMHR-HRIR/KEMAR_s.sofa`. Speaker-disjoint test dyads
for Fig. 5 need EARS speakers beyond the six validation speakers; with only the
six local speakers add `--pair-selection-mode reuse_sigma_validation` to step 2
(Fig. 5 then states the limitation in its title).

```powershell
git fetch origin
git checkout codex/jaes-spatial-benchmark
git pull
.\.venv\Scripts\Activate.ps1
$R = "outputs/jaes_kemar_g20_001"
$C = "configs/jaes_kemar_g20.yaml"
$W = 16   # worker processes
# 1. Fig. 2 sigma grid (validation dyads, tau 0-50 ms)
python -m aar_benchmark sigma-robustness --config $C --run-dir $R --workers $W --log-file "$R/g20.log"
# 2. Figs. 5/6 impairment surface + sigma* policy (test dyads)
python -m aar_benchmark sigma-robustness --config $C --study impairment_surface --run-dir "$R/impairment_surface" --sigma-star-run $R --workers $W --log-file "$R/g20.log"
# 3. Fig. 8 MBSTOI gain sweep (reinforcement-only now at G = 20 dB)
python -m aar_benchmark sigma-robustness --config $C --study gain_sweep --run-dir "$R/gain_sweep" --workers $W --log-file "$R/g20.log"
# 4. HASPI: fig. 8 HASPI row, then fig. 7 (leakage, prespecified subgrid)
python -m aar_benchmark haspi-requirements --config $C --run-dir $R --stage gain_sweep --workers $W --log-file "$R/g20.log"
python -m aar_benchmark haspi-requirements --config $C --run-dir $R --stage separator --workers $W --log-file "$R/g20.log"
# 5. Figures (figs. 2, 5, 6, 7, 8)
python -m aar_benchmark paper-figures --run-dir $R --sigma-run $R --surface-run "$R/impairment_surface" --gain-run "$R/gain_sweep" --frozen-gain-db 20 --output "$R/paper_figures_g20"
# 6. OPTIONAL, longest stage: HASPI x tau at 20 dB (fig. 7b), then redraw the figures
python -m aar_benchmark haspi-requirements --config $C --run-dir $R --stage estimate_delay --workers $W --log-file "$R/g20.log"
python -m aar_benchmark paper-figures --run-dir $R --sigma-run $R --surface-run "$R/impairment_surface" --gain-run "$R/gain_sweep" --frozen-gain-db 20 --output "$R/paper_figures_g20"
```

No cached inputs from the Mac are needed: every stage recomputes from EARS and
the SOFA file (the Mac's 10 dB metric cells are not reused). The HASPI
separator stage no longer needs the MBSTOI `separator_sdr_trials.csv` in the run
directory; without it, it uses the configured HASPI SDR subgrid and logs a
warning.

Every step resumes from its checkpoints if interrupted. Figures land in
`outputs/jaes_kemar_g20_001/paper_figures_g20/` (supplementary in its
`supplementary/` folder). Figs. 1 and 4 are not part of this campaign
(they come from the 10 dB run).

## Mac run (one command)

`scripts/run_g20_campaign.sh` runs the stages above in order (MBSTOI stages,
figures, HASPI fig. 8 row, HASPI fig. 7, figures, optional HASPI x tau last,
figures), logs START/DONE per stage to `outputs/logs/<run>.log`, and stops
before a stage when free disk space is below 1.5 GB. On the local corpus it
uses `PAIR_MODE=reuse_sigma_validation` (no test speakers):

```bash
cd ~/developer/tiresias_aar_workspace/tiresias_aar_benchmark
nohup caffeinate -i bash scripts/run_g20_campaign.sh > outputs/logs/jaes_kemar_g20_001.stdout 2>&1 &
```

## Frozen speech manifest (2026-12-09)

**Why.** Commit 53d5c27 (2026-12-08 18:28) set `system_requirements.complete_cycles:
false` so that the seven-style HASPI stages could select dyads. That flag is also
read by `select_ears_style_pairs` (it drops sentences shorter than the longest
complete-cycle duration), so it silently changed the *sentences* of the MBSTOI
stages too. Same six speakers, same dyads, but:

| dyad | `jaes_kemar_local_001` MBSTOI (cc true) | `jaes_kemar_g20_001` and local_001 HASPI stages (cc false) |
|---|---|---|
| dyad_01 | p103 s23 / p102 **s01** | p103 s23 / p102 **s16** |
| dyad_02 | p101 **s02** / p002 **s23** | p101 **s20** / p002 **s02** |
| dyad_03 | p100 s24 / p001 s20 | identical |

(regular style, target / interferer). With 3 dyads this changed the between-dyad
SD (e.g. G = 10 dB, τ = 40 ms: 0.029 → ~0.075).

**Now.** `configs/manifests/jaes_kemar_local001_speech.json` freezes the dyads of
`jaes_kemar_local_001`: regular style as its MBSTOI stages used it (complete_cycles
true), the other six styles as its HASPI stages used them (complete_cycles false).
Paths are relative to `paths.ears_root`, each file has its SHA-256 (loading fails
if a file changed). `jaes_kemar.yaml`, `jaes_kemar_g20.yaml` and
`jaes_kemar_g20_fig7_full.yaml` set `speech.frozen_manifest` to it; with a frozen
manifest `select_ears_style_pairs` returns the manifest pairs before any
selection flag is read, so `complete_cycles` can no longer change them
(`tests/test_frozen_speech.py`). The manifest is regenerated (file lists and
hashes only) with
`PYTHONPATH=src python scripts/freeze_local001_manifest.py --config configs/jaes_kemar_g20.yaml --output <new.json>`.

The manifest holds validation dyads only: run the impairment surface with
`--pair-selection-mode reuse_sigma_validation` (as `scripts/run_g20_campaign.sh`
does); `speaker_disjoint` would ask for test dyads that the manifest does not have.

**Existing runs.** `outputs/jaes_kemar_g20_001` (and the server's
`jaes_kemar_g20_fig7_full`, launched from 6c32681) used the cc-false sentences
for dyads 01/02 of the regular style; keep them, do not mix them with frozen-manifest
runs. Metric cells are keyed by signal content, so a rerun in the same run
directory reuses every cell of dyad_03 (and of the six non-regular styles, which
did not change) and recomputes dyads 01/02 of the regular style. A rerun in
`outputs/jaes_kemar_local_001` reuses its G = 10 dB MBSTOI cells.

**Rerun G = 20 dB with the frozen manifest** (new run directory, so the old one
stays intact; seeding it with a copy of the old `checkpoints/metric_cells` reuses
the dyad_03 cells):

```bash
# Mac (repository root)
R=outputs/jaes_kemar_g20_002
mkdir -p $R/checkpoints && cp -R outputs/jaes_kemar_g20_001/checkpoints/metric_cells $R/checkpoints/  # optional cache seed
R=$R WITH_HASPI_TAU=0 nohup caffeinate -i bash scripts/run_g20_campaign.sh > outputs/logs/jaes_kemar_g20_002.stdout 2>&1 &
```

```powershell
# Windows server (repository root, venv active)
$R = "outputs/jaes_kemar_g20_002"; $C = "configs/jaes_kemar_g20.yaml"; $W = 16
python -m aar_benchmark sigma-robustness --config $C --run-dir $R --workers $W --log-file "$R/g20.log"
python -m aar_benchmark sigma-robustness --config $C --study impairment_surface --run-dir "$R/impairment_surface" --sigma-star-run $R --pair-selection-mode reuse_sigma_validation --workers $W --log-file "$R/g20.log"
python -m aar_benchmark sigma-robustness --config $C --study gain_sweep --run-dir "$R/gain_sweep" --workers $W --log-file "$R/g20.log"
python -m aar_benchmark haspi-requirements --config $C --run-dir $R --stage gain_sweep --workers $W --log-file "$R/g20.log"
python -m aar_benchmark haspi-requirements --config $C --run-dir $R --stage separator --workers $W --log-file "$R/g20.log"
python -m aar_benchmark paper-figures --run-dir $R --sigma-run $R --surface-run "$R/impairment_surface" --gain-run "$R/gain_sweep" --frozen-gain-db 20 --output "$R/paper_figures_g20"
```

On the server, the full-grid Fig. 7 uses `configs/jaes_kemar_g20_fig7_full.yaml`
(also frozen now) with its own run directory; check `git log -1` there is at
or after the commit that added this section before starting.
