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
