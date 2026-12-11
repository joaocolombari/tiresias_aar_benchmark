from __future__ import annotations

import hashlib
import json
import logging
import math
import multiprocessing
import os
import threading
from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

from .datasets import load_speech_segment
from .metrics import mbstoi_score
from .models import BenchmarkConfig, HrirConfiguration
from .sigma_experiment import analytical_optimal_sigma_deg
from .sigma_intelligibility import _ProgressBar, StylePair, select_ears_style_pairs
from .spatial import HrirDatabase, render_binaural, unique_mirrored_sides, wrap_degrees
from .spatial import load_hrir
from .provenance import atomic_csv, atomic_text, configure_cache, fingerprint, scientific_payload
from .statistics import write_comparison_groups


EPS = 1e-12
CHECKPOINT_SCHEMA_VERSION = 2
LOGGER = logging.getLogger("aar_benchmark.system_requirements")
MbstoiFunction = Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int, int], float]
ProgressFunction = Callable[[int], None]


def _policy_sigma_deg(config: BenchmarkConfig, separation_deg: float) -> float:
    return analytical_optimal_sigma_deg(separation_deg)


def control_duration_s(config: BenchmarkConfig, separation: float, velocity: float) -> float:
    minimum = config.system_requirements.evaluation_duration_s
    if not config.system_requirements.complete_cycles:
        return minimum
    period = 2.0 * separation / velocity
    return max(1, math.ceil(minimum / period - 1e-12)) * period


def control_speech(config: BenchmarkConfig, pair: StylePair, separation: float,
                   velocity: float) -> tuple[np.ndarray, np.ndarray]:
    duration = control_duration_s(config, separation, velocity)
    if config.system_requirements.complete_cycles:
        # A common natural master window keeps normalization and starting sample
        # fixed across velocities, sides, delays and MBSTOI/HASPI.
        master = max(control_duration_s(config, d, v)
                     for d in config.system_requirements.source_separations_deg
                     for v in config.system_requirements.angular_velocities_deg_s)
        count = round(duration * config.audio.sample_rate_hz)
        return (load_speech_segment(pair.target, config, master)[:count],
                load_speech_segment(pair.interferer, config, master)[:count])
    count = round(duration * config.audio.sample_rate_hz)
    return (load_speech_segment(pair.target, config)[:count],
            load_speech_segment(pair.interferer, config)[:count])


def triangle_head_trajectory(
    sample_count: int,
    sample_rate_hz: int,
    half_width_deg: float,
    angular_velocity_deg_s: float,
) -> np.ndarray:
    if sample_count < 1 or sample_rate_hz < 1:
        raise ValueError("sample count and sample rate must be positive")
    if half_width_deg <= 0 or angular_velocity_deg_s <= 0:
        raise ValueError("trajectory width and velocity must be positive")
    distance = (
        np.arange(sample_count, dtype=np.float64)
        * angular_velocity_deg_s
        / sample_rate_hz
    ) % (4.0 * half_width_deg)
    return np.where(
        distance <= 2.0 * half_width_deg,
        -half_width_deg + distance,
        3.0 * half_width_deg - distance,
    )


def delayed_control(control: np.ndarray, delay_samples: int) -> np.ndarray:
    if delay_samples < 0:
        raise ValueError("delay_samples must be non-negative")
    if delay_samples == 0:
        return np.asarray(control, dtype=np.float64).copy()
    output = np.empty_like(control, dtype=np.float64)
    output[:delay_samples] = control[0]
    if delay_samples < len(control):
        output[delay_samples:] = control[:-delay_samples]
    return output


def _gain_vector(
    source_azimuth_deg: float,
    head_yaw_deg: np.ndarray,
    sigma_deg: float,
    maximum_gain_db: float,
) -> np.ndarray:
    angular_error = np.abs(wrap_degrees(source_azimuth_deg - head_yaw_deg))
    attention = np.exp(-(angular_error**2) / (2.0 * sigma_deg**2))
    return 10.0 ** ((maximum_gain_db * attention) / 20.0)


def _fit_length(signal: np.ndarray, length: int) -> np.ndarray:
    if len(signal) >= length:
        return signal[:length]
    return np.pad(signal, ((0, length - len(signal)), (0, 0)))


def render_dynamic_binaural(
    source: np.ndarray,
    hrir: HrirDatabase,
    source_world_azimuth_deg: float,
    head_yaw_deg: np.ndarray,
    elevation_deg: float,
    positive_azimuth_direction: str,
    interpolation_step_deg: float,
) -> np.ndarray:
    if source.ndim != 1 or len(source) != len(head_yaw_deg):
        raise ValueError("dynamic rendering needs one yaw value per mono sample")
    relative = np.asarray(
        wrap_degrees(source_world_azimuth_deg - head_yaw_deg), dtype=np.float64
    )
    if positive_azimuth_direction == "right":
        relative *= -1.0
    lower = np.floor(relative / interpolation_step_deg) * interpolation_step_deg
    upper = lower + interpolation_step_deg
    weight = (relative - lower) / interpolation_step_deg
    output = np.zeros((len(source), 2), dtype=np.float64)
    cache: dict[float, np.ndarray] = {}

    def rendered(angle: float) -> np.ndarray:
        key = float(angle)
        if key not in cache:
            selection = hrir.select(key, elevation_deg)
            cache[key] = _fit_length(
                render_binaural(source, selection.impulse_responses), len(source)
            )
        return cache[key]

    for angle in np.unique(lower):
        mask = np.isclose(lower, angle)
        output[mask] += (1.0 - weight[mask, None]) * rendered(float(angle))[mask]
    for angle in np.unique(upper):
        mask = np.isclose(upper, angle)
        output[mask] += weight[mask, None] * rendered(float(angle))[mask]
    return output


def _static_binaural(
    source: np.ndarray,
    hrir: HrirDatabase,
    azimuth_deg: float,
    config: BenchmarkConfig,
) -> np.ndarray:
    requested = -azimuth_deg if config.spatial.positive_azimuth_direction == "right" else azimuth_deg
    selection = hrir.select(requested, config.spatial.elevation_deg)
    return _fit_length(render_binaural(source, selection.impulse_responses), len(source))


def _mbstoi(
    target: np.ndarray,
    output: np.ndarray,
    config: BenchmarkConfig,
    metric: MbstoiFunction,
) -> float:
    return float(
        metric(
            target[:, 0],
            target[:, 1],
            output[:, 0],
            output[:, 1],
            config.audio.sample_rate_hz,
            config.sigma_intelligibility.mbstoi_grid_coarseness,
        )
    )


def _component_tir(target: np.ndarray, interferer: np.ndarray) -> float:
    return float(
        10.0
        * np.log10(
            (float(np.sum(target**2)) + EPS)
            / (float(np.sum(interferer**2)) + EPS)
        )
    )


def evaluate_control_pair(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_configuration: HrirConfiguration,
    metric: MbstoiFunction = mbstoi_score,
    progress: ProgressFunction | None = None,
) -> pd.DataFrame:
    settings = config.system_requirements
    sample_count = int(round(settings.evaluation_duration_s * config.audio.sample_rate_hz))
    mono_target = load_speech_segment(pair.target, config)[:sample_count]
    mono_interferer = load_speech_segment(pair.interferer, config)[:sample_count]
    sample_count = min(len(mono_target), len(mono_interferer))
    mono_target = mono_target[:sample_count]
    mono_interferer = mono_interferer[:sample_count]
    hrir = load_hrir(
        hrir_configuration.sofa_path,
        hrir_configuration.receiver_indices,
        config.audio.sample_rate_hz,
    )
    rows: list[dict[str, Any]] = []
    separation_count = len(settings.source_separations_deg)
    for separation_index, separation_deg in enumerate(
        settings.source_separations_deg, start=1
    ):
        LOGGER.info(
            "control %s %s: separation %d/%d (%g deg)",
            pair.pair_id,
            hrir_configuration.label,
            separation_index,
            separation_count,
            separation_deg,
        )
        sigma_deg = _policy_sigma_deg(config, separation_deg)
        half_width = separation_deg / 2.0
        for interferer_side in unique_mirrored_sides(
            separation_deg, settings.interferer_sides
        ):
            target_azimuth = 0.0
            interferer_azimuth = float(interferer_side * separation_deg)
            for velocity in settings.angular_velocities_deg_s:
                mono_target, mono_interferer = control_speech(config, pair, separation_deg, velocity)
                sample_count = min(len(mono_target), len(mono_interferer))
                yaw = triangle_head_trajectory(
                    sample_count,
                    config.audio.sample_rate_hz,
                    half_width,
                    velocity,
                )
                target = render_dynamic_binaural(
                    mono_target,
                    hrir,
                    target_azimuth,
                    yaw,
                    config.spatial.elevation_deg,
                    config.spatial.positive_azimuth_direction,
                    settings.dynamic_hrir_step_deg,
                )
                interferer = render_dynamic_binaural(
                    mono_interferer,
                    hrir,
                    interferer_azimuth,
                    yaw,
                    config.spatial.elevation_deg,
                    config.spatial.positive_azimuth_direction,
                    settings.dynamic_hrir_step_deg,
                )
                ideal_gain_target = _gain_vector(
                    target_azimuth,
                    yaw,
                    sigma_deg,
                    config.attention.maximum_gain_db,
                )
                ideal_gain_interferer = _gain_vector(
                    interferer_azimuth,
                    yaw,
                    sigma_deg,
                    config.attention.maximum_gain_db,
                )
                ideal_target_component = ideal_gain_target[:, None] * target
                ideal_interferer_component = ideal_gain_interferer[:, None] * interferer
                ideal_output = ideal_target_component + ideal_interferer_component
                ideal_mbstoi = _mbstoi(target, ideal_output, config, metric)
                if progress is not None:
                    progress(1)
                ideal_tir = _component_tir(
                    ideal_target_component, ideal_interferer_component
                )
                for delay_ms in settings.control_delays_ms:
                    delay_samples = int(
                        round(delay_ms * config.audio.sample_rate_hz / 1000.0)
                    )
                    delayed_yaw = delayed_control(yaw, delay_samples)
                    gain_target = _gain_vector(
                        target_azimuth,
                        delayed_yaw,
                        sigma_deg,
                        config.attention.maximum_gain_db,
                    )
                    gain_interferer = _gain_vector(
                        interferer_azimuth,
                        delayed_yaw,
                        sigma_deg,
                        config.attention.maximum_gain_db,
                    )
                    target_component = gain_target[:, None] * target
                    interferer_component = gain_interferer[:, None] * interferer
                    output = target_component + interferer_component
                    output_mbstoi = (
                        ideal_mbstoi
                        if np.isclose(delay_ms, 0.0)
                        else _mbstoi(target, output, config, metric)
                    )
                    if progress is not None and not np.isclose(delay_ms, 0.0):
                        progress(1)
                    output_tir = _component_tir(target_component, interferer_component)
                    rows.append(
                        {
                            "pair_id": pair.pair_id,
                            "speech_style": pair.style,
                            "hats": hrir_configuration.hats,
                            "microphone": hrir_configuration.microphone,
                            "hrir_configuration": hrir_configuration.label,
                            "source_separation_deg": separation_deg,
                            "sigma_deg": sigma_deg,
                            "interferer_side": interferer_side,
                            "angular_velocity_deg_s": velocity,
                            "control_delay_ms": delay_ms,
                            "duration_s": sample_count / config.audio.sample_rate_hz,
                            "complete_cycles": settings.complete_cycles,
                            "ideal_mbstoi": ideal_mbstoi,
                            "output_mbstoi": output_mbstoi,
                            "mbstoi_loss_vs_ideal_control": ideal_mbstoi - output_mbstoi,
                            "ideal_component_tir_db": ideal_tir,
                            "output_component_tir_db": output_tir,
                            "component_tir_loss_db": ideal_tir - output_tir,
                        }
                    )
    return pd.DataFrame(rows)


def evaluate_leakage_pair(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_configuration: HrirConfiguration,
    metric: MbstoiFunction = mbstoi_score,
    leakage_sdr_values: tuple[float, ...] | dict[float, tuple[float, ...]] | None = None,
    progress: ProgressFunction | None = None,
) -> pd.DataFrame:
    settings = config.system_requirements
    sample_count = int(round(settings.evaluation_duration_s * config.audio.sample_rate_hz))
    mono_target = load_speech_segment(pair.target, config)[:sample_count]
    mono_interferer = load_speech_segment(pair.interferer, config)[:sample_count]
    sample_count = min(len(mono_target), len(mono_interferer))
    mono_target = mono_target[:sample_count]
    mono_interferer = mono_interferer[:sample_count]
    hrir = load_hrir(
        hrir_configuration.sofa_path,
        hrir_configuration.receiver_indices,
        config.audio.sample_rate_hz,
    )
    rows: list[dict[str, Any]] = []
    separation_count = len(settings.source_separations_deg)
    for separation_index, separation_deg in enumerate(
        settings.source_separations_deg, start=1
    ):
        if isinstance(leakage_sdr_values, dict):
            active_sdr_values = leakage_sdr_values.get(float(separation_deg), ())
        else:
            active_sdr_values = leakage_sdr_values or settings.leakage_sdr_db
        if not active_sdr_values:
            continue
        LOGGER.info(
            "separator SDR %s %s: separation %d/%d (%g deg), %d SDR values",
            pair.pair_id,
            hrir_configuration.label,
            separation_index,
            separation_count,
            separation_deg,
            len(active_sdr_values),
        )
        sigma_deg = _policy_sigma_deg(config, separation_deg)
        for interferer_side in unique_mirrored_sides(
            separation_deg, settings.interferer_sides
        ):
            target = _static_binaural(mono_target, hrir, 0.0, config)
            interferer = _static_binaural(
                mono_interferer,
                hrir,
                float(interferer_side * separation_deg),
                config,
            )
            direct = target + interferer
            target_gain = float(
                _gain_vector(
                    0.0,
                    np.array([0.0]),
                    sigma_deg,
                    config.attention.maximum_gain_db,
                )[0]
            )
            interferer_gain = float(
                _gain_vector(
                    float(interferer_side * separation_deg),
                    np.array([0.0]),
                    sigma_deg,
                    config.attention.maximum_gain_db,
                )[0]
            )
            ideal_output = target_gain * target + interferer_gain * interferer
            ideal_mbstoi = _mbstoi(target, ideal_output, config, metric)
            if progress is not None:
                progress(1)
            unprocessed_mbstoi = _mbstoi(target, direct, config, metric)
            if progress is not None:
                progress(1)
            ideal_gain = ideal_mbstoi - unprocessed_mbstoi
            for leakage_sdr_db in active_sdr_values:
                leakage = (
                    0.0
                    if math.isinf(leakage_sdr_db)
                    else 10.0 ** (-leakage_sdr_db / 20.0)
                )
                estimate_target = target + leakage * interferer
                estimate_interferer = interferer + leakage * target
                output = (
                    direct
                    + (target_gain - 1.0) * estimate_target
                    + (interferer_gain - 1.0) * estimate_interferer
                )
                output_mbstoi = (
                    ideal_mbstoi
                    if math.isinf(leakage_sdr_db)
                    else _mbstoi(target, output, config, metric)
                )
                if progress is not None and not math.isinf(leakage_sdr_db):
                    progress(1)
                gain = output_mbstoi - unprocessed_mbstoi
                retention = gain / ideal_gain if abs(ideal_gain) > EPS else math.nan
                rows.append(
                    {
                        "pair_id": pair.pair_id,
                        "speech_style": pair.style,
                        "hats": hrir_configuration.hats,
                        "microphone": hrir_configuration.microphone,
                        "hrir_configuration": hrir_configuration.label,
                        "source_separation_deg": separation_deg,
                        "sigma_deg": sigma_deg,
                        "interferer_side": interferer_side,
                        "separator_sdr_db": leakage_sdr_db,
                        "unprocessed_mbstoi": unprocessed_mbstoi,
                        "ideal_mbstoi": ideal_mbstoi,
                        "output_mbstoi": output_mbstoi,
                        "mbstoi_loss_vs_ideal_separator": ideal_mbstoi - output_mbstoi,
                        "mbstoi_gain_over_unprocessed": gain,
                        "ideal_mbstoi_gain_over_unprocessed": ideal_gain,
                        "mbstoi_benefit_retention": retention,
                    }
                )
    return pd.DataFrame(rows)


def select_sdr_refinement_intervals(
    coarse_trials: pd.DataFrame,
    configured_values: tuple[float, ...],
) -> dict[float, tuple[float, ...]]:
    """Refine the finite-SDR interval with the largest mean MBSTOI-loss slope."""
    grouped = (
        coarse_trials.loc[np.isfinite(coarse_trials["separator_sdr_db"])]
        .groupby(["source_separation_deg", "separator_sdr_db"], as_index=False)[
            "mbstoi_loss_vs_ideal_separator"
        ]
        .mean()
    )
    available = sorted(
        {float(value) for value in configured_values if np.isfinite(value)},
        reverse=True,
    )
    refinement: dict[float, tuple[float, ...]] = {}
    for separation, group in grouped.groupby("source_separation_deg", sort=True):
        ordered = group.sort_values("separator_sdr_db", ascending=False)
        values = ordered["separator_sdr_db"].to_numpy(dtype=float)
        losses = ordered["mbstoi_loss_vs_ideal_separator"].to_numpy(dtype=float)
        if len(values) < 2:
            raise ValueError("coarse SDR refinement requires at least two finite values")
        slopes = np.abs(np.diff(losses) / np.diff(values))
        index = int(np.argmax(slopes))
        upper = max(values[index], values[index + 1])
        lower = min(values[index], values[index + 1])
        selected = tuple(value for value in available if lower < value < upper)
        if not selected:
            raise ValueError(
                f"no configured fine SDR values lie between {lower:g} and {upper:g} dB"
            )
        refinement[float(separation)] = selected
    return refinement


def _bootstrap_interval(values: np.ndarray, samples: int, seed: int) -> tuple[float, float]:
    values = values[np.isfinite(values)]
    if len(values) == 0:
        return math.nan, math.nan
    if len(values) == 1:
        return float(values[0]), float(values[0])
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(values), size=(samples, len(values)))
    means = values[indices].mean(axis=1)
    low, high = np.quantile(means, [0.025, 0.975])
    return float(low), float(high)


def _pair_average(frame: pd.DataFrame, condition_columns: list[str]) -> pd.DataFrame:
    group_columns = [
        "pair_id",
        "hats",
        "microphone",
        "hrir_configuration",
        "source_separation_deg",
        "sigma_deg",
        *condition_columns,
    ]
    numeric = [
        column
        for column in frame.columns
        if column not in group_columns and column != "interferer_side"
        and pd.api.types.is_numeric_dtype(frame[column])
    ]
    averaged = frame.groupby(group_columns, as_index=False, dropna=False)[numeric].mean()
    style_counts = (
        frame.groupby(group_columns, as_index=False, dropna=False)["speech_style"]
        .nunique()
        .rename(columns={"speech_style": "speech_style_count"})
    )
    return averaged.merge(style_counts, on=group_columns, validate="one_to_one")


def _summarize(
    pair_scores: pd.DataFrame,
    condition_columns: list[str],
    metrics: list[str],
    config: BenchmarkConfig,
) -> pd.DataFrame:
    group_columns = [
        "hats",
        "microphone",
        "hrir_configuration",
        "source_separation_deg",
        "sigma_deg",
        *condition_columns,
    ]
    rows: list[dict[str, Any]] = []
    for keys, group in pair_scores.groupby(group_columns, sort=True, dropna=False):
        row: dict[str, Any] = dict(zip(group_columns, keys, strict=True))
        row["speech_pair_count"] = int(group["pair_id"].nunique())
        for metric_name in metrics:
            values = group[metric_name].to_numpy(dtype=float)
            digest = hashlib.sha256(
                f"{config.system_requirements.bootstrap_seed}:{metric_name}:{keys}".encode()
            ).digest()
            seed = int.from_bytes(digest[:8], "little")
            low, high = _bootstrap_interval(
                values,
                config.system_requirements.bootstrap_samples,
                seed,
            )
            row[f"mean_{metric_name}"] = float(np.nanmean(values))
            row[f"median_{metric_name}"] = float(np.nanmedian(values))
            row[f"ci95_low_{metric_name}"] = low
            row[f"ci95_high_{metric_name}"] = high
        rows.append(row)
    return pd.DataFrame(rows)


def _checkpoint_token(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir: HrirConfiguration,
    kind: str = "control",
) -> str:
    digest = fingerprint(scientific_payload(config, pair, hrir, kind))[:16]
    return f"{pair.pair_id}__{hrir.label.replace(':', '_')}__{digest}"


def _evaluate_task(
    kind: str,
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_configuration: HrirConfiguration,
    fine_values_by_separation: dict[float, tuple[float, ...]] | None = None,
    progress_queue: Any | None = None,
) -> tuple[str, pd.DataFrame]:
    progress = progress_queue.put if progress_queue is not None else None
    if kind == "control":
        return kind, evaluate_control_pair(
            config, pair, hrir_configuration, progress=progress
        )
    if kind == "leakage_coarse":
        values = (
            config.system_requirements.leakage_sdr_db
            if config.system_requirements.separator_sdr_candidate_mode == "all"
            else config.system_requirements.coarse_leakage_sdr_db
        )
        return kind, evaluate_leakage_pair(
            config,
            pair,
            hrir_configuration,
            leakage_sdr_values=values,
            progress=progress,
        )
    if kind == "leakage_fine":
        if fine_values_by_separation is None:
            raise ValueError("fine SDR evaluation requires refinement intervals")
        return kind, evaluate_leakage_pair(
            config,
            pair,
            hrir_configuration,
            leakage_sdr_values=fine_values_by_separation,
            progress=progress,
        )
    raise ValueError(f"unknown system-requirements task: {kind}")


def _task_mbstoi_calls(
    kind: str,
    config: BenchmarkConfig,
    fine_values_by_separation: dict[float, tuple[float, ...]] | None,
) -> int:
    settings = config.system_requirements
    total = 0
    for separation_deg in settings.source_separations_deg:
        side_count = len(
            unique_mirrored_sides(separation_deg, settings.interferer_sides)
        )
        if kind == "control":
            calls_per_velocity = 1 + sum(
                not np.isclose(delay_ms, 0.0)
                for delay_ms in settings.control_delays_ms
            )
            total += side_count * len(settings.angular_velocities_deg_s) * calls_per_velocity
            continue
        if kind == "leakage_coarse":
            values = (
                settings.leakage_sdr_db
                if settings.separator_sdr_candidate_mode == "all"
                else settings.coarse_leakage_sdr_db
            )
        elif kind == "leakage_fine":
            values = (fine_values_by_separation or {}).get(float(separation_deg), ())
        else:
            raise ValueError(f"unknown system-requirements task: {kind}")
        total += side_count * (2 + sum(np.isfinite(value) for value in values))
    return int(total)


def _consume_progress(progress_queue: Any, progress: _ProgressBar) -> None:
    while True:
        increment = progress_queue.get()
        if increment is None:
            break
        progress.update(int(increment))


def _write_results_report(
    run_dir: Path,
    control_summary: pd.DataFrame,
    leakage_summary: pd.DataFrame,
    pair_count: int,
    pair_selection_mode: str,
) -> Path:
    if pair_selection_mode == "reuse_sigma_validation":
        scope = "LOCAL REPEATED-MEASURES PILOT - NOT AN INDEPENDENT TEST SET"
    else:
        scope = "SMOKE TEST - NOT FOR INFERENCE" if pair_count == 1 else "CONFIGURED CAMPAIGN"
    lines = [
        "# Control Path And Separator SDR Requirements",
        "",
        f"**Scope: {scope}.**",
        "",
        "Sigma follows the frozen circular analytical policy (approximately",
        "`sigma = 0.4 * source separation` through 120 degrees).",
        "Control-path delay changes only the orientation used by the gain controller;",
        "separator-SDR conditions use zero control and source-estimate delay.",
        "",
        "## Control Path",
        "",
        "Values are MBSTOI differences `instantaneous control - delayed control`.",
        "Negative values mean the delayed condition scored slightly higher for the",
        "available speech sample and are retained rather than clipped.",
        "",
        "| Separation (deg) | Velocity (deg/s) | Difference at maximum delay |",
        "|---:|---:|---:|",
    ]
    maximum_delay = float(control_summary["control_delay_ms"].max())
    selected_control = control_summary.loc[
        np.isclose(control_summary["control_delay_ms"], maximum_delay)
    ].sort_values(["source_separation_deg", "angular_velocity_deg_s"])
    for row in selected_control.itertuples():
        lines.append(
            f"| {row.source_separation_deg:g} | {row.angular_velocity_deg_s:g} | "
            f"{row.mean_mbstoi_loss_vs_ideal_control:.4f} |"
        )
    lines.extend(
        [
            "",
            "## Nominal Cross-Source Leakage SDR",
            "",
            "| Separation (deg) | Nominal leakage SDR (dB) | Loss vs. ideal | Gain over unprocessed |",
            "|---:|---:|---:|---:|",
        ]
    )
    representative = leakage_summary.loc[
        np.isinf(leakage_summary["separator_sdr_db"])
        | leakage_summary["separator_sdr_db"].isin([20.0, 10.0, 0.0])
    ].sort_values(["source_separation_deg", "separator_sdr_db"], ascending=[True, False])
    for row in representative.itertuples():
        sdr = "ideal" if math.isinf(row.separator_sdr_db) else f"{row.separator_sdr_db:g}"
        lines.append(
            f"| {row.source_separation_deg:g} | {sdr} | "
            f"{row.mean_mbstoi_loss_vs_ideal_separator:.4f} | "
            f"{row.mean_mbstoi_gain_over_unprocessed:.4f} |"
        )
    report_path = run_dir / "system_requirements_results.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path


def run_system_requirements(
    config: BenchmarkConfig,
    run_dir: Path,
    metric: MbstoiFunction = mbstoi_score,
    stage: str = "all",
) -> tuple[Path, ...]:
    if not config.system_requirements.enabled:
        raise ValueError("system_requirements.enabled is false")
    configure_cache(run_dir)
    # HASPI's prespecified values are mandatory, independent of the adaptive
    # MBSTOI interval. Add them to coarse before any expensive evaluation.
    if config.haspi_requirements.enabled:
        required = set(config.haspi_requirements.separator_sdr_db)
        config = replace(config, system_requirements=replace(
            config.system_requirements,
            coarse_leakage_sdr_db=tuple(sorted(
                set(config.system_requirements.coarse_leakage_sdr_db) | required, reverse=True))))
    if stage not in {"coarse", "fine", "all"}:
        raise ValueError("system-requirements stage must be coarse, fine or all")
    if stage == "all" and config.system_requirements.separator_sdr_candidate_mode == "coarse_to_fine":
        run_system_requirements(config, run_dir, metric, stage="coarse")
        return run_system_requirements(config, run_dir, metric, stage="fine")
    validation_pairs = select_ears_style_pairs(config)
    validation_speakers = {
        speaker
        for pair in validation_pairs
        for speaker in (pair.target.speaker_id, pair.interferer.speaker_id)
    }
    reuse_validation = (
        config.system_requirements.pair_selection_mode
        == "reuse_sigma_validation"
    )
    pairs = select_ears_style_pairs(
        config,
        config.system_requirements.speech_styles,
        config.system_requirements.pairs_per_style,
        excluded_speakers=None if reuse_validation else validation_speakers,
        selection_namespace=(
            "sigma-validation" if reuse_validation else "system-test"
        ),
        split="validation" if reuse_validation else "test",
    )
    independent_dyad_count = len({pair.pair_id for pair in pairs})
    LOGGER.info(
        "system requirements %s: %d dyads, %d style conditions across %d styles, %d separations, %d HATS configurations",
        stage,
        independent_dyad_count,
        len(pairs),
        len({pair.style for pair in pairs}),
        len(config.system_requirements.source_separations_deg),
        len(config.spatial_envelope.hrir_configurations),
    )
    fine_values_by_separation: dict[float, tuple[float, ...]] | None = None
    refinement_path = run_dir / "metrics" / "separator_sdr_refinement.json"
    if stage == "fine":
        coarse_metrics = run_dir / "metrics" / "separator_sdr_trials.csv"
        if not coarse_metrics.is_file():
            raise FileNotFoundError(
                "coarse separator-SDR results are missing; run --stage coarse first"
            )
        coarse_trials = pd.read_csv(coarse_metrics)
        expected_pairs = {pair.pair_id for pair in pairs}
        if set(coarse_trials["pair_id"]) != expected_pairs:
            raise ValueError(
                "coarse separator-SDR results do not match the configured speech pairs; rerun --stage coarse"
            )
        fine_values_by_separation = select_sdr_refinement_intervals(
            coarse_trials,
            config.system_requirements.leakage_sdr_db,
        )
        refinement_path.parent.mkdir(parents=True, exist_ok=True)
        refinement_path.write_text(
            json.dumps(
                {
                    f"{separation:g}": list(values)
                    for separation, values in fine_values_by_separation.items()
                },
                indent=2,
                sort_keys=True,
            ),
            encoding="utf-8",
        )
        LOGGER.info("fine SDR intervals: %s", refinement_path)
    checkpoint_dir = run_dir / "checkpoints" / "system_requirements"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    control_parts: list[pd.DataFrame] = []
    leakage_parts: list[pd.DataFrame] = []
    pending: list[
        tuple[str, StylePair, HrirConfiguration, Path]
    ] = []
    leakage_stages = ["leakage_coarse"]
    if (
        stage in {"fine", "all"}
        and config.system_requirements.separator_sdr_candidate_mode == "coarse_to_fine"
    ):
        leakage_stages.append("leakage_fine")
    task_count = (1 + len(leakage_stages)) * len(
        config.spatial_envelope.hrir_configurations
    ) * len(pairs)
    completed = 0
    for hrir_configuration in config.spatial_envelope.hrir_configurations:
        for pair in pairs:
            token = _checkpoint_token(config, pair, hrir_configuration, "control")
            control_path = checkpoint_dir / f"control__{token}.csv"
            if control_path.is_file():
                control_parts.append(pd.read_csv(control_path))
                completed += 1
            else:
                pending.append(("control", pair, hrir_configuration, control_path))
            for leakage_stage in leakage_stages:
                token = _checkpoint_token(config, pair, hrir_configuration, "leakage")
                refinement_token = ""
                if leakage_stage == "leakage_fine":
                    refinement_token = "__" + hashlib.sha256(
                        json.dumps(
                            fine_values_by_separation, sort_keys=True
                        ).encode()
                    ).hexdigest()[:8]
                leakage_path = checkpoint_dir / (
                    f"{leakage_stage}__{token}{refinement_token}.csv"
                )
                if leakage_path.is_file():
                    leakage_parts.append(pd.read_csv(leakage_path))
                    completed += 1
                else:
                    pending.append(
                        (leakage_stage, pair, hrir_configuration, leakage_path)
                    )

    def record(kind: str, frame: pd.DataFrame, path: Path) -> None:
        nonlocal completed
        atomic_csv(frame, path)
        (control_parts if kind == "control" else leakage_parts).append(frame)
        completed += 1
        LOGGER.info("system requirements [%d/%d] completed %s", completed, task_count, path.stem)

    workers = config.system_requirements.workers or min(
        8, os.cpu_count() or 1, max(len(pending), 1)
    )
    pending_calls = sum(
        _task_mbstoi_calls(kind, config, fine_values_by_separation)
        for kind, *_ in pending
    )
    LOGGER.info(
        "system requirements: %d/%d tasks cached, %d pending, workers=%d, "
        "%d MBSTOI calls pending",
        completed,
        task_count,
        len(pending),
        workers,
        pending_calls,
    )
    progress = (
        _ProgressBar(pending_calls, label=f"system requirements {stage}")
        if pending
        else None
    )
    try:
        if workers > 1 and metric is mbstoi_score and pending:
            with multiprocessing.Manager() as manager:
                progress_queue = manager.Queue()
                progress_thread = threading.Thread(
                    target=_consume_progress,
                    args=(progress_queue, progress),
                    daemon=True,
                )
                progress_thread.start()
                try:
                    with ProcessPoolExecutor(max_workers=workers) as executor:
                        futures = {
                            executor.submit(
                                _evaluate_task,
                                kind,
                                config,
                                pair,
                                hrir,
                                fine_values_by_separation,
                                progress_queue,
                            ): (kind, path)
                            for kind, pair, hrir, path in pending
                        }
                        for future in as_completed(futures):
                            expected_kind, path = futures[future]
                            kind, frame = future.result()
                            if kind != expected_kind:
                                raise RuntimeError(
                                    "system-requirements worker returned wrong task kind"
                                )
                            record(kind, frame, path)
                finally:
                    progress_queue.put(None)
                    progress_thread.join()
        else:
            for kind, pair, hrir_configuration, path in pending:
                LOGGER.info(
                    "starting %s: %s (%s)",
                    kind,
                    pair.pair_id,
                    hrir_configuration.label,
                )
                if kind == "control":
                    frame = evaluate_control_pair(
                        config,
                        pair,
                        hrir_configuration,
                        metric,
                        progress.update if progress is not None else None,
                    )
                else:
                    values = (
                        config.system_requirements.leakage_sdr_db
                        if config.system_requirements.separator_sdr_candidate_mode == "all"
                        else config.system_requirements.coarse_leakage_sdr_db
                        if kind == "leakage_coarse"
                        else fine_values_by_separation
                    )
                    frame = evaluate_leakage_pair(
                        config,
                        pair,
                        hrir_configuration,
                        metric,
                        values,
                        progress.update if progress is not None else None,
                    )
                record(kind, frame, path)
    finally:
        if progress is not None:
            progress.close()

    if not pending:
        LOGGER.info("system requirements loaded %d cached tasks", completed)

    control_trials = pd.concat(control_parts, ignore_index=True)
    leakage_trials = pd.concat(leakage_parts, ignore_index=True)
    control_pairs = _pair_average(
        control_trials,
        ["angular_velocity_deg_s", "control_delay_ms"],
    )
    leakage_pairs = _pair_average(leakage_trials, ["separator_sdr_db"])
    control_summary = _summarize(
        control_pairs,
        ["angular_velocity_deg_s", "control_delay_ms"],
        ["mbstoi_loss_vs_ideal_control", "component_tir_loss_db"],
        config,
    )
    leakage_summary = _summarize(
        leakage_pairs,
        ["separator_sdr_db"],
        [
            "mbstoi_loss_vs_ideal_separator",
            "mbstoi_gain_over_unprocessed",
            "mbstoi_benefit_retention",
        ],
        config,
    )
    metrics_dir = run_dir / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    pair_manifest_path = metrics_dir / "system_requirements_pairs.csv"
    pd.DataFrame(
        [
            {
                "pair_id": pair.pair_id,
                "speech_style": pair.style,
                "target_speaker_id": pair.target.speaker_id,
                "target_path": str(pair.target.path),
                "interferer_speaker_id": pair.interferer.speaker_id,
                "interferer_path": str(pair.interferer.path),
                "speaker_dyad_id": "__".join(
                    sorted((pair.target.speaker_id, pair.interferer.speaker_id))
                ),
                "split": pair.target.split,
            }
            for pair in pairs
        ]
    ).to_csv(pair_manifest_path, index=False)
    outputs = (
        metrics_dir / "control_path_trials.csv",
        metrics_dir / "control_path_pair_scores.csv",
        metrics_dir / "control_path_summary.csv",
        metrics_dir / "separator_sdr_trials.csv",
        metrics_dir / "separator_sdr_pair_scores.csv",
        metrics_dir / "separator_sdr_summary.csv",
    )
    for path, frame in zip(
        outputs,
        (
            control_trials,
            control_pairs,
            control_summary,
            leakage_trials,
            leakage_pairs,
            leakage_summary,
        ),
        strict=True,
    ):
        frame.to_csv(path, index=False)
    write_comparison_groups(config, control_summary, metrics_dir / "control_comparison_groups.csv")
    write_comparison_groups(config, leakage_summary, metrics_dir / "leakage_comparison_groups.csv")
    summary = {
        "scope": (
            "local repeated-measures pilot"
            if reuse_validation
            else ("smoke" if independent_dyad_count == 1 else "configured campaign")
        ),
        "stage": stage,
        "independent_speaker_dyads": independent_dyad_count,
        "style_condition_count": len(pairs),
        "unique_speakers": len(
            {
                speaker
                for pair in pairs
                for speaker in (pair.target.speaker_id, pair.interferer.speaker_id)
            }
        ),
        "unique_speaker_dyads": len(
            {
                tuple(sorted((pair.target.speaker_id, pair.interferer.speaker_id)))
                for pair in pairs
            }
        ),
        "speech_styles": list(config.system_requirements.speech_styles),
        "pair_selection_mode": config.system_requirements.pair_selection_mode,
        "validation_speakers_excluded": (
            0 if reuse_validation else len(validation_speakers)
        ),
        "separator_sdr_candidate_mode": config.system_requirements.separator_sdr_candidate_mode,
        "separator_sdr_refinement": (
            {
                f"{separation:g}": list(values)
                for separation, values in (fine_values_by_separation or {}).items()
            }
            if stage == "fine"
            else None
        ),
        "sigma_policy": (
            "exact circular analytical optimum; sigma approximately 0.4 * separation through 120 degrees"
            if config.system_requirements.sigma_policy == "analytical_circular"
            else f"sigma = {config.system_requirements.sigma_to_separation_ratio:g} * source separation"
        ),
        "control_reference": "same clean binaural target; ideal instantaneous control",
        "leakage_reference": "same clean binaural target; ideal zero-leakage separator",
        "control_audio_delay_ms": 0,
        "leakage_control_delay_ms": 0,
        "leakage_source_estimate_delay_ms": 0,
    }
    summary_path = run_dir / "system_requirements_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    report_path = _write_results_report(
        run_dir,
        control_summary,
        leakage_summary,
        independent_dyad_count,
        config.system_requirements.pair_selection_mode,
    )
    return (*outputs, pair_manifest_path, summary_path, report_path)
