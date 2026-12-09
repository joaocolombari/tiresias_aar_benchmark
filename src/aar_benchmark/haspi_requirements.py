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
from .metrics import HaspiFunction, haspi_ear_scores, haspi_score, load_bisgaard_audiograms
from .models import BenchmarkConfig, HrirConfiguration
from .oracles import oracle_estimates
from .sigma_intelligibility import _ProgressBar, StylePair, select_ears_style_pairs
from .spatial import HrirDatabase, unique_mirrored_sides
from .spatial import load_hrir
from .provenance import (atomic_csv, configure_cache, fingerprint, scientific_payload,
                         implementation)
from .statistics import write_comparison_groups
from .system_requirements import (
    _fit_length,
    _gain_vector,
    _policy_sigma_deg,
    _static_binaural,
    _bootstrap_interval,
    delayed_control,
    render_dynamic_binaural,
    triangle_head_trajectory,
    control_speech,
)


LOGGER = logging.getLogger("aar_benchmark.haspi_requirements")
AGGREGATIONS = ("left", "right", "mean", "better", "worse")
CHECKPOINT_SCHEMA_VERSION = 2
ProgressFunction = Callable[[int], None]


def _profile_seed(config: BenchmarkConfig, profile: str) -> int:
    digest = hashlib.sha256(f"{config.seed}:HASPI:{profile}".encode()).digest()
    return int.from_bytes(digest[:4], "little")


def _system_pairs(config: BenchmarkConfig) -> list[StylePair]:
    validation_pairs = select_ears_style_pairs(config)
    validation_speakers = {
        speaker
        for pair in validation_pairs
        for speaker in (pair.target.speaker_id, pair.interferer.speaker_id)
    }
    reuse = config.system_requirements.pair_selection_mode == "reuse_sigma_validation"
    return select_ears_style_pairs(
        config,
        config.system_requirements.speech_styles,
        config.system_requirements.pairs_per_style,
        excluded_speakers=None if reuse else validation_speakers,
        selection_namespace="sigma-validation" if reuse else "system-test",
        split="validation" if reuse else "test",
    )


# Bump whenever the HASPI level-control definition changes: it enters every
# HASPI checkpoint token so stale condition tables are never reused.
HASPI_LEVEL_CONTROL_VERSION = 1
LEVEL_VARIANTS = ("raw", "A", "B")


def _level_variants(config: BenchmarkConfig) -> tuple[str, ...]:
    return tuple(getattr(config.haspi_requirements, "level_variants", LEVEL_VARIANTS))


def pooled_rms(signal: np.ndarray) -> float:
    """RMS over both ears together (one scalar per binaural signal)."""
    return float(np.sqrt(np.mean(np.asarray(signal, dtype=float) ** 2)))


def level_match_factor(unprocessed: np.ndarray, output: np.ndarray) -> float:
    """k = rms_pooled(u) / rms_pooled(y): one scalar for both ears (ILD preserved).

    ``k * y`` has the pooled level of the unprocessed scene (variant A) and
    ``u / k`` raises the unprocessed scene to the pooled level of the output
    (variant B). ``output_level_gain_db = -20 log10(k)`` is the level change the
    processing applied.
    """
    output_rms = pooled_rms(output)
    if output_rms <= 1e-12:
        raise ValueError("HASPI level control: output has zero RMS")
    return pooled_rms(unprocessed) / output_rms


def haspi_level_bundle(
    target: np.ndarray,
    unprocessed: np.ndarray,
    signal: np.ndarray,
    config: BenchmarkConfig,
    audiograms: dict[str, tuple[np.ndarray, np.ndarray]],
    metric: HaspiFunction,
    progress: ProgressFunction | None = None,
) -> tuple[float, dict[str, dict[str, dict[str, float]]]]:
    """Raw, level-matched (A) and amplified-reference (B) HASPI of one signal.

    raw: HASPI(target, y); A: HASPI(target, k y); B: HASPI(target, u / k).
    Every variant uses the same scene calibration level1 (from the clean target),
    so A and B differ from raw only through the presented signal level. When
    ``signal`` is the unprocessed scene, k = 1 and all three are HASPI(u).
    """
    is_unprocessed = signal is unprocessed
    k = 1.0 if is_unprocessed else level_match_factor(unprocessed, signal)
    result: dict[str, dict[str, dict[str, float]]] = {}
    for profile, (frequencies, levels) in audiograms.items():
        def score(degraded: np.ndarray) -> dict[str, float]:
            values = haspi_ear_scores(
                target, degraded, config.audio.sample_rate_hz, frequencies, levels,
                config.haspi_requirements.presentation_level_db_spl,
                _profile_seed(config, profile), metric)
            if progress is not None:
                progress(2)
            return values
        raw = score(signal)
        variants = _level_variants(config)
        if is_unprocessed:
            result[profile] = {"raw": raw, "A": raw, "B": raw}
        else:
            missing = {key: math.nan for key in raw}
            result[profile] = {
                "raw": raw,
                "A": score(k * signal) if "A" in variants else dict(missing),
                "B": score(unprocessed / k) if "B" in variants else dict(missing)}
    return k, result


def _profile_metrics(
    unprocessed: tuple[float, dict[str, dict[str, dict[str, float]]]],
    ideal: tuple[float, dict[str, dict[str, dict[str, float]]]],
    output: tuple[float, dict[str, dict[str, dict[str, float]]]],
    config: BenchmarkConfig,
    audiograms: dict[str, tuple[np.ndarray, np.ndarray]],
) -> list[dict[str, Any]]:
    """Condition rows from precomputed level bundles (see :func:`haspi_level_bundle`)."""
    rows: list[dict[str, Any]] = []
    _, unprocessed_bundle = unprocessed
    ideal_k, ideal_bundle = ideal
    output_k, output_bundle = output
    for profile, (frequencies, levels) in audiograms.items():
        u = unprocessed_bundle[profile]["raw"]
        i_raw, i_a, i_b = (ideal_bundle[profile][v] for v in LEVEL_VARIANTS)
        o_raw, o_a, o_b = (output_bundle[profile][v] for v in LEVEL_VARIANTS)
        row: dict[str, Any] = {
            "audiogram": profile,
            "audiogram_frequencies_hz": ";".join(f"{value:g}" for value in frequencies),
            "audiogram_levels_db_hl": ";".join(f"{value:g}" for value in levels),
            "presentation_level_db_spl": config.haspi_requirements.presentation_level_db_spl,
            "level1_db_spl": i_raw["level1_db_spl"],
            "processing_rule": "none",
            "haspi_level_control_version": HASPI_LEVEL_CONTROL_VERSION,
            "output_level_gain_db": float(-20.0 * np.log10(output_k)),
            "ideal_level_gain_db": float(-20.0 * np.log10(ideal_k)),
        }
        for aggregation in AGGREGATIONS:
            row[f"unprocessed_haspi_{aggregation}"] = u[aggregation]
            row[f"ideal_haspi_{aggregation}"] = i_raw[aggregation]
            row[f"output_haspi_{aggregation}"] = o_raw[aggregation]
            row[f"haspi_loss_vs_ideal_{aggregation}"] = i_raw[aggregation] - o_raw[aggregation]
            row[f"haspi_gain_over_unprocessed_{aggregation}"] = o_raw[aggregation] - u[aggregation]
            # Variant A: output attenuated to the unprocessed pooled level.
            row[f"output_levelmatched_haspi_{aggregation}"] = o_a[aggregation]
            row[f"haspi_levelmatched_gain_over_unprocessed_{aggregation}"] = o_a[aggregation] - u[aggregation]
            row[f"ideal_levelmatched_haspi_{aggregation}"] = i_a[aggregation]
            row[f"ideal_haspi_levelmatched_gain_over_unprocessed_{aggregation}"] = (
                i_a[aggregation] - u[aggregation])
            row[f"haspi_levelmatched_loss_vs_ideal_{aggregation}"] = i_a[aggregation] - o_a[aggregation]
            # Variant B: unprocessed scene amplified to the output pooled level.
            row[f"unprocessed_amplified_haspi_{aggregation}"] = o_b[aggregation]
            row[f"haspi_gain_over_amplified_unprocessed_{aggregation}"] = o_raw[aggregation] - o_b[aggregation]
            row[f"ideal_unprocessed_amplified_haspi_{aggregation}"] = i_b[aggregation]
            row[f"ideal_haspi_gain_over_amplified_unprocessed_{aggregation}"] = (
                i_raw[aggregation] - i_b[aggregation])
        rows.append(row)
    return rows


def evaluate_haspi_control_pair(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_configuration: HrirConfiguration,
    metric: HaspiFunction = haspi_score,
    progress: ProgressFunction | None = None,
) -> pd.DataFrame:
    settings = config.system_requirements
    audiograms = load_bisgaard_audiograms(
        config.haspi_requirements.audiogram_csv,
        config.haspi_requirements.profiles,
    )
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
    for separation_deg in config.haspi_requirements.source_separations_deg:
        sigma_deg = _policy_sigma_deg(config, separation_deg)
        half_width = separation_deg / 2.0
        for interferer_side in unique_mirrored_sides(
            separation_deg, settings.interferer_sides
        ):
            target_azimuth = 0.0
            interferer_azimuth = float(interferer_side * separation_deg)
            for velocity in config.haspi_requirements.angular_velocities_deg_s:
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
                unprocessed = target + interferer
                ideal_gain_target = _gain_vector(
                    target_azimuth, yaw, sigma_deg, config.attention.maximum_gain_db
                )
                ideal_gain_interferer = _gain_vector(
                    interferer_azimuth, yaw, sigma_deg, config.attention.maximum_gain_db
                )
                ideal = (
                    ideal_gain_target[:, None] * target
                    + ideal_gain_interferer[:, None] * interferer
                )
                unprocessed_cache = haspi_level_bundle(
                    target, unprocessed, unprocessed, config, audiograms, metric, progress
                )
                ideal_cache = haspi_level_bundle(
                    target, unprocessed, ideal, config, audiograms, metric, progress
                )
                for delay_ms in config.haspi_requirements.control_delays_ms:
                    if np.isclose(delay_ms, 0.0):
                        output = ideal
                    else:
                        delay_samples = int(
                            round(delay_ms * config.audio.sample_rate_hz / 1000.0)
                        )
                        delayed_yaw = delayed_control(yaw, delay_samples)
                        output = (
                            _gain_vector(
                                target_azimuth,
                                delayed_yaw,
                                sigma_deg,
                                config.attention.maximum_gain_db,
                            )[:, None]
                            * target
                            + _gain_vector(
                                interferer_azimuth,
                                delayed_yaw,
                                sigma_deg,
                                config.attention.maximum_gain_db,
                            )[:, None]
                            * interferer
                        )
                    output_cache = (
                        ideal_cache if output is ideal else haspi_level_bundle(
                            target, unprocessed, output, config, audiograms, metric, progress)
                    )
                    for profile_row in _profile_metrics(
                        unprocessed_cache, ideal_cache, output_cache, config, audiograms
                    ):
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
                                **profile_row,
                            }
                        )
    return pd.DataFrame(rows)


def evaluate_haspi_separator_pair(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_configuration: HrirConfiguration,
    sdr_values_by_separation: dict[float, tuple[float, ...]],
    metric: HaspiFunction = haspi_score,
    progress: ProgressFunction | None = None,
) -> pd.DataFrame:
    settings = config.system_requirements
    audiograms = load_bisgaard_audiograms(
        config.haspi_requirements.audiogram_csv,
        config.haspi_requirements.profiles,
    )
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
    for separation_deg in config.haspi_requirements.source_separations_deg:
        active_sdr_values = sdr_values_by_separation.get(float(separation_deg), ())
        if not active_sdr_values:
            continue
        sigma_deg = _policy_sigma_deg(config, separation_deg)
        for interferer_side in unique_mirrored_sides(
            separation_deg, settings.interferer_sides
        ):
            target = _static_binaural(mono_target, hrir, 0.0, config)
            interferer = _static_binaural(
                mono_interferer, hrir, float(interferer_side * separation_deg), config
            )
            unprocessed = target + interferer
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
            ideal = target_gain * target + interferer_gain * interferer
            unprocessed_cache = haspi_level_bundle(
                target, unprocessed, unprocessed, config, audiograms, metric, progress
            )
            ideal_cache = haspi_level_bundle(
                target, unprocessed, ideal, config, audiograms, metric, progress
            )
            for separator_sdr_db in active_sdr_values:
                if math.isinf(separator_sdr_db):
                    output = ideal
                else:
                    leakage = 10.0 ** (-separator_sdr_db / 20.0)
                    estimate_target = target + leakage * interferer
                    estimate_interferer = interferer + leakage * target
                    output = (
                        unprocessed
                        + (target_gain - 1.0) * estimate_target
                        + (interferer_gain - 1.0) * estimate_interferer
                    )
                output_cache = (
                    ideal_cache if output is ideal else haspi_level_bundle(
                        target, unprocessed, output, config, audiograms, metric, progress)
                )
                for profile_row in _profile_metrics(
                    unprocessed_cache, ideal_cache, output_cache, config, audiograms
                ):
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
                            "separator_sdr_db": separator_sdr_db,
                            **profile_row,
                        }
                    )
    return pd.DataFrame(rows)


def evaluate_haspi_estimate_delay_pair(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_configuration: HrirConfiguration,
    metric: HaspiFunction = haspi_score,
    progress: ProgressFunction | None = None,
) -> pd.DataFrame:
    """HASPI vs source-estimate delay tau with ideal separation (ORACLE_D).

    Same static scene, policy and gains as the separator stage; the source
    estimates are the clean rendered sources delayed by tau, added to the
    direct scene. tau = 0 is ORACLE0. Reference: clean rendered target on the
    direct-path clock.
    """
    settings = config.system_requirements
    audiograms = load_bisgaard_audiograms(
        config.haspi_requirements.audiogram_csv,
        config.haspi_requirements.profiles,
    )
    rate = config.audio.sample_rate_hz
    sample_count = int(round(settings.evaluation_duration_s * rate))
    mono_target = load_speech_segment(pair.target, config)[:sample_count]
    mono_interferer = load_speech_segment(pair.interferer, config)[:sample_count]
    sample_count = min(len(mono_target), len(mono_interferer))
    mono_target = mono_target[:sample_count]
    mono_interferer = mono_interferer[:sample_count]
    hrir = load_hrir(hrir_configuration.sofa_path, hrir_configuration.receiver_indices, rate)
    rows: list[dict[str, Any]] = []
    for separation_deg in config.haspi_requirements.source_separations_deg:
        sigma_deg = _policy_sigma_deg(config, separation_deg)
        for interferer_side in unique_mirrored_sides(separation_deg, settings.interferer_sides):
            interferer_azimuth = float(interferer_side * separation_deg)
            target = _static_binaural(mono_target, hrir, 0.0, config)
            interferer = _static_binaural(mono_interferer, hrir, interferer_azimuth, config)
            unprocessed = target + interferer
            target_gain = float(_gain_vector(0.0, np.array([0.0]), sigma_deg,
                                             config.attention.maximum_gain_db)[0])
            interferer_gain = float(_gain_vector(interferer_azimuth, np.array([0.0]), sigma_deg,
                                                 config.attention.maximum_gain_db)[0])
            ideal = target_gain * target + interferer_gain * interferer
            unprocessed_cache = haspi_level_bundle(target, unprocessed, unprocessed, config,
                                                   audiograms, metric, progress)
            ideal_cache = haspi_level_bundle(target, unprocessed, ideal, config, audiograms,
                                             metric, progress)
            for delay_ms in config.haspi_requirements.estimate_delays_ms:
                delay_samples = int(round(delay_ms * rate / 1000.0))
                if delay_samples == 0:
                    output = ideal
                else:
                    estimate_t, estimate_i = oracle_estimates(target, interferer, delay_samples, math.inf)
                    output = (unprocessed + (target_gain - 1.0) * estimate_t
                              + (interferer_gain - 1.0) * estimate_i)
                output_cache = (ideal_cache if output is ideal else haspi_level_bundle(
                    target, unprocessed, output, config, audiograms, metric, progress))
                for profile_row in _profile_metrics(unprocessed_cache, ideal_cache, output_cache,
                                                    config, audiograms):
                    rows.append({
                        "pair_id": pair.pair_id,
                        "speech_style": pair.style,
                        "hats": hrir_configuration.hats,
                        "microphone": hrir_configuration.microphone,
                        "hrir_configuration": hrir_configuration.label,
                        "source_separation_deg": separation_deg,
                        "sigma_deg": sigma_deg,
                        "interferer_side": interferer_side,
                        "estimate_delay_ms": float(delay_ms),
                        **profile_row,
                    })
    return pd.DataFrame(rows)


def haspi_gain_sweep_gains(config: BenchmarkConfig) -> tuple[float, ...]:
    return config.haspi_requirements.gain_sweep_gains_db or (float(config.attention.maximum_gain_db),)


def _gain_sweep_pairs(config: BenchmarkConfig) -> list[StylePair]:
    """Same dyads as the MBSTOI gain sweep (fig. 8 rows share their dyads)."""
    from .sigma_robustness import robustness_pairs
    return robustness_pairs(replace(config, sigma_robustness=config.gain_sweep))


def evaluate_haspi_gain_sweep_pair(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_configuration: HrirConfiguration,
    metric: HaspiFunction = haspi_score,
    progress: ProgressFunction | None = None,
) -> pd.DataFrame:
    """HASPI over the gain-sweep tau x leakage grid at the HASPI separations.

    Static scene, head toward the target (as the other HASPI stages), analytical
    sigma; y = x + (g_T - 1) xhat_T + (g_I - 1) xhat_I with xhat from
    :func:`oracle_estimates`. ORACLE0 (tau = 0, ideal separation) is the ideal
    reference at the same gain ceiling.
    """
    settings = config.gain_sweep
    audiograms = load_bisgaard_audiograms(
        config.haspi_requirements.audiogram_csv, config.haspi_requirements.profiles)
    rate = config.audio.sample_rate_hz
    sample_count = int(round(settings.evaluation_duration_s * rate))
    mono_target = load_speech_segment(pair.target, config)[:sample_count]
    mono_interferer = load_speech_segment(pair.interferer, config)[:sample_count]
    sample_count = min(len(mono_target), len(mono_interferer))
    mono_target, mono_interferer = mono_target[:sample_count], mono_interferer[:sample_count]
    hrir = load_hrir(hrir_configuration.sofa_path, hrir_configuration.receiver_indices, rate)
    rows: list[dict[str, Any]] = []
    for separation_deg in config.haspi_requirements.source_separations_deg:
        sigma_deg = _policy_sigma_deg(config, separation_deg)
        for interferer_side in unique_mirrored_sides(separation_deg, settings.interferer_sides):
            interferer_azimuth = float(interferer_side * separation_deg)
            target = _static_binaural(mono_target, hrir, 0.0, config)
            interferer = _static_binaural(mono_interferer, hrir, interferer_azimuth, config)
            unprocessed = target + interferer
            unprocessed_cache = haspi_level_bundle(target, unprocessed, unprocessed, config,
                                                   audiograms, metric, progress)
            for gain_db in haspi_gain_sweep_gains(config):
                target_gain = float(_gain_vector(0.0, np.array([0.0]), sigma_deg, gain_db)[0])
                interferer_gain = float(_gain_vector(interferer_azimuth, np.array([0.0]),
                                                     sigma_deg, gain_db)[0])
                ideal = target_gain * target + interferer_gain * interferer
                ideal_cache = haspi_level_bundle(target, unprocessed, ideal, config, audiograms,
                                                 metric, progress)
                for delay_ms in settings.estimate_delays_ms:
                    delay_samples = int(round(delay_ms * rate / 1000.0))
                    for sdr_db in settings.leakage_sdr_db:
                        if delay_samples == 0 and math.isinf(sdr_db):
                            output, output_cache = ideal, ideal_cache
                        else:
                            estimate_t, estimate_i = oracle_estimates(
                                target, interferer, delay_samples, sdr_db)
                            output = (unprocessed + (target_gain - 1.0) * estimate_t
                                      + (interferer_gain - 1.0) * estimate_i)
                            output_cache = haspi_level_bundle(target, unprocessed, output, config,
                                                              audiograms, metric, progress)
                        for profile_row in _profile_metrics(unprocessed_cache, ideal_cache,
                                                            output_cache, config, audiograms):
                            rows.append({
                                "pair_id": pair.pair_id,
                                "speech_style": pair.style,
                                "hats": hrir_configuration.hats,
                                "microphone": hrir_configuration.microphone,
                                "hrir_configuration": hrir_configuration.label,
                                "source_separation_deg": separation_deg,
                                "sigma_deg": sigma_deg,
                                "interferer_side": interferer_side,
                                "maximum_gain_db": float(gain_db),
                                "direct_path": True,
                                "estimate_delay_ms": float(delay_ms),
                                "separator_sdr_db": float(sdr_db),
                                **profile_row,
                            })
    return pd.DataFrame(rows)


def _sdr_values_from_mbstoi(
    run_dir: Path,
    config: BenchmarkConfig,
) -> dict[float, tuple[float, ...]]:
    path = run_dir / "metrics" / "separator_sdr_trials.csv"
    if not path.is_file():
        # A HASPI-only run (e.g. a new gain ceiling) need not repeat the MBSTOI
        # separator grid: use the prespecified HASPI SDR subgrid as configured.
        LOGGER.warning("separator-SDR MBSTOI results missing in %s; using the configured "
                       "HASPI SDR subgrid", run_dir)
        values = tuple(sorted(set(config.haspi_requirements.separator_sdr_db),
                              key=lambda value: (not math.isinf(value), -value)))
        return {float(sep): values for sep in config.haspi_requirements.source_separations_deg}
    frame = pd.read_csv(path)
    result: dict[float, tuple[float, ...]] = {}
    for separation in config.haspi_requirements.source_separations_deg:
        group = frame.loc[np.isclose(frame["source_separation_deg"], separation)]
        available = {float(value) for value in group["separator_sdr_db"]}
        missing = [
            value
            for value in config.haspi_requirements.separator_sdr_db
            if value not in available
        ]
        if missing:
            labels = ["inf" if math.isinf(value) else f"{value:g}" for value in missing]
            raise ValueError(
                f"HASPI SDR values missing at {separation:g} degrees: "
                + ", ".join(labels)
                + "; finish the MBSTOI fine stage first"
            )
        values = sorted(
            set(config.haspi_requirements.separator_sdr_db),
            key=lambda value: (not math.isinf(value), -value),
        )
        result[float(separation)] = tuple(values)
    return result


def _checkpoint_token(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir: HrirConfiguration,
    kind: str,
    sdr_values: dict[float, tuple[float, ...]] | None,
) -> str:
    scientific_settings = {
        "kind": kind,
        "inputs": scientific_payload(config, pair, hrir, kind),
        "profiles": config.haspi_requirements.profiles,
        "presentation_level_db_spl": config.haspi_requirements.presentation_level_db_spl,
        "audiogram_csv": config.haspi_requirements.audiogram_csv,
        "separations": config.haspi_requirements.source_separations_deg,
        "delays": config.haspi_requirements.control_delays_ms if kind == "control" else (),
        "velocities": config.haspi_requirements.angular_velocities_deg_s if kind == "control" else (),
        "sdr_values": sdr_values if kind == "separator" else None,
        "implementation": implementation("haspi_requirements", "metrics"),
    }
    if kind == "estimate_delay":
        scientific_settings["estimate_delays"] = config.haspi_requirements.estimate_delays_ms
    if kind == "gain_sweep":
        scientific_settings["gain_sweep"] = {
            "gains_db": haspi_gain_sweep_gains(config),
            "estimate_delays_ms": config.gain_sweep.estimate_delays_ms,
            "leakage_sdr_db": config.gain_sweep.leakage_sdr_db,
            "evaluation_duration_s": config.gain_sweep.evaluation_duration_s,
            "interferer_sides": config.gain_sweep.interferer_sides,
        }
    # Level-control variants are part of every condition table (cache key).
    scientific_settings["level_control"] = {"version": HASPI_LEVEL_CONTROL_VERSION,
                                            "variants": _level_variants(config)}
    digest = fingerprint(scientific_settings)[:16]
    return f"{kind}__{pair.pair_id}__{hrir.label.replace(':', '_')}__{digest}"


def _evaluate_task(
    kind: str,
    config: BenchmarkConfig,
    pair: StylePair,
    hrir: HrirConfiguration,
    sdr_values: dict[float, tuple[float, ...]] | None,
    progress_queue: Any | None,
) -> tuple[str, pd.DataFrame]:
    progress = progress_queue.put if progress_queue is not None else None
    if kind == "control":
        return kind, evaluate_haspi_control_pair(
            config, pair, hrir, progress=progress
        )
    if kind == "separator":
        if sdr_values is None:
            raise ValueError("separator HASPI evaluation requires SDR values")
        return kind, evaluate_haspi_separator_pair(
            config, pair, hrir, sdr_values, progress=progress
        )
    if kind == "estimate_delay":
        return kind, evaluate_haspi_estimate_delay_pair(config, pair, hrir, progress=progress)
    if kind == "gain_sweep":
        return kind, evaluate_haspi_gain_sweep_pair(config, pair, hrir, progress=progress)
    raise ValueError(f"unknown HASPI task: {kind}")


def _call_count(
    kind: str,
    config: BenchmarkConfig,
    sdr_values: dict[float, tuple[float, ...]] | None,
) -> int:
    """Ear-level HASPI calls: UNPROC once, every other signal raw + A + B."""
    settings = config.system_requirements
    profile_ears = 2 * len(config.haspi_requirements.profiles)
    total = 0
    for separation in config.haspi_requirements.source_separations_deg:
        if kind == "gain_sweep":
            side_count = len(unique_mirrored_sides(separation, config.gain_sweep.interferer_sides))
            grid = len(config.gain_sweep.estimate_delays_ms) * len(config.gain_sweep.leakage_sdr_db)
            total += side_count * (1 + len(_level_variants(config)) * grid * len(haspi_gain_sweep_gains(config)))
            continue
        side_count = len(unique_mirrored_sides(separation, settings.interferer_sides))
        if kind == "control":
            others = 1 + sum(not np.isclose(delay, 0.0)
                             for delay in config.haspi_requirements.control_delays_ms)
            total += side_count * len(config.haspi_requirements.angular_velocities_deg_s) * (1 + len(_level_variants(config)) * others)
        elif kind == "estimate_delay":
            delays = config.haspi_requirements.estimate_delays_ms
            others = 1 + sum(not np.isclose(d, 0.0) for d in delays)
            total += side_count * (1 + len(_level_variants(config)) * others)
        else:
            values = (sdr_values or {}).get(float(separation), ())
            others = 1 + sum(np.isfinite(value) for value in values)
            total += side_count * (1 + len(_level_variants(config)) * others)
    return total * profile_ears


def _consume_progress(queue: Any, progress: _ProgressBar) -> None:
    while True:
        increment = queue.get()
        if increment is None:
            break
        progress.update(int(increment))


def _pair_average(frame: pd.DataFrame, condition_columns: list[str]) -> pd.DataFrame:
    group_columns = [
        "pair_id",
        "hats",
        "microphone",
        "hrir_configuration",
        "source_separation_deg",
        "sigma_deg",
        "audiogram",
        "presentation_level_db_spl",
        "processing_rule",
        *condition_columns,
    ]
    numeric = [
        column
        for column in frame.columns
        if column not in group_columns
        and column != "interferer_side"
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
    frame: pd.DataFrame,
    condition_columns: list[str],
    config: BenchmarkConfig,
) -> pd.DataFrame:
    groups = [
        "hats",
        "microphone",
        "hrir_configuration",
        "source_separation_deg",
        "sigma_deg",
        "audiogram",
        "presentation_level_db_spl",
        "processing_rule",
        *condition_columns,
    ]
    metrics = [
        f"{prefix}_{aggregation}"
        for aggregation in AGGREGATIONS
        for prefix in ("haspi_loss_vs_ideal", "haspi_gain_over_unprocessed",
                       "haspi_levelmatched_loss_vs_ideal", "haspi_levelmatched_gain_over_unprocessed",
                       "haspi_gain_over_amplified_unprocessed")
    ]
    rows: list[dict[str, Any]] = []
    for keys, group in frame.groupby(groups, sort=True, dropna=False):
        row: dict[str, Any] = dict(zip(groups, keys, strict=True))
        row["speech_pair_count"] = int(group["pair_id"].nunique())
        for metric_name in metrics:
            values = group[metric_name].to_numpy(dtype=float)
            digest = hashlib.sha256(
                f"{config.haspi_requirements.bootstrap_seed}:{metric_name}:{keys}".encode()
            ).digest()
            low, high = _bootstrap_interval(
                values,
                config.haspi_requirements.bootstrap_samples,
                int.from_bytes(digest[:8], "little"),
            )
            row[f"mean_{metric_name}"] = float(np.nanmean(values))
            row[f"median_{metric_name}"] = float(np.nanmedian(values))
            row[f"ci95_low_{metric_name}"] = low
            row[f"ci95_high_{metric_name}"] = high
        rows.append(row)
    return pd.DataFrame(rows)


def _write_report(
    run_dir: Path,
    summaries: dict[str, pd.DataFrame],
    config: BenchmarkConfig,
) -> Path:
    lines = [
        "# HASPI Oracle Requirements",
        "",
        "HASPI v2 was calculated independently for the left and right ears using",
        "the clean rendered target as the intrusive reference. No CAMFIT, NAL-R,",
        "WDRC, openMHA processing or other hearing-aid fitting was applied.",
        "",
        f"Presentation level: {config.haspi_requirements.presentation_level_db_spl:g} dB SPL.",
        "Profiles: " + ", ".join(config.haspi_requirements.profiles) + ".",
        "Source separations: "
        + ", ".join(f"{value:g}" for value in config.haspi_requirements.source_separations_deg)
        + " degrees.",
        "",
        "The table reports the largest mean loss relative to the corresponding",
        "ideal oracle over the prespecified HASPI subgrid. It is a compact quality",
        "control summary; condition-level values remain in the CSV tables.",
        "",
        "| Analysis | Audiogram | Maximum mean-ear HASPI loss |",
        "|---|---|---:|",
    ]
    for kind, summary in summaries.items():
        column = "mean_haspi_loss_vs_ideal_mean"
        for profile, group in summary.groupby("audiogram", sort=False):
            lines.append(
                f"| {kind} | {profile} | {float(group[column].max()):.4f} |"
            )
    path = run_dir / "haspi_requirements_results.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def run_haspi_requirements(
    config: BenchmarkConfig,
    run_dir: Path,
    stage: str = "all",
    metric: HaspiFunction = haspi_score,
) -> tuple[Path, ...]:
    if not config.haspi_requirements.enabled:
        raise ValueError("haspi_requirements.enabled is false")
    configure_cache(run_dir)
    if stage not in {"control", "separator", "estimate_delay", "gain_sweep", "all"}:
        raise ValueError("HASPI stage must be control, separator, estimate_delay, gain_sweep or all")
    if stage == "estimate_delay" and not config.haspi_requirements.estimate_delays_ms:
        raise ValueError("haspi_requirements.estimate_delays_ms is empty")
    if not config.haspi_requirements.audiogram_csv.is_file():
        raise FileNotFoundError(config.haspi_requirements.audiogram_csv)
    pairs = _system_pairs(config)
    sdr_values = (
        _sdr_values_from_mbstoi(run_dir, config)
        if stage in {"separator", "all"}
        else None
    )
    if stage == "all":
        kinds = ("control", "separator") + (
            ("estimate_delay",) if config.haspi_requirements.estimate_delays_ms else ())
    else:
        kinds = (stage,)
    checkpoint_dir = run_dir / "checkpoints" / "haspi_requirements"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    parts: dict[str, list[pd.DataFrame]] = {kind: [] for kind in kinds}
    pending: list[tuple[str, StylePair, HrirConfiguration, Path]] = []
    for kind in kinds:
        for hrir in config.spatial_envelope.hrir_configurations:
            for pair in (_gain_sweep_pairs(config) if kind == "gain_sweep" else pairs):
                token = _checkpoint_token(config, pair, hrir, kind, sdr_values)
                path = checkpoint_dir / f"{token}.csv"
                if path.is_file():
                    parts[kind].append(pd.read_csv(path))
                else:
                    pending.append((kind, pair, hrir, path))
    workers = config.haspi_requirements.workers or min(
        8, os.cpu_count() or 1, max(len(pending), 1)
    )
    pending_calls = sum(
        _call_count(kind, config, sdr_values) for kind, *_ in pending
    )
    LOGGER.info(
        "HASPI requirements: %d cached, %d pending, workers=%d, %d ear-level calls",
        sum(len(value) for value in parts.values()),
        len(pending),
        workers,
        pending_calls,
    )
    progress = _ProgressBar(pending_calls, label=f"HASPI {stage}") if pending else None

    def record(kind: str, frame: pd.DataFrame, path: Path) -> None:
        atomic_csv(frame, path)
        parts[kind].append(frame)
        LOGGER.info("HASPI completed %s", path.stem)

    try:
        if workers > 1 and metric is haspi_score and pending:
            with multiprocessing.Manager() as manager:
                queue = manager.Queue()
                thread = threading.Thread(
                    target=_consume_progress, args=(queue, progress), daemon=True
                )
                thread.start()
                try:
                    with ProcessPoolExecutor(max_workers=workers) as executor:
                        futures = {
                            executor.submit(
                                _evaluate_task,
                                kind,
                                config,
                                pair,
                                hrir,
                                sdr_values,
                                queue,
                            ): (kind, path)
                            for kind, pair, hrir, path in pending
                        }
                        for future in as_completed(futures):
                            expected_kind, path = futures[future]
                            kind, frame = future.result()
                            if kind != expected_kind:
                                raise RuntimeError("HASPI worker returned wrong task kind")
                            record(kind, frame, path)
                finally:
                    queue.put(None)
                    thread.join()
        else:
            for kind, pair, hrir, path in pending:
                callback = progress.update if progress is not None else None
                if kind == "control":
                    result_kind = kind
                    frame = evaluate_haspi_control_pair(
                        config, pair, hrir, metric=metric, progress=callback
                    )
                elif kind == "estimate_delay":
                    result_kind = kind
                    frame = evaluate_haspi_estimate_delay_pair(
                        config, pair, hrir, metric=metric, progress=callback
                    )
                elif kind == "gain_sweep":
                    result_kind = kind
                    frame = evaluate_haspi_gain_sweep_pair(
                        config, pair, hrir, metric=metric, progress=callback
                    )
                else:
                    if sdr_values is None:
                        raise ValueError("separator HASPI evaluation requires SDR values")
                    result_kind = kind
                    frame = evaluate_haspi_separator_pair(
                        config,
                        pair,
                        hrir,
                        sdr_values,
                        metric=metric,
                        progress=callback,
                    )
                record(result_kind, frame, path)
    finally:
        if progress is not None:
            progress.close()

    metrics_dir = run_dir / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    summaries: dict[str, pd.DataFrame] = {}
    for kind in kinds:
        trials = pd.concat(parts[kind], ignore_index=True)
        conditions = {
            "control": ["angular_velocity_deg_s", "control_delay_ms"],
            "separator": ["separator_sdr_db"],
            "estimate_delay": ["estimate_delay_ms"],
            "gain_sweep": ["maximum_gain_db", "direct_path", "estimate_delay_ms", "separator_sdr_db"],
        }[kind]
        pair_scores = _pair_average(trials, conditions)
        summary = _summarize(pair_scores, conditions, config)
        write_comparison_groups(config, summary, metrics_dir / f"haspi_{kind}_comparison_groups.csv")
        summaries[kind] = summary
        for suffix, frame in (
            ("trials", trials),
            ("pair_scores", pair_scores),
            ("summary", summary),
        ):
            path = metrics_dir / f"haspi_{kind}_{suffix}.csv"
            frame.to_csv(path, index=False)
            outputs.append(path)

    metadata_path = metrics_dir / "haspi_requirements_metadata.json"
    metadata_path.write_text(
        json.dumps(
            {
                "metric": "HASPI v2",
                "processing_rule": "none",
                "excluded_processing": ["CAMFIT", "NAL-R", "WDRC", "openMHA"],
                "reference": "clean rendered target per ear",
                "profiles": list(config.haspi_requirements.profiles),
                "presentation_level_db_spl": config.haspi_requirements.presentation_level_db_spl,
                "level_mapping": (
                    "pooled clean-target binaural RMS maps to presentation level; "
                    "one level1 is reused across all conditions in the scene"
                ),
                "level_control": {
                    "version": HASPI_LEVEL_CONTROL_VERSION,
                    "k": "rms_pooled(unprocessed) / rms_pooled(output), one scalar for both ears",
                    "output_level_gain_db": "-20 log10(k)",
                    "raw": "HASPI(target, y)",
                    "A": "HASPI(target, k y), same level1 (output_levelmatched_haspi_*)",
                    "B": "HASPI(target, u / k), same level1 (unprocessed_amplified_haspi_*)",
                    "ideal": "same variants for ORACLE0 (ideal_levelmatched_haspi_*, "
                             "ideal_unprocessed_amplified_haspi_*)",
                },
                "aggregation": list(AGGREGATIONS),
                "audiogram_source": str(config.haspi_requirements.audiogram_csv),
                "audiogram_reference": "Bisgaard et al. 2010, DOI 10.1177/1084713810379609",
                "audiogram_provenance": "https://github.com/joaocolombari/tiresias-eval",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    outputs.append(metadata_path)
    outputs.append(_write_report(run_dir, summaries, config))
    return tuple(outputs)
