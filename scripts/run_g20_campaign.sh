#!/usr/bin/env bash
# G = 20 dB campaign (figs. 2, 5, 6, 7, 8; optional fig. 7b last). See
# docs/jaes/G20_RUNBOOK.md. Run from the repository root, e.g.:
#   nohup caffeinate -i bash scripts/run_g20_campaign.sh > outputs/logs/jaes_kemar_g20_001.stdout 2>&1 &
# Environment overrides: R (run dir), C (config), W (workers), MIN_FREE_GB,
# WITH_HASPI_TAU=0 to skip the optional HASPI x tau stage.
# Every stage resumes from its checkpoints; the script stops before a stage
# when free disk space is below MIN_FREE_GB.
set -euo pipefail

R=${R:-outputs/jaes_kemar_g20_001}
C=${C:-configs/jaes_kemar_g20.yaml}
W=${W:-8}
PY=${PY:-.venv/bin/python}
MIN_FREE_GB=${MIN_FREE_GB:-1.5}
# HASPI x tau (fig. 8 HASPI row, fig. 7b) dropped by DECISOES_2026-12-09 sec. 5.
WITH_HASPI_TAU=${WITH_HASPI_TAU:-0}
L=outputs/logs/$(basename "$R").log
mkdir -p "$R" outputs/logs

# The local corpus has no speaker-disjoint test dyads: select and evaluate
# sigma* on the validation dyads (Fig. 5 states the limitation). Set
# PAIR_MODE=speaker_disjoint on a corpus with more EARS speakers.
PAIR_MODE=${PAIR_MODE:-reuse_sigma_validation}

check_disk() {
  local free_kb
  free_kb=$(df -Pk . | awk 'NR==2 {print $4}')
  if awk -v f="$free_kb" -v m="$MIN_FREE_GB" 'BEGIN {exit !(f < m * 1024 * 1024)}'; then
    echo "$(date '+%F %T') STOP: free disk $(awk -v f="$free_kb" 'BEGIN {printf "%.2f", f/1048576}') GB < ${MIN_FREE_GB} GB before: $1" | tee -a "$L"
    exit 3
  fi
}

stage() {
  local name=$1; shift
  check_disk "$name"
  echo "$(date '+%F %T') START $name" | tee -a "$L"
  local start=$SECONDS
  "$PY" -m aar_benchmark "$@" --log-file "$L"
  echo "$(date '+%F %T') DONE $name in $(( (SECONDS - start) / 60 )) min" | tee -a "$L"
}

figures() {
  check_disk "paper-figures"
  "$PY" -m aar_benchmark paper-figures --run-dir "$R" --sigma-run "$R" \
    --surface-run "$R/impairment_surface" --gain-run "$R/gain_sweep" \
    --frozen-gain-db 20 --output "$R/paper_figures_g20"
  echo "$(date '+%F %T') figures written to $R/paper_figures_g20" | tee -a "$L"
}

stage "fig1 analytical envelope" sigma-envelope --config "$C" --run-dir "$R"
stage "fig2 sigma grid" sigma-robustness --config "$C" --run-dir "$R" --workers "$W"
stage "fig5/6 surface (head on target, analytical sigma)" sigma-robustness --config "$C" --study impairment_surface \
  --run-dir "$R/impairment_surface" --pair-selection-mode "$PAIR_MODE" --workers "$W"
stage "fig8 MBSTOI gain sweep" sigma-robustness --config "$C" --study gain_sweep \
  --run-dir "$R/gain_sweep" --workers "$W"
figures
stage "fig7 HASPI leakage" haspi-requirements --config "$C" --run-dir "$R" --stage separator --workers "$W"
figures
# Supplementary control path (orientation delay x angular velocity; not HASPI x tau).
# --stage coarse: control path + coarse leakage grid; the fine leakage refinement is
# superseded by the impairment surface (figs. 3-5) and fails on its 9-value SDR grid.
stage "SM control path MBSTOI" system-requirements --config "$C" --run-dir "$R" --stage coarse --workers "$W"
stage "SM control delay HASPI" haspi-requirements --config "$C" --run-dir "$R" --stage control --workers "$W"
figures
if [ "$WITH_HASPI_TAU" = "1" ]; then
  stage "fig8 HASPI row" haspi-requirements --config "$C" --run-dir "$R" --stage gain_sweep --workers "$W"
  stage "fig7b HASPI x tau (optional)" haspi-requirements --config "$C" --run-dir "$R" --stage estimate_delay --workers "$W"
  figures
fi
echo "$(date '+%F %T') CAMPAIGN COMPLETE" | tee -a "$L"
