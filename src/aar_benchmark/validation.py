"""Bounded local validation; passing a reduced grid is never assumed."""
from __future__ import annotations

import json
import os
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from .config import load_config
from .metrics import haspi_ear_scores, mbstoi_score, haspi_score
from .provenance import atomic_csv, atomic_text, configure_cache, file_digest, canonical
from .sigma_experiment import run_sigma_experiment, analytical_optimal_sigma_deg
from .sigma_intelligibility import (run_sigma_intelligibility, select_ears_style_pairs,
    _evaluate_stage, summarize_sigma_intelligibility)
from .datasets import load_speech_segment
from .spatial import load_hrir, render_binaural
from .system_requirements import evaluate_control_pair, evaluate_leakage_pair


def reference_sigma_candidates(config, reduced: pd.DataFrame,
                               dense_sigma_step: float | None = None) -> dict[float, tuple[float, ...]]:
    """Dense reference grid, extended so every reduced winner can be scored on it."""
    reference = (tuple(np.arange(2.0, 90.0 + 1e-9, dense_sigma_step))
                 if dense_sigma_step else tuple(config.spatial_envelope.sigma_values_deg))
    candidates = {}
    for separation in config.spatial_envelope.source_separations_deg:
        separation = float(separation)
        winners = reduced.loc[
            np.isclose(reduced.source_separation_deg, separation)
            & (reduced.intelligibility_rank == 1), "sigma_deg"
        ].tolist()
        candidates[separation] = tuple(sorted(
            set(reference) | {analytical_optimal_sigma_deg(separation)} | set(winners)))
    return candidates


def validate_local(config_path: Path, destination: Path, max_seconds: float = 3600,
                   dense_angle_step: float = 10.0, dense_sigma_step: float | None = None) -> Path:
    if max_seconds <= 0 or dense_angle_step <= 0 or (dense_sigma_step is not None and dense_sigma_step <= 0):
        raise ValueError("Validation time budget, dense angle step and dense sigma step must be positive.")
    config = load_config(config_path)
    reduced_step = config.sigma_intelligibility.head_angle_step_deg
    if dense_angle_step > reduced_step:
        raise ValueError(
            f"Dense audit head step ({dense_angle_step:g} deg) is coarser than the reduced "
            f"search step ({reduced_step:g} deg); score differences would reflect angular "
            "quadrature, not the sigma reduction. Use a step no larger than the reduced step.")
    destination.mkdir(parents=True, exist_ok=True)
    configure_cache(destination)
    previous_deadline = os.environ.get("AAR_METRIC_DEADLINE")
    os.environ["AAR_METRIC_DEADLINE"] = str(time.monotonic() + max_seconds)
    started = time.perf_counter()
    status = {"status": "running", "config_sha256": file_digest(config_path),
              "scope": "Prespecified local grid only; not definitive multi-HATS or separator evidence",
              "time_budget_s": max_seconds, "dense_head_step_deg": dense_angle_step,
              "dense_sigma_step_deg": dense_sigma_step}
    path = destination / "validation_summary.json"
    atomic_text(path, json.dumps(canonical(status), indent=2))
    try:
        run_sigma_experiment(config, destination)
        run_sigma_intelligibility(config, destination)
        reduced = pd.read_csv(destination / "metrics" / "sigma_intelligibility_ranking.csv")
        pairs = select_ears_style_pairs(config)
        policy = pd.read_csv(destination / "metrics" / "sigma_policy_by_separation.csv")
        candidates = reference_sigma_candidates(config, reduced, dense_sigma_step)
        rows, calls = _evaluate_stage(config, destination, pairs, candidates, mbstoi_score,
                                      "local dense audit", dense_angle_step)
        dense, pair_scores = summarize_sigma_intelligibility(pd.DataFrame(rows), policy,
            config.sigma_intelligibility.practical_equivalence_margin,
            config.sigma_intelligibility.bootstrap_samples,
            config.sigma_intelligibility.bootstrap_seed)
        comparisons = []
        for (label, separation), group in dense.groupby(["hrir_configuration", "source_separation_deg"]):
            adaptive = reduced.loc[(reduced.hrir_configuration == label)
                                   & np.isclose(reduced.source_separation_deg, separation)]
            selected = adaptive.loc[adaptive.intelligibility_rank == 1].iloc[0]
            best = group.loc[group.intelligibility_rank == 1].iloc[0]
            is_selected = np.isclose(group.sigma_deg, selected.sigma_deg)
            if not is_selected.any():
                # The dense reference omitted the reduced winner; the audit cannot
                # certify an approximation it did not score. Fail closed.
                comparisons.append({"hrir_configuration": label,
                    "source_separation_deg": separation,
                    "adaptive_sigma_deg": float(selected.sigma_deg),
                    "dense_sigma_deg": float(best.sigma_deg),
                    "dense_grid_regret": float("nan"),
                    "angular_score_difference": float("nan"),
                    "passed": False,
                    "note": "adaptive winner absent from the dense reference"})
                continue
            at_selected = group.loc[is_selected].iloc[0]
            regret = float(best.mean_mbstoi - at_selected.mean_mbstoi)
            comparisons.append({"hrir_configuration": label, "source_separation_deg": separation,
                "adaptive_sigma_deg": float(selected.sigma_deg), "dense_sigma_deg": float(best.sigma_deg),
                "dense_grid_regret": regret,
                "angular_score_difference": float(selected.mean_mbstoi - at_selected.mean_mbstoi),
                "passed": bool(regret <= config.sigma_intelligibility.convergence_mbstoi_tolerance
                    and abs(selected.mean_mbstoi - at_selected.mean_mbstoi)
                    <= config.sigma_intelligibility.convergence_mbstoi_tolerance)})
        atomic_csv(dense, destination / "metrics" / "local_dense_ranking.csv")
        atomic_csv(pd.DataFrame(comparisons), destination / "metrics" / "local_reduction_audit.csv")

        # Real-model identity/determinism/channel-exchange checks on natural speech.
        pair, entry = pairs[0], config.spatial_envelope.hrir_configurations[0]
        database = load_hrir(entry.sofa_path, entry.receiver_indices, config.audio.sample_rate_hz)
        speech = load_speech_segment(pair.target, config)[:round(2 * config.audio.sample_rate_hz)]
        target = render_binaural(speech, database.select(0).impulse_responses)
        identity = mbstoi_score(target[:, 0], target[:, 1], target[:, 0], target[:, 1],
                                config.audio.sample_rate_hz, config.sigma_intelligibility.mbstoi_grid_coarseness)
        frequencies = np.array([250, 500, 1000, 2000, 4000, 6000])
        def score(output):
            return haspi_ear_scores(target, output, config.audio.sample_rate_hz, frequencies,
                np.zeros(6), config.haspi_requirements.presentation_level_db_spl, 1)
        haspi_identity, repeated = score(target), score(target.copy())
        exchanged = haspi_ear_scores(target[:, ::-1], target[:, ::-1], config.audio.sample_rate_hz,
             frequencies, np.zeros(6), config.haspi_requirements.presentation_level_db_spl, 1)
        checks = {
            "mbstoi_identity": float(identity),
            "haspi_identity": float(haspi_identity["mean"]),
            "haspi_repeat_error": float(abs(haspi_identity["mean"] - repeated["mean"])),
            # Different ear seeds are allowed a small stochastic tolerance.
            "haspi_channel_exchange_error": float(abs(haspi_identity["mean"] - exchanged["mean"])),
        }
        model_pass = bool(identity > .99 and haspi_identity["mean"] > .95
            and checks["haspi_repeat_error"] < 1e-12
            and checks["haspi_channel_exchange_error"] < .01)
        # Exercise complete-cycle control and the prespecified leakage endpoints.
        controls = evaluate_control_pair(config, pair, entry)
        leakage = evaluate_leakage_pair(config, pair, entry,
            leakage_sdr_values=(float("inf"), 10.0, 0.0))
        atomic_csv(controls, destination / "metrics" / "local_control_trials.csv")
        atomic_csv(leakage, destination / "metrics" / "local_leakage_trials.csv")
        zero_loss = float(controls.loc[np.isclose(controls.control_delay_ms, 0),
                                       "mbstoi_loss_vs_ideal_control"].abs().max())
        passed = bool(model_pass and all(c["passed"] for c in comparisons) and zero_loss < 1e-12)
        status.update({"status": "passed" if passed else "failed",
                       "model_checks": checks, "control_zero_delay_loss": zero_loss,
                       "dense_calls_before_cache": int(calls), "reduction_conditions": comparisons,
                       "adoption_rule": "Only passing configurations are eligible; do not generalize this audit to untested HATS, styles, durations or grids."})
    except Exception as error:
        status.update({"status": "incomplete", "error": str(error)})
        raise
    finally:
        status["elapsed_s"] = time.perf_counter() - started
        atomic_text(path, json.dumps(canonical(status), indent=2))
        if previous_deadline is None:
            os.environ.pop("AAR_METRIC_DEADLINE", None)
        else:
            os.environ["AAR_METRIC_DEADLINE"] = previous_deadline
    return path
