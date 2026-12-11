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
``xhat_T = x_T[n - tau] + kappa x_I[n - tau]`` (and symmetrically for xhat_I),
``g = 10^(G a / 20)`` and ``a = exp(-Delta^2 / (2 sigma^2))``. The gain ceiling
G may be swept (``maximum_gains_db``); an optional reinforcement-only oracle
drops the direct path ``x_T + x_I`` at the frozen ceiling. MBSTOI always uses
the clean target on the direct-path clock as reference.
Head orientation spans the common target-nearest interval, as in Experiment III,
so sigma matters through off-axis orientations and not only at alignment.
The empirical best multiplier is a reference, never an operational lookup table.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import multiprocessing
import os
import threading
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
from .sigma_intelligibility import StylePair, _head_angle_grid, _ProgressBar, select_ears_style_pairs
from .spatial import load_hrir, render_binaural, unique_mirrored_sides, wrap_degrees
from .statistics import write_comparison_groups


LOGGER = logging.getLogger("aar_benchmark.sigma_robustness")
MbstoiFunction = Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int, int], float]
CONDITIONS = ["estimate_delay_ms", "separator_sdr_db"]
CELL = ["hats", "microphone", "hrir_configuration", "source_separation_deg",
        "maximum_gain_db", "direct_path", *CONDITIONS]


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


def head_angles(settings: Any, separation_deg: float) -> np.ndarray:
    """Head yaws evaluated for one separation: the [-D/2, D/2] grid, or 0 alone."""
    if getattr(settings, "head_angle_mode", "integrate") == "target":
        return np.asarray([0.0])
    return _head_angle_grid(separation_deg, settings.head_angle_step_deg)


def sigma_candidates(separation_deg: float, multipliers: tuple[float, ...],
                     absolute_deg: tuple[float, ...] = ()) -> dict[float, float]:
    """Multiplier -> sigma (deg); absolute widths are keyed by sigma / analytical."""
    analytical = analytical_optimal_sigma_deg(separation_deg)
    candidates = {float(m): float(m * analytical) for m in multipliers}
    for sigma in absolute_deg:
        candidates.setdefault(float(sigma) / analytical, float(sigma))
    return dict(sorted(candidates.items()))


def gain_conditions(config: BenchmarkConfig) -> list[tuple[float, bool]]:
    """(maximum gain G in dB, direct path present) for every rendered output."""
    settings = config.sigma_robustness
    base = float(config.attention.maximum_gain_db)
    conditions = [(float(g), True) for g in (settings.maximum_gains_db or (base,))]
    if settings.include_reinforcement_only:
        conditions.append((base, False))
    return conditions


def sigma_star_for(settings: Any, separation_deg: float) -> dict[float, float] | None:
    """tau (ms) -> sigma* (deg) at one separation, or None without a sigma* table."""
    table = getattr(settings, "sigma_star_deg", ())
    if not table:
        return None
    star = {float(delay): float(sigma) for sep, delay, sigma in table
            if np.isclose(float(sep), float(separation_deg))}
    missing = [d for d in settings.estimate_delays_ms if float(d) not in star]
    if missing:
        raise ValueError(f"sigma* missing at {separation_deg:g} deg for tau = {missing} ms")
    return star


def select_sigma_star(pair_scores: pd.DataFrame, maximum_gain_db: float,
                      practical_margin: float = 0.01) -> pd.DataFrame:
    """sigma*(separation, tau) maximising the angular-mean Delta MBSTOI vs UNPROC.

    Uses the absolute sigma grid of a sigma-robustness run (widths present at
    every separation), direct path, ideal separation and gain ceiling G; the
    mean is over the run's dyads (styles averaged within dyad). A winner at the
    smallest grid width is flagged ``at_grid_minimum``; it is also flagged
    ``no_reinforcement`` when its mean benefit over UNPROC is below the practical
    margin: the grid optimum is then to (almost) not reinforce, not a meaningful
    width. (At small separations the grid minimum can be a genuine optimum.)
    """
    frame = pair_scores.copy()
    if "sigma_policy" in frame:
        frame = frame.loc[frame["sigma_policy"].fillna("grid") == "grid"]
    direct = frame["direct_path"].astype(str).str.lower().isin(["true", "1", "1.0"])
    frame = frame.loc[direct & np.isclose(frame["maximum_gain_db"], maximum_gain_db)
                      & np.isinf(frame["separator_sdr_db"])].copy()
    if frame.empty:
        raise ValueError(f"no ideal-separation rows at G = {maximum_gain_db:g} dB for sigma* selection")
    frame["sigma_key"] = frame["sigma_deg"].round(6)
    per_separation = frame.groupby("source_separation_deg")["sigma_key"].apply(set)
    common = set.intersection(*per_separation)
    if len(common) < 2:
        raise ValueError("sigma* selection needs an absolute sigma grid (sigma_values_deg)")
    frame = frame.loc[frame["sigma_key"].isin(common)]
    frame["delta"] = frame["angular_mean_mbstoi"] - frame["angular_mean_mbstoi_unprocessed"]
    frame["dyad"] = frame["pair_id"].astype(str).str.rsplit("_", n=1).str[-1]
    dyads = frame.groupby(["dyad", "source_separation_deg", "estimate_delay_ms", "sigma_key"],
                          as_index=False)["delta"].mean()
    means = dyads.groupby(["source_separation_deg", "estimate_delay_ms", "sigma_key"])["delta"].mean()
    grid_minimum = min(common)
    rows = []
    for (separation, delay), curve in means.groupby(level=[0, 1]):
        curve = curve.droplevel([0, 1])
        sigma = float(curve.idxmax())
        rows.append({"source_separation_deg": float(separation), "estimate_delay_ms": float(delay),
                     "sigma_star_deg": sigma, "mean_delta_vs_unprocessed": float(curve.max()),
                     "grid_minimum_deg": float(grid_minimum),
                     "at_grid_minimum": bool(np.isclose(sigma, grid_minimum)),
                     "no_reinforcement": bool(np.isclose(sigma, grid_minimum)
                                              and float(curve.max()) < practical_margin),
                     "maximum_gain_db": float(maximum_gain_db),
                     "selection_pair_ids": ";".join(sorted(frame["pair_id"].astype(str).unique()))})
    return pd.DataFrame(rows)


def evaluate_robustness_pair(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_configuration: HrirConfiguration,
    metric: MbstoiFunction = mbstoi_score,
    progress: Callable[[int], None] | None = None,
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
    conditions = gain_conditions(config)

    def score(reference: np.ndarray, output: np.ndarray) -> float:
        """MBSTOI with the clean target on the direct-path clock as reference."""
        value = float(metric(reference[:, 0], reference[:, 1], output[:, 0], output[:, 1],
                             rate, coarseness))
        if progress is not None:
            progress(1)
        return value

    def rendered(mono: np.ndarray, relative_deg: float) -> np.ndarray:
        requested = -relative_deg if config.spatial.positive_azimuth_direction == "right" else relative_deg
        selection = hrir.select(requested, config.spatial.elevation_deg)
        return render_binaural(mono, selection.impulse_responses)[:count]

    rows: list[dict[str, Any]] = []
    for separation_deg in settings.source_separations_deg:
        candidates = sigma_candidates(separation_deg, settings.sigma_multipliers,
                                      getattr(settings, "sigma_values_deg", ()))
        analytical = analytical_optimal_sigma_deg(separation_deg)
        star = sigma_star_for(settings, separation_deg)
        for head_yaw_deg in head_angles(settings, separation_deg):
            for side in unique_mirrored_sides(separation_deg, settings.interferer_sides):
                interferer_azimuth = float(side * separation_deg)
                target = rendered(target_mono, float(wrap_degrees(0.0 - head_yaw_deg)))
                interferer = rendered(interferer_mono, float(wrap_degrees(interferer_azimuth - head_yaw_deg)))
                direct = target + interferer
                unprocessed = score(target, direct)
                for delay_ms in settings.estimate_delays_ms:
                    delay_samples = int(round(delay_ms * rate / 1000.0))
                    for sdr_db in settings.leakage_sdr_db:
                        estimate_t, estimate_i = oracle_estimates(target, interferer, delay_samples, sdr_db)
                        widths = [(m, sd, "grid") for m, sd in candidates.items()]
                        if star is not None and float(delay_ms) in star:
                            widths.append((star[float(delay_ms)] / analytical,
                                           star[float(delay_ms)], "sigma_star"))
                        for multiplier, sigma_deg, sigma_policy in widths:
                            for maximum_gain, direct_path in conditions:
                                g_t = gaussian_attention_gain(0.0, float(head_yaw_deg), sigma_deg,
                                                              maximum_gain)[2]
                                g_i = gaussian_attention_gain(interferer_azimuth, float(head_yaw_deg),
                                                              sigma_deg, maximum_gain)[2]
                                if direct_path:
                                    output = reinforce_scene(direct, estimate_t, estimate_i, g_t, g_i)
                                else:
                                    output = (g_t - 1.0) * estimate_t + (g_i - 1.0) * estimate_i
                                rows.append({
                                    "pair_id": pair.pair_id, "speech_style": pair.style,
                                    "hats": hrir_configuration.hats,
                                    "microphone": hrir_configuration.microphone,
                                    "hrir_configuration": hrir_configuration.label,
                                    "source_separation_deg": float(separation_deg),
                                    "head_yaw_deg": float(head_yaw_deg), "interferer_side": side,
                                    "estimate_delay_ms": float(delay_ms),
                                    "separator_sdr_db": float(sdr_db),
                                    "maximum_gain_db": float(maximum_gain),
                                    "direct_path": bool(direct_path),
                                    "target_gain_db": float(20.0 * np.log10(g_t)),
                                    "sigma_multiplier": multiplier, "sigma_deg": sigma_deg,
                                    "sigma_policy": sigma_policy,
                                    "analytical_sigma_deg": analytical,
                                    "mbstoi": score(target, output),
                                    "mbstoi_unprocessed": unprocessed,
                                })
    return pd.DataFrame(rows)


def mbstoi_call_count(config: BenchmarkConfig) -> int:
    s = config.sigma_robustness
    total = 0
    for separation in s.source_separations_deg:
        widths = len(sigma_candidates(separation, s.sigma_multipliers, s.sigma_values_deg))
        conditions = len(s.leakage_sdr_db) * widths * len(gain_conditions(config))
        per_angle = 1 + len(s.estimate_delays_ms) * conditions
        if s.sigma_star_deg:
            per_angle += len(s.estimate_delays_ms) * len(s.leakage_sdr_db) * len(gain_conditions(config))
        angles = len(head_angles(s, separation))
        total += angles * len(unique_mirrored_sides(separation, s.interferer_sides)) * per_angle
    return total


def integrate_pair_scores(trials: pd.DataFrame) -> pd.DataFrame:
    """Average sides and styles within dyad at each angle, then angular mean."""
    if "sigma_policy" not in trials:
        trials = trials.assign(sigma_policy="grid")
    trials = trials.assign(sigma_policy=trials["sigma_policy"].fillna("grid"))
    keys = ["pair_id", *CELL, "sigma_policy", "sigma_multiplier", "sigma_deg"]
    metrics = ["mbstoi", "mbstoi_unprocessed"]
    angular = trials.groupby([*keys, "head_yaw_deg"], as_index=False, dropna=False).agg(
        **{c: (c, "mean") for c in metrics},
        speech_style_count=("speech_style", "nunique"))
    rows = []
    for values, group in angular.groupby(keys, sort=True, dropna=False):
        ordered = group.sort_values("head_yaw_deg")
        angles = ordered["head_yaw_deg"].to_numpy(dtype=float)
        width = float(angles[-1] - angles[0])
        if len(angles) > 1 and width <= 0:
            raise ValueError("angular integration requires distinct head angles")
        row = {**dict(zip(keys, values, strict=True)),
               "head_angle_count": len(angles),
               "speech_style_count": int(ordered["speech_style_count"].max())}
        for column in metrics:
            # One angle (head static on the target): the value itself, no mean.
            row[f"angular_mean_{column}"] = (float(ordered[column].iloc[0]) if len(angles) == 1
                                             else float(trapezoid(ordered[column], angles) / width))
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


def summarize_robustness(pair_scores: pd.DataFrame, config: BenchmarkConfig) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Width ranking per impairment cell and the impairment surface at the analytical width."""
    settings = config.sigma_robustness
    margin = settings.practical_margin
    samples = settings.bootstrap_samples
    seed = settings.bootstrap_seed
    processed, unprocessed = "angular_mean_mbstoi", "angular_mean_mbstoi_unprocessed"
    tag = ""
    if "sigma_policy" in pair_scores:
        # sigma* rows are a separate policy, read directly by the figures.
        pair_scores = pair_scores.loc[pair_scores["sigma_policy"].fillna("grid") == "grid"]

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
    # is computed at the same gain ceiling G and direct-path condition:
    #   delta_vs_unprocessed = MBSTOI(cell) - MBSTOI(UNPROC)
    #   loss_delay           = MBSTOI(ORACLE0) - MBSTOI(tau, ideal separation)
    #   loss_leakage         = MBSTOI(tau, ideal separation) - MBSTOI(cell)
    # so that MBSTOI(ORACLE0) - MBSTOI(UNPROC) = delta + loss_delay + loss_leakage
    # (telescoping identity: arithmetic consistency, not independent causes).
    policy = pair_scores.loc[np.isclose(pair_scores["sigma_multiplier"], 1.0)].copy()
    policy["q"] = policy[processed]
    policy["q_unprocessed"] = policy[unprocessed]
    base_cols = ["pair_id", "hrir_configuration", "source_separation_deg", "maximum_gain_db", "direct_path"]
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
    policy["delta_vs_unprocessed"] = policy["q"] - policy["q_unprocessed"]
    policy["loss_delay"] = policy["ideal_mbstoi"] - policy["delay_only_mbstoi"]
    policy["loss_leakage"] = policy["delay_only_mbstoi"] - policy["q"]
    marginal = policy.set_index([*base_cols, *CONDITIONS])["loss_vs_ideal"]

    def single(row: Any, delay: float, sdr: float) -> float:
        key = (row.pair_id, row.hrir_configuration, row.source_separation_deg,
               row.maximum_gain_db, row.direct_path, delay, sdr)
        return float(marginal.get(key, math.nan))

    policy["interaction"] = [
        (row.loss_vs_ideal - single(row, row.estimate_delay_ms, math.inf)
         - single(row, 0.0, row.separator_sdr_db))
        if row.estimate_delay_ms > 0 and np.isfinite(row.separator_sdr_db) else 0.0
        for row in policy.itertuples()
    ]
    surface_rows = []
    for keys, cell in policy.groupby(CELL, sort=True, dropna=False):
        row = dict(zip(CELL, keys, strict=True))
        row["speech_pair_count"] = int(cell["pair_id"].nunique())
        row["mean_mbstoi"] = float(np.nanmean(cell["q"]))
        row["mean_mbstoi_unprocessed"] = float(np.nanmean(cell["q_unprocessed"]))
        for metric_name in ("loss_vs_ideal", "delta_vs_unprocessed", "loss_delay", "loss_leakage",
                            "interaction"):
            values = cell[metric_name].to_numpy(dtype=float)
            low, high = _interval(values, samples, f"{seed}:surface:{metric_name}:{keys}{tag}")
            row[f"mean_{metric_name}"] = float(np.nanmean(values))
            row[f"ci95_low_{metric_name}"] = low
            row[f"ci95_high_{metric_name}"] = high
        row["positive_benefit_dyads"] = int((cell["delta_vs_unprocessed"] > 0).sum())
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


def _fmt_sdr(value: float) -> str:
    return "ideal" if math.isinf(value) else f"{value:g}"


def _fmt_gain(gain: float, direct_path: bool) -> str:
    return f"{gain:g}" if direct_path else f"{gain:g} (reinforcement only)"


def write_report(run_dir: Path, surface: pd.DataFrame, config: BenchmarkConfig, pair_count: int) -> Path:
    settings = config.sigma_robustness
    lines = [
        "# Sigma Robustness Under Estimate Delay, Leakage And Gain Ceiling",
        "",
        f"Dyads: {pair_count} (styles averaged within dyad). Sigma candidates are",
        f"multipliers {list(settings.sigma_multipliers)} of the analytical circular optimum.",
        "Head orientation spans the target-nearest interval and MBSTOI is integrated over it.",
        "Output: y = x + sum (g_i - 1) xhat_i[n - tau], g = 10^(G a / 20). G is the gain",
        "ceiling in dB; `reinforcement only` removes the direct path x at the frozen G.",
        "MBSTOI reference: clean target on the direct-path clock, for every condition.",
        "Delta vs UNPROC = MBSTOI - MBSTOI(UNPROC); loss from delay = MBSTOI(ORACLE0) -",
        "MBSTOI(tau, ideal separation); loss from leakage = MBSTOI(tau, ideal separation) - MBSTOI.",
        "MBSTOI(ORACLE0) - MBSTOI(UNPROC) = delta + loss from delay + loss from leakage (telescoping).",
        f"Paired noninferiority uses a dyad bootstrap and margin {settings.practical_margin:g};",
        "with fewer than two dyads intervals are undefined and noninferiority is not claimed.",
        "Model prediction, not a listening test.",
        "",
        "| HATS/mic | Sep. (deg) | G (dB) | Estimate delay (ms) | Leakage SDR (dB) | Delta MBSTOI vs UNPROC | Dyads > 0 | Loss from delay | Loss from leakage | Interaction | Best sigma / analytical | Analytical loss vs best | Noninferior |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for row in surface.sort_values(["hrir_configuration", "source_separation_deg", "direct_path",
                                    "maximum_gain_db", "estimate_delay_ms", "separator_sdr_db"],
                                   ascending=[True, True, False, True, True, False]).itertuples():
        lines.append(
            f"| {row.hrir_configuration} | {row.source_separation_deg:g} | "
            f"{_fmt_gain(row.maximum_gain_db, row.direct_path)} | {row.estimate_delay_ms:g} | "
            f"{_fmt_sdr(row.separator_sdr_db)} | {row.mean_delta_vs_unprocessed:+.4f} | "
            f"{row.positive_benefit_dyads}/{row.speech_pair_count} | {row.mean_loss_delay:.4f} | "
            f"{row.mean_loss_leakage:.4f} | {row.mean_interaction:+.4f} | "
            f"{row.best_multiplier_refined:.2f} | {row.analytical_loss_vs_best:.4f} | "
            f"{'yes' if row.analytical_noninferior else 'n/a' if pair_count < 2 else 'no'} |")
    path = run_dir / "sigma_robustness_results.md"
    atomic_text(path, "\n".join(lines) + "\n")
    return path


def _task_token(config: BenchmarkConfig, pair: StylePair, hrir: HrirConfiguration) -> str:
    settings = asdict(config.sigma_robustness)
    for key in ("workers", "bootstrap_samples", "bootstrap_seed", "enabled", "practical_margin"):
        settings.pop(key, None)
    if settings.get("head_angle_mode") == "integrate":
        settings.pop("head_angle_mode")  # keeps checkpoints of earlier runs valid
    payload = {"pair": pair, "hrir": hrir, "seed": config.seed, "audio": config.audio,
               "spatial": config.spatial, "gain": config.attention.maximum_gain_db,
               "coarseness": config.sigma_intelligibility.mbstoi_grid_coarseness,
               "settings": settings,
               "implementation": implementation("sigma_robustness", "metrics", "spatial",
                                                "datasets", "oracles", "attention")}
    return f"{pair.pair_id}__{hrir.label.replace(':', '_')}__{fingerprint(payload)[:16]}"


def _evaluate_task(config: BenchmarkConfig, pair: StylePair, hrir: HrirConfiguration,
                   queue: Any) -> pd.DataFrame:
    """Worker entry point: reports every MBSTOI call to the parent progress bar."""
    return evaluate_robustness_pair(config, pair, hrir, progress=queue.put)


def _consume_progress(queue: Any, progress: _ProgressBar) -> None:
    while True:
        increment = queue.get()
        if increment is None:
            break
        progress.update(int(increment))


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
    label = run_dir.name if run_dir.name != run_dir.parent.name else "sigma robustness"
    progress = (_ProgressBar(sum(mbstoi_call_count(task_config) for task_config, *_ in pending),
                             label=f"MBSTOI {label}") if pending else None)
    try:
        if workers > 1 and metric is mbstoi_score and len(pending) > 1:
            with multiprocessing.Manager() as manager:
                queue = manager.Queue()
                thread = threading.Thread(target=_consume_progress, args=(queue, progress), daemon=True)
                thread.start()
                try:
                    with ProcessPoolExecutor(max_workers=workers) as executor:
                        futures = {executor.submit(_evaluate_task, task_config, pair, hrir, queue): path
                                   for task_config, pair, hrir, path in pending}
                        for done, future in enumerate(as_completed(futures), start=1):
                            frame = future.result()
                            atomic_csv(frame, futures[future])
                            parts.append(frame)
                            LOGGER.debug("sigma robustness [%d/%d] %s", done, len(pending),
                                         futures[future].stem)
                finally:
                    queue.put(None)
                    thread.join()
        else:
            for done, (task_config, pair, hrir, path) in enumerate(pending, start=1):
                frame = evaluate_robustness_pair(task_config, pair, hrir, metric,
                                                 progress.update if progress is not None else None)
                atomic_csv(frame, path)
                parts.append(frame)
                LOGGER.debug("sigma robustness [%d/%d] %s", done, len(pending), path.stem)
    finally:
        if progress is not None:
            progress.close()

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
        "signal_model": "direct + (g_T - 1) xhat_T + (g_I - 1) xhat_I; xhat = delayed source + kappa * other; g = 10^(G a / 20)",
        "mbstoi_reference": "clean target on the direct-path clock",
        "independent_dyads": pair_count,
        "style_conditions": len(pairs),
        "settings": json.loads(json.dumps(asdict(config.sigma_robustness), default=str)),
        "mbstoi_calls_per_task": mbstoi_call_count(config),
        "outputs": [str(p.relative_to(run_dir)) for p in (*outputs, report)],
    }, indent=2, default=str))
    return (*outputs, report)


def sigma_star_cross_validation(pair_scores: pd.DataFrame, maximum_gain_db: float) -> pd.DataFrame:
    """Leave-one-dyad-out check of the MBSTOI-best width (no new simulation).

    For every held-out dyad, separation and tau, sigma* is the width of the
    absolute grid that maximises the mean angular-mean ΔMBSTOI vs. UNPROC over
    the *other* dyads; the held-out dyad is then scored at that width, at the
    in-sample sigma* (selected on all dyads, optimistic) and at the analytical
    width (fixed a priori, sigma = 0.4 Δ with the circular correction). Only the
    ideal-separation, direct-path rows at the gain ceiling G are used.
    """
    frame = pair_scores.copy()
    if "sigma_policy" in frame:
        frame = frame.loc[frame["sigma_policy"].fillna("grid") == "grid"]
    direct = frame["direct_path"].astype(str).str.lower().isin(["true", "1", "1.0"])
    frame = frame.loc[direct & np.isclose(frame["maximum_gain_db"], maximum_gain_db)
                      & np.isinf(frame["separator_sdr_db"])].copy()
    frame["delta"] = frame["angular_mean_mbstoi"] - frame["angular_mean_mbstoi_unprocessed"]
    frame["dyad"] = frame["pair_id"].astype(str)
    frame["sigma_key"] = frame["sigma_deg"].round(6)
    analytical = frame.loc[np.isclose(frame["sigma_multiplier"], 1.0)]
    common = set.intersection(*frame.groupby("source_separation_deg")["sigma_key"].apply(set))
    grid = frame.loc[frame["sigma_key"].isin(common)]
    if len(common) < 2 or grid["dyad"].nunique() < 3:
        raise ValueError("cross-validation needs an absolute sigma grid and at least three dyads")
    per_dyad = grid.groupby(["source_separation_deg", "estimate_delay_ms", "sigma_key", "dyad"])["delta"].mean()
    analytic = analytical.groupby(["source_separation_deg", "estimate_delay_ms", "dyad"]).agg(
        delta=("delta", "mean"), sigma=("sigma_deg", "first"))
    rows = []
    for (separation, delay), cell in per_dyad.groupby(level=[0, 1]):
        table = cell.droplevel([0, 1]).unstack("dyad")  # sigma x dyad
        in_sample = float(table.mean(axis=1).idxmax())
        for dyad in table.columns:
            chosen = float(table.drop(columns=dyad).mean(axis=1).idxmax())
            reference = analytic.loc[(separation, delay, dyad)]
            rows.append({"source_separation_deg": float(separation), "estimate_delay_ms": float(delay),
                         "held_out_dyad": dyad, "sigma_star_lodo_deg": chosen,
                         "sigma_star_in_sample_deg": in_sample, "analytical_sigma_deg": float(reference["sigma"]),
                         "delta_at_lodo_sigma": float(table.loc[chosen, dyad]),
                         "delta_at_in_sample_sigma": float(table.loc[in_sample, dyad]),
                         "delta_at_analytical_sigma": float(reference["delta"]),
                         "delta_at_held_out_best": float(table[dyad].max())})
    result = pd.DataFrame(rows)
    result["lodo_minus_analytical"] = result["delta_at_lodo_sigma"] - result["delta_at_analytical_sigma"]
    return result
