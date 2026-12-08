"""Degradation of the analytical sigma optimum under separator impairments.

The analytical circular policy is derived for perfect, instantaneous source
estimates. This study asks two questions on the same rendered signals:

1. Joint impairment surface: how much predicted binaural intelligibility
   (MBSTOI) does the frozen analytical policy lose when the source estimates are
   delayed by ``estimate_delay_ms`` and contaminated by symmetric cross-source
   leakage ``separator_sdr_db`` *at the same time*?
2. Policy robustness: inside each impairment cell, does a different width
   (``sigma = multiplier * analytical sigma``) predict higher MBSTOI, and is the
   analytical policy noninferior to that empirical best within a paired margin?

The signal model is unchanged:
``y = x_T + x_I + (g_T - 1) xhat_T + (g_I - 1) xhat_I`` with
``xhat_T = x_T[n - tau] + kappa x_I[n - tau]`` (and symmetrically for xhat_I).
Head orientation spans the common target-nearest interval, as in Experiment III,
so sigma matters through off-axis orientations and not only at alignment.
The empirical best multiplier is a reference, never an operational lookup table.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy.integrate import trapezoid

from .attention import gaussian_attention_gain
from .datasets import load_speech_segment
from .metrics import mbstoi_score
from .models import BenchmarkConfig, HrirConfiguration
from .oracles import oracle_estimates, reinforce_scene
from .provenance import atomic_csv, atomic_text, configure_cache, fingerprint, implementation
from .sigma_experiment import analytical_optimal_sigma_deg
from .sigma_intelligibility import StylePair, _head_angle_grid, select_ears_style_pairs
from .spatial import load_hrir, render_binaural, unique_mirrored_sides, wrap_degrees
from .statistics import write_comparison_groups


LOGGER = logging.getLogger("aar_benchmark.sigma_robustness")
MbstoiFunction = Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int, int], float]
CONDITIONS = ["estimate_delay_ms", "separator_sdr_db"]
CELL = ["hats", "microphone", "hrir_configuration", "source_separation_deg",
        "reinforcement_scale", *CONDITIONS]


def robustness_pairs(config: BenchmarkConfig) -> list[StylePair]:
    """Same dyad policy as the requirement analyses (validation reuse or disjoint test)."""
    settings = config.sigma_robustness
    if settings.pair_selection_mode == "reuse_sigma_validation":
        return select_ears_style_pairs(config, settings.speech_styles, settings.pairs_per_style)
    validation = select_ears_style_pairs(config)
    excluded = {s for p in validation for s in (p.target.speaker_id, p.interferer.speaker_id)}
    return select_ears_style_pairs(
        config, settings.speech_styles, settings.pairs_per_style,
        excluded_speakers=excluded, selection_namespace="system-test", split="test")


def sigma_candidates(separation_deg: float, multipliers: tuple[float, ...]) -> dict[float, float]:
    analytical = analytical_optimal_sigma_deg(separation_deg)
    return {float(m): float(m * analytical) for m in multipliers}


def _needs_shifted_reference(settings: Any) -> bool:
    return bool({"qd", "qstar"} & set(settings.reference_alignments))


def effective_target_gain_db(gain: float, scale: float) -> float:
    """Target gain relative to the direct path; inf for reinforcement only."""
    if math.isinf(scale):
        return math.inf
    return float(20.0 * np.log10(1.0 + scale * (gain - 1.0)))


def evaluate_robustness_pair(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_configuration: HrirConfiguration,
    metric: MbstoiFunction = mbstoi_score,
) -> pd.DataFrame:
    settings = config.sigma_robustness
    rate = config.audio.sample_rate_hz
    count = int(round(settings.evaluation_duration_s * rate))
    target_mono = load_speech_segment(pair.target, config)[:count]
    interferer_mono = load_speech_segment(pair.interferer, config)[:count]
    count = min(len(target_mono), len(interferer_mono))
    target_mono, interferer_mono = target_mono[:count], interferer_mono[:count]
    hrir = load_hrir(hrir_configuration.sofa_path, hrir_configuration.receiver_indices, rate)
    coarseness = config.sigma_intelligibility.mbstoi_grid_coarseness
    maximum_gain = config.attention.maximum_gain_db
    shifted = _needs_shifted_reference(settings)

    def score(reference: np.ndarray, output: np.ndarray) -> float:
        return float(metric(reference[:, 0], reference[:, 1], output[:, 0], output[:, 1],
                            rate, coarseness))

    def scores(reference: np.ndarray, output: np.ndarray, delay_samples: int,
               primary: float | None = None) -> dict[str, float]:
        """Q0 on the full support; optionally QD and Q0 on the common support.

        QD shifts only the reference by the known estimate delay D (one lag for
        both ears); the evaluated audio is unchanged. Q0_common uses the same
        support [D, N) so that max(Q0_common, QD) compares like with like.
        """
        result = {"mbstoi": score(reference, output) if primary is None else primary}
        if shifted:
            if delay_samples == 0:
                result["mbstoi_qd"] = result["mbstoi_q0_common"] = result["mbstoi"]
            else:
                result["mbstoi_qd"] = score(reference[:count - delay_samples], output[delay_samples:])
                result["mbstoi_q0_common"] = score(reference[delay_samples:], output[delay_samples:])
        return result

    def rendered(mono: np.ndarray, relative_deg: float) -> np.ndarray:
        requested = -relative_deg if config.spatial.positive_azimuth_direction == "right" else relative_deg
        selection = hrir.select(requested, config.spatial.elevation_deg)
        return render_binaural(mono, selection.impulse_responses)[:count]

    rows: list[dict[str, Any]] = []
    for separation_deg in settings.source_separations_deg:
        candidates = sigma_candidates(separation_deg, settings.sigma_multipliers)
        analytical = analytical_optimal_sigma_deg(separation_deg)
        for head_yaw_deg in _head_angle_grid(separation_deg, settings.head_angle_step_deg):
            for side in unique_mirrored_sides(separation_deg, settings.interferer_sides):
                interferer_azimuth = float(side * separation_deg)
                target = rendered(target_mono, float(wrap_degrees(0.0 - head_yaw_deg)))
                interferer = rendered(interferer_mono, float(wrap_degrees(interferer_azimuth - head_yaw_deg)))
                direct = target + interferer
                unprocessed_q0 = score(target, direct)
                for delay_ms in settings.estimate_delays_ms:
                    delay_samples = int(round(delay_ms * rate / 1000.0))
                    # UNPROC follows exactly the same alignment rule as every condition.
                    unprocessed = {f"{k.replace('mbstoi', 'mbstoi_unprocessed')}": v for k, v in
                                   scores(target, direct, delay_samples, unprocessed_q0).items()}
                    for sdr_db in settings.leakage_sdr_db:
                        estimate_t, estimate_i = oracle_estimates(target, interferer, delay_samples, sdr_db)
                        for multiplier, sigma_deg in candidates.items():
                            g_t = gaussian_attention_gain(0.0, float(head_yaw_deg), sigma_deg, maximum_gain)[2]
                            g_i = gaussian_attention_gain(interferer_azimuth, float(head_yaw_deg),
                                                          sigma_deg, maximum_gain)[2]
                            for scale in settings.reinforcement_scales:
                                if math.isinf(scale):
                                    output = (g_t - 1.0) * estimate_t + (g_i - 1.0) * estimate_i
                                else:
                                    output = reinforce_scene(direct, estimate_t, estimate_i,
                                                             1.0 + scale * (g_t - 1.0),
                                                             1.0 + scale * (g_i - 1.0))
                                rows.append({
                                    "pair_id": pair.pair_id, "speech_style": pair.style,
                                    "hats": hrir_configuration.hats,
                                    "microphone": hrir_configuration.microphone,
                                    "hrir_configuration": hrir_configuration.label,
                                    "source_separation_deg": float(separation_deg),
                                    "head_yaw_deg": float(head_yaw_deg), "interferer_side": side,
                                    "estimate_delay_ms": float(delay_ms),
                                    "separator_sdr_db": float(sdr_db),
                                    "reinforcement_scale": float(scale),
                                    "effective_target_gain_db": effective_target_gain_db(g_t, scale),
                                    "sigma_multiplier": multiplier, "sigma_deg": sigma_deg,
                                    "analytical_sigma_deg": analytical,
                                    **scores(target, output, delay_samples),
                                    **unprocessed,
                                })
    return pd.DataFrame(rows)


def mbstoi_call_count(config: BenchmarkConfig) -> int:
    s = config.sigma_robustness
    extra = 2 if _needs_shifted_reference(s) else 0
    nonzero = sum(1 for d in s.estimate_delays_ms if d > 0)
    conditions = len(s.leakage_sdr_db) * len(s.sigma_multipliers) * len(s.reinforcement_scales)
    per_angle = (1 + extra * nonzero
                 + len(s.estimate_delays_ms) * conditions + extra * nonzero * conditions)
    total = 0
    for separation in s.source_separations_deg:
        angles = len(_head_angle_grid(separation, s.head_angle_step_deg))
        total += angles * len(unique_mirrored_sides(separation, s.interferer_sides)) * per_angle
    return total


# Alignment name -> (processed column, unprocessed column) at trial level.
ALIGNMENTS = {
    "q0": ("mbstoi", "mbstoi_unprocessed"),
    "qd": ("mbstoi_qd", "mbstoi_unprocessed_qd"),
    "qstar": ("mbstoi_qstar", "mbstoi_unprocessed_qstar"),
}


def _with_defaults(trials: pd.DataFrame) -> pd.DataFrame:
    trials = trials.copy()
    if "reinforcement_scale" not in trials:
        trials["reinforcement_scale"] = 1.0
    if {"mbstoi_qd", "mbstoi_q0_common"} <= set(trials.columns):
        trials["mbstoi_qstar"] = trials[["mbstoi_qd", "mbstoi_q0_common"]].max(axis=1)
        trials["mbstoi_unprocessed_qstar"] = trials[
            ["mbstoi_unprocessed_qd", "mbstoi_unprocessed_q0_common"]].max(axis=1)
    return trials


def integrate_pair_scores(trials: pd.DataFrame) -> pd.DataFrame:
    """Average sides and styles within dyad at each angle, then angular mean."""
    trials = _with_defaults(trials)
    keys = ["pair_id", *CELL, "sigma_multiplier", "sigma_deg"]
    metrics = [c for c in trials.columns if c.startswith("mbstoi")]
    angular = trials.groupby([*keys, "head_yaw_deg"], as_index=False, dropna=False).agg(
        **{c: (c, "mean") for c in metrics},
        speech_style_count=("speech_style", "nunique"))
    rows = []
    for values, group in angular.groupby(keys, sort=True, dropna=False):
        ordered = group.sort_values("head_yaw_deg")
        angles = ordered["head_yaw_deg"].to_numpy(dtype=float)
        width = float(angles[-1] - angles[0])
        if width <= 0:
            raise ValueError("angular integration requires at least two head angles")
        row = {**dict(zip(keys, values, strict=True)),
               "head_angle_count": len(angles),
               "speech_style_count": int(ordered["speech_style_count"].max())}
        for column in metrics:
            row[f"angular_mean_{column}"] = float(trapezoid(ordered[column], angles) / width)
        rows.append(row)
    return pd.DataFrame(rows)


def _interval(values: np.ndarray, samples: int, seed_text: str) -> tuple[float, float]:
    values = values[np.isfinite(values)]
    if len(values) == 0:
        return math.nan, math.nan
    if len(values) == 1:
        # One dyad has no sampling distribution; never report a zero-width CI.
        return math.nan, math.nan
    seed = int.from_bytes(hashlib.sha256(seed_text.encode()).digest()[:8], "little")
    rng = np.random.default_rng(seed)
    means = values[rng.integers(0, len(values), size=(samples, len(values)))].mean(axis=1)
    low, high = np.quantile(means, [0.025, 0.975])
    return float(low), float(high)


def _refined_multiplier(curve: pd.DataFrame) -> float:
    """Parabolic vertex in log(multiplier) around an interior discrete winner."""
    curve = curve.sort_values("sigma_multiplier")
    x = np.log(curve["sigma_multiplier"].to_numpy(dtype=float))
    y = curve["mean_mbstoi"].to_numpy(dtype=float)
    index = int(np.argmax(y))
    if index == 0 or index == len(y) - 1:
        return float(np.exp(x[index]))
    a, b, _ = np.polyfit(x[index - 1:index + 2], y[index - 1:index + 2], 2)
    if a >= 0:
        return float(np.exp(x[index]))
    return float(np.exp(np.clip(-b / (2 * a), x[index - 1], x[index + 1])))


def _available_alignments(pair_scores: pd.DataFrame, requested: tuple[str, ...]) -> list[str]:
    return [name for name in requested
            if f"angular_mean_{ALIGNMENTS[name][0]}" in pair_scores.columns]


def _summarize_alignment(pair_scores: pd.DataFrame, config: BenchmarkConfig,
                         alignment: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    settings = config.sigma_robustness
    margin = settings.practical_margin
    samples = settings.bootstrap_samples
    seed = settings.bootstrap_seed
    processed, unprocessed = (f"angular_mean_{c}" for c in ALIGNMENTS[alignment])
    tag = "" if alignment == "q0" else f":{alignment}"

    # Ranking of sigma candidates inside each impairment cell.
    ranking_rows = []
    for keys, cell in pair_scores.groupby(CELL, sort=True, dropna=False):
        cell_key = dict(zip(CELL, keys, strict=True))
        wide = cell.pivot(index="pair_id", columns="sigma_multiplier", values=processed)
        means = wide.mean(axis=0)
        best = float(means.idxmax())
        curve = pd.DataFrame({"sigma_multiplier": means.index.astype(float), "mean_mbstoi": means.values})
        refined = _refined_multiplier(curve)
        for multiplier in wide.columns:
            loss = (wide[best] - wide[multiplier]).to_numpy(dtype=float)
            low, high = _interval(loss, samples, f"{seed}:rank:{keys}:{multiplier}{tag}")
            values = wide[multiplier].to_numpy(dtype=float)
            ci_low, ci_high = _interval(values, samples, f"{seed}:score:{keys}:{multiplier}{tag}")
            sigma = float(cell.loc[cell.sigma_multiplier == multiplier, "sigma_deg"].iloc[0])
            ranking_rows.append({
                "reference_alignment": alignment,
                **cell_key, "sigma_multiplier": float(multiplier), "sigma_deg": sigma,
                "speech_pair_count": int(np.isfinite(values).sum()),
                "mean_mbstoi": float(np.nanmean(values)),
                "ci95_low_mbstoi": ci_low, "ci95_high_mbstoi": ci_high,
                "best_multiplier": best, "best_multiplier_refined": refined,
                "paired_loss_vs_best": float(np.nanmean(loss)),
                "paired_loss_ci95_low": low, "paired_loss_ci95_high": high,
                "noninferior_to_best": bool(np.isfinite(high) and high <= margin),
            })
    ranking = pd.DataFrame(ranking_rows)

    # Joint impairment surface at the operational (analytical) width. Every term
    # is computed at the same reinforcement scale lambda and alignment rule:
    #   B       = Q(cell) - Q(UNPROC)
    #   L_delay = Q(ORACLE0) - Q(tau, ideal leakage)
    #   L_res   = Q(tau, ideal leakage) - Q(cell)
    # so that Q(ORACLE0) - Q(UNPROC) = B + L_delay + L_res (telescoping identity,
    # arithmetic consistency only, not independent physical causes).
    policy = pair_scores.loc[np.isclose(pair_scores["sigma_multiplier"], 1.0)].copy()
    policy["q"] = policy[processed]
    policy["q_unprocessed"] = policy[unprocessed]
    base_cols = ["pair_id", "hrir_configuration", "source_separation_deg", "reinforcement_scale"]
    reference = policy.loc[np.isclose(policy["estimate_delay_ms"], 0.0)
                           & np.isinf(policy["separator_sdr_db"]),
                           [*base_cols, "q"]].rename(columns={"q": "ideal_mbstoi"})
    delayed_only = policy.loc[np.isinf(policy["separator_sdr_db"]),
                              [*base_cols, "estimate_delay_ms", "q"]].rename(
        columns={"q": "delay_only_mbstoi"})
    policy = policy.merge(reference, on=base_cols, how="left", validate="many_to_one")
    policy = policy.merge(delayed_only, on=[*base_cols, "estimate_delay_ms"], how="left",
                          validate="many_to_one")
    policy["loss_vs_ideal"] = policy["ideal_mbstoi"] - policy["q"]
    policy["gain_over_unprocessed"] = policy["q"] - policy["q_unprocessed"]
    policy["l_delay"] = policy["ideal_mbstoi"] - policy["delay_only_mbstoi"]
    policy["l_res"] = policy["delay_only_mbstoi"] - policy["q"]
    marginal = policy.set_index([*base_cols, *CONDITIONS])["loss_vs_ideal"]

    def single(row: Any, delay: float, sdr: float) -> float:
        key = (row.pair_id, row.hrir_configuration, row.source_separation_deg,
               row.reinforcement_scale, delay, sdr)
        return float(marginal.get(key, math.nan))

    policy["interaction"] = [
        (row.loss_vs_ideal - single(row, row.estimate_delay_ms, math.inf)
         - single(row, 0.0, row.separator_sdr_db))
        if row.estimate_delay_ms > 0 and np.isfinite(row.separator_sdr_db) else 0.0
        for row in policy.itertuples()
    ]
    surface_rows = []
    for keys, cell in policy.groupby(CELL, sort=True, dropna=False):
        row = {"reference_alignment": alignment, **dict(zip(CELL, keys, strict=True))}
        row["speech_pair_count"] = int(cell["pair_id"].nunique())
        row["mean_mbstoi"] = float(np.nanmean(cell["q"]))
        row["mean_mbstoi_unprocessed"] = float(np.nanmean(cell["q_unprocessed"]))
        for metric_name in ("loss_vs_ideal", "gain_over_unprocessed", "l_delay", "l_res",
                            "interaction"):
            values = cell[metric_name].to_numpy(dtype=float)
            low, high = _interval(values, samples, f"{seed}:surface:{metric_name}:{keys}{tag}")
            row[f"mean_{metric_name}"] = float(np.nanmean(values))
            row[f"ci95_low_{metric_name}"] = low
            row[f"ci95_high_{metric_name}"] = high
        row["positive_benefit_dyads"] = int((cell["gain_over_unprocessed"] > 0).sum())
        surface_rows.append(row)
    analytic = ranking.loc[np.isclose(ranking["sigma_multiplier"], 1.0), [
        *CELL, "sigma_deg", "best_multiplier", "best_multiplier_refined",
        "paired_loss_vs_best", "paired_loss_ci95_high", "noninferior_to_best"]].rename(columns={
            "sigma_deg": "analytical_sigma_deg",
            "paired_loss_vs_best": "analytical_loss_vs_best",
            "paired_loss_ci95_high": "analytical_loss_ci95_high",
            "noninferior_to_best": "analytical_noninferior"})
    surface = pd.DataFrame(surface_rows).merge(analytic, on=CELL, how="left", validate="one_to_one")
    return ranking, surface


def summarize_robustness(pair_scores: pd.DataFrame, config: BenchmarkConfig) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ranking and surface for every available alignment; q0 rows are primary."""
    if "reinforcement_scale" not in pair_scores:
        pair_scores = pair_scores.assign(reinforcement_scale=1.0)
    requested = tuple(getattr(config.sigma_robustness, "reference_alignments", ("q0",)))
    parts = [_summarize_alignment(pair_scores, config, name)
             for name in _available_alignments(pair_scores, requested)]
    return (pd.concat([p[0] for p in parts], ignore_index=True),
            pd.concat([p[1] for p in parts], ignore_index=True))


def _fmt_sdr(value: float) -> str:
    return "ideal" if math.isinf(value) else f"{value:g}"


def _fmt_scale(value: float) -> str:
    return "only" if math.isinf(value) else f"{value:g}"


def write_report(run_dir: Path, surface: pd.DataFrame, config: BenchmarkConfig, pair_count: int) -> Path:
    settings = config.sigma_robustness
    lines = [
        "# Sigma Robustness Under Estimate Delay, Leakage And Reinforcement Scale",
        "",
        f"Dyads: {pair_count} (styles averaged within dyad). Sigma candidates are",
        f"multipliers {list(settings.sigma_multipliers)} of the analytical circular optimum.",
        "Head orientation spans the target-nearest interval and MBSTOI is integrated over it.",
        "Output: y = x + lambda * sum (g_i - 1) xhat_i[n - tau]; lambda = 1 is the frozen",
        "protocol, `only` removes the direct path. lambda > 1 exceeds the +10 dB target-gain",
        "ceiling and, because MBSTOI is level invariant, is equivalent to attenuating the",
        "direct path by 1/lambda (occlusion); it changes the open-listening contract.",
        "B = Q - Q(UNPROC); L_delay = Q(ORACLE0) - Q(tau, ideal); L_res = Q(tau, ideal) - Q;",
        "Q(ORACLE0) - Q(UNPROC) = B + L_delay + L_res by construction (telescoping).",
        "Q0 (reference on the direct clock) is primary. QD shifts only the reference by tau;",
        "Q* = max(Q0 on the common support, QD), with the same rule for UNPROC and every cell.",
        f"Paired noninferiority uses a dyad bootstrap and margin {settings.practical_margin:g};",
        "with fewer than two dyads intervals are undefined and noninferiority is not claimed.",
        "Model prediction, not a listening test.",
    ]
    for alignment, block in surface.groupby("reference_alignment", sort=False):
        lines += [
            "",
            f"## Reference alignment: {alignment}",
            "",
            "| HATS/mic | Sep. (deg) | lambda | Estimate delay (ms) | Leakage SDR (dB) | B vs UNPROC | Dyads B>0 | L_delay | L_res | Interaction | Best sigma / analytical | Analytical loss vs best | Noninferior |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
        ]
        for row in block.sort_values(["hrir_configuration", "source_separation_deg",
                                      "reinforcement_scale", "estimate_delay_ms",
                                      "separator_sdr_db"],
                                     ascending=[True, True, True, True, False]).itertuples():
            lines.append(
                f"| {row.hrir_configuration} | {row.source_separation_deg:g} | "
                f"{_fmt_scale(row.reinforcement_scale)} | {row.estimate_delay_ms:g} | "
                f"{_fmt_sdr(row.separator_sdr_db)} | {row.mean_gain_over_unprocessed:+.4f} | "
                f"{row.positive_benefit_dyads}/{row.speech_pair_count} | {row.mean_l_delay:.4f} | "
                f"{row.mean_l_res:.4f} | {row.mean_interaction:+.4f} | "
                f"{row.best_multiplier_refined:.2f} | {row.analytical_loss_vs_best:.4f} | "
                f"{'yes' if row.analytical_noninferior else 'n/a' if pair_count < 2 else 'no'} |")
    path = run_dir / "sigma_robustness_results.md"
    atomic_text(path, "\n".join(lines) + "\n")
    return path


def _task_token(config: BenchmarkConfig, pair: StylePair, hrir: HrirConfiguration) -> str:
    settings = asdict(config.sigma_robustness)
    for key in ("workers", "bootstrap_samples", "bootstrap_seed", "enabled", "practical_margin"):
        settings.pop(key, None)
    payload = {"pair": pair, "hrir": hrir, "seed": config.seed, "audio": config.audio,
               "spatial": config.spatial, "gain": config.attention.maximum_gain_db,
               "coarseness": config.sigma_intelligibility.mbstoi_grid_coarseness,
               "settings": settings,
               "implementation": implementation("sigma_robustness", "metrics", "spatial",
                                                "datasets", "oracles", "attention")}
    return f"{pair.pair_id}__{hrir.label.replace(':', '_')}__{fingerprint(payload)[:16]}"


def run_sigma_robustness(config: BenchmarkConfig, run_dir: Path,
                         metric: MbstoiFunction = mbstoi_score) -> tuple[Path, ...]:
    if not config.sigma_robustness.enabled:
        raise ValueError("sigma_robustness.enabled is false")
    configure_cache(run_dir)
    pairs = robustness_pairs(config)
    checkpoint_dir = run_dir / "checkpoints" / "sigma_robustness"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    parts: list[pd.DataFrame] = []
    # One task per (HRIR, style pair, separation) so that small local runs still
    # use every core; the checkpoint token includes the single separation.
    pending: list[tuple[BenchmarkConfig, StylePair, HrirConfiguration, Path]] = []
    for hrir in config.spatial_envelope.hrir_configurations:
        for pair in pairs:
            for separation in config.sigma_robustness.source_separations_deg:
                task_config = replace(config, sigma_robustness=replace(
                    config.sigma_robustness, source_separations_deg=(separation,)))
                path = checkpoint_dir / (f"{_task_token(task_config, pair, hrir)}"
                                         f"__sep{separation:g}.csv")
                if path.is_file():
                    parts.append(pd.read_csv(path))
                else:
                    pending.append((task_config, pair, hrir, path))
    workers = config.sigma_robustness.workers or min(8, os.cpu_count() or 1, max(len(pending), 1))
    LOGGER.info("sigma robustness: %d dyads, %d style conditions, %d HATS, %d tasks pending, "
                "%d MBSTOI calls per pair/HATS, workers=%d",
                len({p.pair_id for p in pairs}), len(pairs),
                len(config.spatial_envelope.hrir_configurations), len(pending),
                mbstoi_call_count(config), workers)
    if workers > 1 and metric is mbstoi_score and len(pending) > 1:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            futures = {executor.submit(evaluate_robustness_pair, task_config, pair, hrir): path
                       for task_config, pair, hrir, path in pending}
            for done, future in enumerate(as_completed(futures), start=1):
                frame = future.result()
                atomic_csv(frame, futures[future])
                parts.append(frame)
                LOGGER.info("sigma robustness [%d/%d] %s", done, len(pending), futures[future].stem)
    else:
        for done, (task_config, pair, hrir, path) in enumerate(pending, start=1):
            frame = evaluate_robustness_pair(task_config, pair, hrir, metric)
            atomic_csv(frame, path)
            parts.append(frame)
            LOGGER.info("sigma robustness [%d/%d] %s", done, len(pending), path.stem)

    trials = pd.concat(parts, ignore_index=True)
    pair_scores = integrate_pair_scores(trials)
    ranking, surface = summarize_robustness(pair_scores, config)
    metrics_dir = run_dir / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    outputs = (metrics_dir / "sigma_robustness_trials.csv",
               metrics_dir / "sigma_robustness_pair_scores.csv",
               metrics_dir / "sigma_robustness_ranking.csv",
               metrics_dir / "sigma_robustness_surface.csv")
    for frame, path in zip((trials, pair_scores, ranking, surface), outputs, strict=True):
        atomic_csv(frame, path)
    write_comparison_groups(config, surface, metrics_dir / "sigma_robustness_comparison_groups.csv")
    pair_count = len({p.pair_id for p in pairs})
    report = write_report(run_dir, surface, config, pair_count)
    atomic_text(run_dir / "sigma_robustness_summary.json", json.dumps({
        "scope": "model-based (MBSTOI) robustness of the analytical sigma policy; not a listening test",
        "signal_model": "direct + (g_T - 1) xhat_T + (g_I - 1) xhat_I; xhat = delayed source + kappa * other",
        "independent_dyads": pair_count,
        "style_conditions": len(pairs),
        "settings": json.loads(json.dumps(asdict(config.sigma_robustness), default=str)),
        "mbstoi_calls_per_task": mbstoi_call_count(config),
        "outputs": [str(p.relative_to(run_dir)) for p in (*outputs, report)],
    }, indent=2, default=str))
    return (*outputs, report)
