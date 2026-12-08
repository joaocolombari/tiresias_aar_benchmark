from __future__ import annotations

import hashlib
import json
import logging
import multiprocessing
import os
import re
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd
import soundfile as sf
from scipy.integrate import trapezoid

from .attention import gaussian_attention_gain
from .datasets import load_speech_segment
from .metrics import mbstoi_score
from .models import BenchmarkConfig, HrirConfiguration, SpeechItem
from .spatial import HrirDatabase, render_binaural, unique_mirrored_sides, wrap_degrees
from .spatial import load_hrir
from .sigma_experiment import analytical_optimal_sigma_deg
from .provenance import atomic_csv, configure_cache, fingerprint, implementation
from .statistics import write_comparison_groups


LOGGER = logging.getLogger("aar_benchmark.sigma_intelligibility")
MbstoiFunction = Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int, int], float]
ProgressFunction = Callable[[int], None]


@dataclass(frozen=True)
class StylePair:
    pair_id: str
    style: str
    target: SpeechItem
    interferer: SpeechItem


def _clock(seconds: float) -> str:
    seconds = int(max(seconds, 0))
    return f"{seconds // 3600:d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


class _ProgressBar:
    def __init__(self, total: int, completed: int = 0, label: str = "MBSTOI") -> None:
        self.total = max(total, 1)
        self.completed = min(completed, self.total)
        self.label = label
        self.enabled = sys.stderr.isatty()
        self._lock = threading.Lock()
        self._start = time.monotonic()
        self._start_completed = self.completed
        self._render()

    def update(self, increment: int) -> None:
        with self._lock:
            self.completed = min(self.total, self.completed + increment)
            self._render()

    def close(self) -> None:
        with self._lock:
            self.completed = min(self.total, self.completed)
            self._render(final=True)

    def _render(self, final: bool = False) -> None:
        if not self.enabled:
            return
        fraction = self.completed / self.total
        width = 32
        filled = min(width, int(round(width * fraction)))
        bar = "#" * filled + "-" * (width - filled)
        ending = "\n" if final else ""
        elapsed = time.monotonic() - self._start
        done = self.completed - self._start_completed
        if done > 0 and elapsed > 0:
            remaining = (self.total - self.completed) * elapsed / done
            timing = f" elapsed {_clock(elapsed)} | ETA {_clock(remaining)}"
        else:
            timing = f" elapsed {_clock(elapsed)}"
        print(
            f"\r{self.label} [{bar}] {100.0 * fraction:6.2f}% "
            f"({self.completed:,}/{self.total:,}){timing}   ",
            end=ending,
            file=sys.stderr,
            flush=True,
        )


def _stable_order(
    paths: list[Path],
    seed: int,
    label: str,
    root: Path | None = None,
) -> list[Path]:
    """Return a deterministic order independent of the dataset location."""

    def stable_name(path: Path) -> str:
        if root is None:
            return path.as_posix()
        try:
            return path.relative_to(root).as_posix()
        except ValueError as error:
            raise ValueError(f"selection path is outside the configured root: {path}") from error

    return sorted(
        paths,
        key=lambda path: hashlib.sha256(
            f"{seed}:{label}:{stable_name(path)}".encode()
        ).digest(),
    )


def _sentence_identity(path: Path, style: str) -> str:
    suffix = f"_{style}"
    return path.stem[: -len(suffix)] if path.stem.endswith(suffix) else path.stem


def select_ears_style_pairs(
    config: BenchmarkConfig,
    speech_styles: tuple[str, ...] | None = None,
    pairs_per_style: int | None = None,
    excluded_speakers: set[str] | None = None,
    selection_namespace: str = "sigma-validation",
    split: str = "validation",
) -> list[StylePair]:
    """Select fixed speaker dyads repeated across the requested speech styles."""
    selected_styles = speech_styles or config.sigma_intelligibility.speech_styles
    selected_pairs = pairs_per_style or config.sigma_intelligibility.pairs_per_style
    if getattr(config, "frozen_manifest", None) is not None:
        from .manifests import frozen_pairs
        return frozen_pairs(config, split, selected_styles, selected_pairs)
    by_style_and_speaker: dict[str, dict[str, list[Path]]] = {
        style: {} for style in selected_styles
    }
    for path in sorted(config.ears_root.rglob("sentences_*.wav")):
        if len(path.relative_to(config.ears_root).parts) < 2:
            continue
        speaker = path.relative_to(config.ears_root).parts[0]
        if getattr(getattr(config, "system_requirements", None), "complete_cycles", False):
            from .system_requirements import control_duration_s
            required_duration = max(control_duration_s(config, d, v)
                for d in config.system_requirements.source_separations_deg
                for v in config.system_requirements.angular_velocities_deg_s)
            info = sf.info(path)
            if info.frames / info.samplerate < required_duration:
                continue
        for style in by_style_and_speaker:
            if path.stem.endswith(f"_{style}"):
                by_style_and_speaker[style].setdefault(speaker, []).append(path)
                break

    common_speakers = set.intersection(
        *(set(grouped) for grouped in by_style_and_speaker.values())
    )
    common_speakers -= excluded_speakers or set()
    speakers = _stable_order(
        [Path(speaker) for speaker in common_speakers],
        config.seed,
        f"{selection_namespace}:dyad-speakers",
    )
    required_speakers = 2 * selected_pairs
    if len(speakers) < required_speakers:
        raise ValueError(
            f"EARS subset needs {required_speakers} speakers with sentence material "
            f"in every requested style; found {len(speakers)}"
        )
    dyads = [
        (speakers[2 * index].name, speakers[2 * index + 1].name)
        for index in range(selected_pairs)
    ]

    pairs: list[StylePair] = []
    prefix = "" if selection_namespace == "sigma-validation" else f"{selection_namespace}_"
    for style in selected_styles:
        grouped = by_style_and_speaker[style]
        for pair_index in range(selected_pairs):
            target_speaker, interferer_speaker = dyads[pair_index]
            target_path = _stable_order(
                grouped[target_speaker],
                config.seed,
                f"{selection_namespace}:{style}:{pair_index}:target",
                config.ears_root,
            )[0]
            target_identity = _sentence_identity(target_path, style)
            interferer_candidates = _stable_order(
                grouped[interferer_speaker],
                config.seed,
                f"{selection_namespace}:{style}:{pair_index}:interferer",
                config.ears_root,
            )
            interferer_path = next(
                (
                    path
                    for path in interferer_candidates
                    if _sentence_identity(path, style) != target_identity
                ),
                interferer_candidates[0],
            )
            pair_id = f"{prefix}dyad_{pair_index + 1:02d}"
            item_prefix = f"{pair_id}_{style}"
            pairs.append(
                StylePair(
                    pair_id=pair_id,
                    style=style,
                    target=SpeechItem(
                        item_id=f"{item_prefix}_{target_speaker}_target",
                        speaker_id=target_speaker,
                        split=split,
                        path=target_path,
                    ),
                    interferer=SpeechItem(
                        item_id=f"{item_prefix}_{interferer_speaker}_interferer",
                        speaker_id=interferer_speaker,
                        split=split,
                        path=interferer_path,
                    ),
                )
            )
    return pairs


_mbstoi = mbstoi_score


def _candidate_sigmas(
    policy: pd.DataFrame,
    separation_deg: float,
    config: BenchmarkConfig,
) -> list[float]:
    available = list(config.spatial_envelope.sigma_values_deg)
    if config.sigma_intelligibility.candidate_mode == "all":
        return available
    subset = policy.loc[
        np.isclose(policy["source_separation_deg"], separation_deg)
    ].sort_values("rank")
    selected = subset.head(config.sigma_intelligibility.geometric_top_k)[
        "sigma_deg"
    ].astype(float).tolist()
    selected.extend(config.sigma_intelligibility.fixed_sigma_values_deg)
    return sorted(set(selected))


def _fit_length(*signals: np.ndarray) -> tuple[np.ndarray, ...]:
    length = max(len(signal) for signal in signals)
    return tuple(
        np.pad(signal, ((0, length - len(signal)), (0, 0)))
        for signal in signals
    )


def _head_angle_grid(separation_deg: float, step_deg: float) -> np.ndarray:
    lower = -separation_deg / 2.0
    upper = separation_deg / 2.0
    values = np.arange(lower, upper + step_deg * 0.25, step_deg, dtype=float)
    values = np.concatenate((values, np.asarray([lower, 0.0, upper])))
    values = np.unique(np.round(values, decimals=10))
    return values[(values >= lower) & (values <= upper)]


def _integrate_pair_scores(trials: pd.DataFrame) -> pd.DataFrame:
    angular = (
        trials.groupby(
            [
                "pair_id",
                "hrir_configuration",
                "source_separation_deg",
                "sigma_deg",
                "head_yaw_deg",
            ],
            as_index=False,
        )
        .agg(
            mbstoi=("mbstoi", "mean"),
            mbstoi_unprocessed=("mbstoi_unprocessed", "mean"),
            mbstoi_gain=("mbstoi_gain", "mean"),
            speech_style_count=("speech_style", "nunique"),
        )
    )
    group_columns = [
        "pair_id",
        "hrir_configuration",
        "source_separation_deg",
        "sigma_deg",
    ]
    rows: list[dict[str, object]] = []
    for keys, group in angular.groupby(group_columns, sort=True):
        ordered = group.sort_values("head_yaw_deg")
        angles = ordered["head_yaw_deg"].to_numpy(dtype=float)
        width = float(angles[-1] - angles[0])
        if width <= 0:
            raise ValueError("MBSTOI angular integration requires at least two head angles")
        rows.append(
            {
                **dict(zip(group_columns, keys, strict=True)),
                "head_angle_count": len(angles),
                "speech_style_count": int(ordered["speech_style_count"].max()),
                "angular_mean_mbstoi": float(
                    trapezoid(ordered["mbstoi"].to_numpy(dtype=float), angles) / width
                ),
                "angular_mean_mbstoi_unprocessed": float(
                    trapezoid(
                        ordered["mbstoi_unprocessed"].to_numpy(dtype=float), angles
                    )
                    / width
                ),
                "angular_mean_mbstoi_gain": float(
                    trapezoid(ordered["mbstoi_gain"].to_numpy(dtype=float), angles)
                    / width
                ),
            }
        )
    return pd.DataFrame(rows)


def _bootstrap_interval(
    values: np.ndarray,
    samples: int,
    seed: int,
) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(values), size=(samples, len(values)))
    means = values[indices].mean(axis=1)
    lower, upper = np.quantile(means, [0.025, 0.975])
    return float(lower), float(upper)


def summarize_sigma_intelligibility(
    trials: pd.DataFrame,
    policy: pd.DataFrame,
    practical_margin: float,
    bootstrap_samples: int = 5000,
    bootstrap_seed: int = 20261203,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    pair_scores = _integrate_pair_scores(trials)
    conditions = ["hrir_configuration", "source_separation_deg"]
    ranking = (
        pair_scores.groupby([*conditions, "sigma_deg"], as_index=False)
        .agg(
            mean_mbstoi=("angular_mean_mbstoi", "mean"),
            median_mbstoi=("angular_mean_mbstoi", "median"),
            std_mbstoi=("angular_mean_mbstoi", "std"),
            mean_mbstoi_gain=("angular_mean_mbstoi_gain", "mean"),
            median_mbstoi_gain=("angular_mean_mbstoi_gain", "median"),
            positive_gain_fraction=(
                "angular_mean_mbstoi_gain",
                lambda values: float(np.mean(values > 0)),
            ),
            speech_pair_count=("pair_id", "nunique"),
            speech_style_count=("speech_style_count", "max"),
        )
    )
    ci_rows: list[dict[str, float]] = []
    for (hrir_label, separation, sigma), group in pair_scores.groupby(
        [*conditions, "sigma_deg"], sort=True
    ):
        digest = hashlib.sha256(
            f"{bootstrap_seed}:{hrir_label}:{separation:g}:{sigma:g}".encode()
        ).digest()
        seed = int.from_bytes(digest[:8], "little")
        lower, upper = _bootstrap_interval(
            group["angular_mean_mbstoi"].to_numpy(dtype=float),
            bootstrap_samples,
            seed,
        )
        ci_rows.append(
            {
                "hrir_configuration": hrir_label,
                "source_separation_deg": float(separation),
                "sigma_deg": float(sigma),
                "ci95_low_mbstoi": lower,
                "ci95_high_mbstoi": upper,
            }
        )
    ranking = ranking.merge(pd.DataFrame(ci_rows), on=[*conditions, "sigma_deg"])
    ranking["intelligibility_rank"] = ranking.groupby(conditions)[
        "mean_mbstoi"
    ].rank(method="first", ascending=False).astype(int)
    geometric_winners = policy.loc[policy["optimal"], ["source_separation_deg", "sigma_deg"]].rename(
        columns={"sigma_deg": "geometric_sigma_deg"}
    )
    ranking = ranking.merge(geometric_winners, on="source_separation_deg", how="left")
    ranking["geometric_policy"] = np.isclose(
        ranking["sigma_deg"], ranking["geometric_sigma_deg"]
    )
    # Prefer the exact analytical candidate when supplied; the discrete-policy
    # fallback keeps legacy tables readable without relabelling them as exact.
    for keys, group in ranking.groupby(conditions):
        exact = analytical_optimal_sigma_deg(float(keys[1]))
        if np.isclose(group["sigma_deg"], exact, atol=1e-8, rtol=1e-8).any():
            ranking.loc[group.index, "geometric_policy"] = np.isclose(
                group["sigma_deg"], exact, atol=1e-8, rtol=1e-8)
    best = ranking.groupby(conditions)["mean_mbstoi"].transform("max")
    ranking["mbstoi_loss_vs_best"] = best - ranking["mean_mbstoi"]
    best_intervals = ranking.loc[
        ranking["intelligibility_rank"] == 1,
        [*conditions, "ci95_low_mbstoi", "ci95_high_mbstoi"],
    ].rename(
        columns={
            "ci95_low_mbstoi": "best_ci95_low_mbstoi",
            "ci95_high_mbstoi": "best_ci95_high_mbstoi",
        }
    )
    ranking = ranking.merge(best_intervals, on=conditions, how="left")
    # Paired loss, not overlap of marginal confidence intervals. These are
    # development comparisons against a data-selected winner, not held-out proof.
    paired_rows = []
    for keys, group in ranking.groupby(conditions, sort=True):
        selected = pair_scores.loc[
            (pair_scores["hrir_configuration"] == keys[0])
            & np.isclose(pair_scores["source_separation_deg"], keys[1])]
        wide = selected.pivot(index="pair_id", columns="sigma_deg", values="angular_mean_mbstoi")
        winner = float(group.loc[group["intelligibility_rank"] == 1, "sigma_deg"].iloc[0])
        for index, row in group.iterrows():
            differences = (wide[winner] - wide[float(row.sigma_deg)]).dropna().to_numpy()
            low, high = _bootstrap_interval(differences, bootstrap_samples, bootstrap_seed)
            paired_rows.append((index, low, high))
    for index, low, high in paired_rows:
        ranking.loc[index, "paired_loss_ci95_low"] = low
        ranking.loc[index, "paired_loss_ci95_high"] = high
    ranking["noninferior_to_best"] = ranking["paired_loss_ci95_high"] <= practical_margin
    ranking["practically_equivalent_to_best"] = (
        ranking["noninferior_to_best"]
        & (ranking["paired_loss_ci95_low"] >= -practical_margin))
    ranking = ranking.sort_values(
        [*conditions, "intelligibility_rank", "sigma_deg"]
    ).reset_index(drop=True)
    return ranking, pair_scores


def _evaluate_pair(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_config: HrirConfiguration,
    candidate_map: dict[float, tuple[float, ...]],
    metric: MbstoiFunction,
    progress: ProgressFunction | None = None,
    head_angle_step_deg: float | None = None,
) -> list[dict[str, object]]:
    evaluation_samples = int(
        round(
            config.sigma_intelligibility.evaluation_duration_s
            * config.audio.sample_rate_hz
        )
    )
    target_mono = load_speech_segment(pair.target, config)[:evaluation_samples]
    interferer_mono = load_speech_segment(pair.interferer, config)[:evaluation_samples]
    hrir = load_hrir(
        hrir_config.sofa_path,
        hrir_config.receiver_indices,
        config.audio.sample_rate_hz,
    )
    rows: list[dict[str, object]] = []
    angle_step = head_angle_step_deg or config.sigma_intelligibility.head_angle_step_deg
    for separation_deg, sigmas in sorted(candidate_map.items()):
        half_width = separation_deg / 2.0
        head_angles = _head_angle_grid(
            separation_deg, angle_step
        )
        for head_yaw_deg in head_angles:
            for interferer_side in unique_mirrored_sides(
                separation_deg,
                config.sigma_intelligibility.interferer_sides,
            ):
                target_azimuth_deg = 0.0
                interferer_azimuth_deg = interferer_side * separation_deg
                target_relative_deg = float(
                    wrap_degrees(target_azimuth_deg - head_yaw_deg)
                )
                interferer_relative_deg = float(
                    wrap_degrees(interferer_azimuth_deg - head_yaw_deg)
                )
                if config.spatial.positive_azimuth_direction == "right":
                    target_relative_deg *= -1.0
                    interferer_relative_deg *= -1.0
                target_hrir = hrir.select(target_relative_deg, config.spatial.elevation_deg)
                interferer_hrir = hrir.select(
                    interferer_relative_deg, config.spatial.elevation_deg
                )
                target = render_binaural(target_mono, target_hrir.impulse_responses)
                interferer = render_binaural(
                    interferer_mono, interferer_hrir.impulse_responses
                )
                target, interferer = _fit_length(target, interferer)
                unprocessed = target + interferer
                unprocessed_score = metric(
                    target[:, 0],
                    target[:, 1],
                    unprocessed[:, 0],
                    unprocessed[:, 1],
                    config.audio.sample_rate_hz,
                    config.sigma_intelligibility.mbstoi_grid_coarseness,
                )
                for sigma_deg in sigmas:
                    _, target_gain_db, target_gain = gaussian_attention_gain(
                        target_azimuth_deg,
                        float(head_yaw_deg),
                        sigma_deg,
                        config.attention.maximum_gain_db,
                    )
                    _, interferer_gain_db, interferer_gain = gaussian_attention_gain(
                        interferer_azimuth_deg,
                        float(head_yaw_deg),
                        sigma_deg,
                        config.attention.maximum_gain_db,
                    )
                    output = target_gain * target + interferer_gain * interferer
                    score = metric(
                        target[:, 0],
                        target[:, 1],
                        output[:, 0],
                        output[:, 1],
                        config.audio.sample_rate_hz,
                        config.sigma_intelligibility.mbstoi_grid_coarseness,
                    )
                    rows.append(
                        {
                            "pair_id": pair.pair_id,
                            "speech_style": pair.style,
                            "target_item_id": pair.target.item_id,
                            "target_path": str(pair.target.path),
                            "interferer_item_id": pair.interferer.item_id,
                            "interferer_path": str(pair.interferer.path),
                            "hats": hrir_config.hats,
                            "microphone": hrir_config.microphone,
                            "hrir_configuration": hrir_config.label,
                            "source_separation_deg": separation_deg,
                            "head_error_fraction": float(head_yaw_deg / half_width),
                            "head_yaw_deg": float(head_yaw_deg),
                            "interferer_side": interferer_side,
                            "target_relative_deg": target_relative_deg,
                            "interferer_relative_deg": interferer_relative_deg,
                            "target_selected_hrir_deg": target_hrir.selected_azimuth_deg,
                            "interferer_selected_hrir_deg": interferer_hrir.selected_azimuth_deg,
                            "sigma_deg": sigma_deg,
                            "target_gain_db": target_gain_db,
                            "interferer_gain_db": interferer_gain_db,
                            "mbstoi": score,
                            "mbstoi_unprocessed": unprocessed_score,
                            "mbstoi_gain": score - unprocessed_score,
                        }
                    )
                if progress is not None:
                    progress(1 + len(sigmas))
    return rows


def _evaluate_pair_task(
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_config: HrirConfiguration,
    candidate_map: dict[float, tuple[float, ...]],
    progress_queue: Any,
    head_angle_step_deg: float,
) -> list[dict[str, object]]:
    return _evaluate_pair(
        config,
        pair,
        hrir_config,
        candidate_map,
        _mbstoi,
        progress_queue.put,
        head_angle_step_deg,
    )


def _consume_progress(progress_queue: Any, progress: _ProgressBar) -> None:
    while True:
        increment = progress_queue.get()
        if increment is None:
            return
        progress.update(int(increment))


def _task_checkpoint_path(
    run_dir: Path,
    config: BenchmarkConfig,
    pair: StylePair,
    hrir_config: HrirConfiguration,
    candidate_map: dict[float, tuple[float, ...]],
    metric: MbstoiFunction,
    stage_name: str,
    head_angle_step_deg: float,
) -> Path:
    fingerprint_payload = {
        "pair_id": pair.pair_id,
        "target": str(pair.target.path.resolve()),
        "interferer": str(pair.interferer.path.resolve()),
        "hrir": str(hrir_config.sofa_path.resolve()),
        "receivers": list(hrir_config.receiver_indices),
        "sample_rate_hz": config.audio.sample_rate_hz,
        "evaluation_duration_s": config.sigma_intelligibility.evaluation_duration_s,
        "head_angle_step_deg": head_angle_step_deg,
        "interferer_sides": list(config.sigma_intelligibility.interferer_sides),
        "maximum_gain_db": config.attention.maximum_gain_db,
        "candidate_map": {
            f"{separation:g}": list(sigmas)
            for separation, sigmas in sorted(candidate_map.items())
        },
        "metric": f"{metric.__module__}.{metric.__qualname__}",
    }
    fingerprint_payload.update({
        "seed": config.seed, "audio": config.audio, "spatial": config.spatial,
        "target_file": pair.target.path, "interferer_file": pair.interferer.path,
        "sofa_file": hrir_config.sofa_path,
        "grid_coarseness": config.sigma_intelligibility.mbstoi_grid_coarseness,
        "implementation": implementation("sigma_intelligibility", "sigma_experiment",
                                         "metrics", "datasets", "spatial"),
    })
    token = fingerprint(fingerprint_payload)[:16]
    safe_label = re.sub(r"[^A-Za-z0-9_.-]+", "_", hrir_config.label)
    return (
        run_dir
        / "checkpoints"
        / "sigma_intelligibility"
        / f"{stage_name}__{safe_label}__{pair.pair_id}__{token}.csv"
    )


def _write_checkpoint(path: Path, rows: list[dict[str, object]]) -> None:
    atomic_csv(pd.DataFrame(rows), path)


def _coarse_candidate_map(
    policy: pd.DataFrame,
    config: BenchmarkConfig,
) -> dict[float, tuple[float, ...]]:
    available = sorted(config.spatial_envelope.sigma_values_deg)
    minimum = available[0]
    step = config.sigma_intelligibility.coarse_sigma_step_deg
    coarse = {
        value
        for value in available
        if np.isclose((value - minimum) % step, 0.0, atol=1e-8)
    }
    coarse.add(available[-1])
    coarse.update(config.sigma_intelligibility.fixed_sigma_values_deg)
    candidate_map: dict[float, tuple[float, ...]] = {}
    for separation in config.spatial_envelope.source_separations_deg:
        geometric = policy.loc[
            np.isclose(policy["source_separation_deg"], separation) & policy["optimal"],
            "sigma_deg",
        ]
        selected = set(coarse)
        if not geometric.empty:
            selected.add(float(geometric.iloc[0]))
        selected.add(analytical_optimal_sigma_deg(float(separation)))
        candidate_map[float(separation)] = tuple(sorted(selected))
    return candidate_map


def _refined_candidate_map(
    coarse_map: dict[float, tuple[float, ...]],
    coarse_ranking: pd.DataFrame,
    config: BenchmarkConfig,
) -> dict[float, tuple[float, ...]]:
    available = config.spatial_envelope.sigma_values_deg
    radius = config.sigma_intelligibility.refinement_radius_deg
    refined: dict[float, tuple[float, ...]] = {}
    for separation, coarse_sigmas in coarse_map.items():
        winners = coarse_ranking.loc[
                np.isclose(coarse_ranking["source_separation_deg"], separation)
                & (coarse_ranking["intelligibility_rank"] == 1),
                "sigma_deg",
            ].to_numpy(dtype=float)
        selected = set(coarse_sigmas)
        selected.update(value for value in available if any(abs(value - winner) <= radius for winner in winners))
        refined[separation] = tuple(sorted(selected))
    return refined


def _select_convergence_pairs(
    pairs: list[StylePair], count: int
) -> list[StylePair]:
    dyad_ids = list(dict.fromkeys(pair.pair_id for pair in pairs))[:count]
    selected_ids = set(dyad_ids)
    return [pair for pair in pairs if pair.pair_id in selected_ids]


def _evaluate_stage(
    config: BenchmarkConfig,
    run_dir: Path,
    pairs: list[StylePair],
    candidate_map: dict[float, tuple[float, ...]],
    metric: MbstoiFunction,
    stage_name: str,
    head_angle_step_deg: float,
) -> tuple[list[dict[str, object]], int]:
    candidate_map = {
        separation: tuple(sigmas)
        for separation, sigmas in candidate_map.items()
        if sigmas
    }
    if not candidate_map:
        return [], 0
    tasks = [
        (pair, hrir_config)
        for hrir_config in config.spatial_envelope.hrir_configurations
        for pair in pairs
    ]
    calls_per_task = sum(
        len(unique_mirrored_sides(separation, config.sigma_intelligibility.interferer_sides))
        * len(_head_angle_grid(separation, head_angle_step_deg))
        * (len(sigmas) + 1)
        for separation, sigmas in candidate_map.items()
    )
    estimated_calls = len(tasks) * calls_per_task
    LOGGER.info(
        "%s: %d pair/HATS tasks and %d estimated MBSTOI calls",
        stage_name,
        len(tasks),
        estimated_calls,
    )
    workers = config.sigma_intelligibility.workers or min(
        8, os.cpu_count() or 1, len(tasks)
    )
    rows: list[dict[str, object]] = []
    pending: list[tuple[StylePair, HrirConfiguration, Path]] = []
    for pair, hrir_config in tasks:
        checkpoint = _task_checkpoint_path(
            run_dir,
            config,
            pair,
            hrir_config,
            candidate_map,
            metric,
            stage_name,
            head_angle_step_deg,
        )
        if checkpoint.is_file():
            rows.extend(pd.read_csv(checkpoint).to_dict(orient="records"))
            LOGGER.info(
                "%s checkpoint loaded: %s (%s)",
                stage_name,
                pair.pair_id,
                hrir_config.label,
            )
        else:
            pending.append((pair, hrir_config, checkpoint))
    progress = _ProgressBar(
        estimated_calls,
        completed=(len(tasks) - len(pending)) * calls_per_task,
        label=stage_name,
    )
    try:
        if metric is _mbstoi and workers > 1:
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
                                _evaluate_pair_task,
                                config,
                                pair,
                                hrir_config,
                                candidate_map,
                                progress_queue,
                                head_angle_step_deg,
                            ): (pair, hrir_config, checkpoint)
                            for pair, hrir_config, checkpoint in pending
                        }
                        for completed, future in enumerate(
                            as_completed(futures), start=1
                        ):
                            task_rows = future.result()
                            rows.extend(task_rows)
                            pair, hrir_config, checkpoint = futures[future]
                            _write_checkpoint(checkpoint, task_rows)
                            LOGGER.info(
                                "%s pair completed %d/%d: %s (%s)",
                                stage_name,
                                completed,
                                len(pending),
                                pair.pair_id,
                                hrir_config.label,
                            )
                finally:
                    progress_queue.put(None)
                    progress_thread.join()
        else:
            for completed, (pair, hrir_config, checkpoint) in enumerate(
                pending, start=1
            ):
                task_rows = _evaluate_pair(
                    config,
                    pair,
                    hrir_config,
                    candidate_map,
                    metric,
                    progress.update,
                    head_angle_step_deg,
                )
                rows.extend(task_rows)
                _write_checkpoint(checkpoint, task_rows)
                LOGGER.info(
                    "%s pair completed %d/%d: %s (%s)",
                    stage_name,
                    completed,
                    len(pending),
                    pair.pair_id,
                    hrir_config.label,
                )
    finally:
        progress.close()
    return rows, estimated_calls


def run_sigma_intelligibility(
    config: BenchmarkConfig,
    run_dir: Path,
    metric: MbstoiFunction = _mbstoi,
) -> tuple[Path, Path, Path] | None:
    if not config.sigma_intelligibility.enabled:
        return None
    configure_cache(run_dir)
    policy_path = run_dir / "metrics" / "sigma_policy_by_separation.csv"
    if not policy_path.is_file():
        raise FileNotFoundError(f"missing geometric sigma policy: {policy_path}")
    policy = pd.read_csv(policy_path)
    pairs = select_ears_style_pairs(config)
    mode = config.sigma_intelligibility.candidate_mode
    if mode == "coarse_to_fine":
        coarse_map = _coarse_candidate_map(policy, config)
        coarse_rows, coarse_calls = _evaluate_stage(
            config,
            run_dir,
            pairs,
            coarse_map,
            metric,
            "MBSTOI coarse",
            config.sigma_intelligibility.head_angle_step_deg,
        )
        coarse_trials = pd.DataFrame(coarse_rows)
        coarse_ranking, _ = summarize_sigma_intelligibility(
            coarse_trials,
            policy,
            config.sigma_intelligibility.practical_equivalence_margin,
            config.sigma_intelligibility.bootstrap_samples,
            config.sigma_intelligibility.bootstrap_seed,
        )
        candidate_map = _refined_candidate_map(coarse_map, coarse_ranking, config)
        missing_map = {
            separation: tuple(sorted(set(sigmas) - set(coarse_map[separation])))
            for separation, sigmas in candidate_map.items()
        }
        refined_rows, refined_calls = _evaluate_stage(
            config,
            run_dir,
            pairs,
            missing_map,
            metric,
            "MBSTOI refine",
            config.sigma_intelligibility.head_angle_step_deg,
        )
        rows = coarse_rows + refined_rows
        estimated_metric_calls = coarse_calls + refined_calls
    else:
        candidate_map = {
            float(separation): tuple(sorted(set(_candidate_sigmas(policy, separation, config))
                | {analytical_optimal_sigma_deg(float(separation))}))
            for separation in config.spatial_envelope.source_separations_deg
        }
        rows, estimated_metric_calls = _evaluate_stage(
            config,
            run_dir,
            pairs,
            candidate_map,
            metric,
            "MBSTOI",
            config.sigma_intelligibility.head_angle_step_deg,
        )

    if not rows:
        raise RuntimeError("MBSTOI evaluation produced no rows")

    metrics_dir = run_dir / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    trials_path = metrics_dir / "sigma_intelligibility_trials.csv"
    pair_scores_path = metrics_dir / "sigma_intelligibility_pair_scores.csv"
    ranking_path = metrics_dir / "sigma_intelligibility_ranking.csv"
    trials = pd.DataFrame(rows).sort_values(
        [
            "hrir_configuration",
            "pair_id",
            "source_separation_deg",
            "sigma_deg",
            "head_yaw_deg",
            "interferer_side",
        ]
    )
    ranking, pair_scores = summarize_sigma_intelligibility(
        trials,
        policy,
        config.sigma_intelligibility.practical_equivalence_margin,
        config.sigma_intelligibility.bootstrap_samples,
        config.sigma_intelligibility.bootstrap_seed,
    )
    convergence_summary: dict[str, object] | None = None
    if (
        mode == "coarse_to_fine"
        and config.sigma_intelligibility.convergence_enabled
    ):
        convergence_separation = (
            config.sigma_intelligibility.convergence_separation_deg
        )
        convergence_pairs = _select_convergence_pairs(
            pairs, config.sigma_intelligibility.convergence_pair_count
        )
        exhaustive_map = {
            convergence_separation: tuple(
                config.spatial_envelope.sigma_values_deg
            ) + (analytical_optimal_sigma_deg(convergence_separation),)
        }
        exhaustive_rows, convergence_calls = _evaluate_stage(
            config,
            run_dir,
            convergence_pairs,
            exhaustive_map,
            metric,
            "MBSTOI convergence",
            config.sigma_intelligibility.convergence_head_angle_step_deg,
        )
        estimated_metric_calls += convergence_calls
        exhaustive_trials = pd.DataFrame(exhaustive_rows)
        exhaustive_ranking, _ = summarize_sigma_intelligibility(
            exhaustive_trials,
            policy,
            config.sigma_intelligibility.practical_equivalence_margin,
            config.sigma_intelligibility.bootstrap_samples,
            config.sigma_intelligibility.bootstrap_seed,
        )
        convergence_pair_ids = {pair.pair_id for pair in convergence_pairs}
        adaptive_trials = trials.loc[
            trials["pair_id"].isin(convergence_pair_ids)
            & np.isclose(
                trials["source_separation_deg"], convergence_separation
            )
        ]
        adaptive_ranking, _ = summarize_sigma_intelligibility(
            adaptive_trials,
            policy,
            config.sigma_intelligibility.practical_equivalence_margin,
            config.sigma_intelligibility.bootstrap_samples,
            config.sigma_intelligibility.bootstrap_seed,
        )
        checks = []
        for label in exhaustive_ranking["hrir_configuration"].unique():
            dense = exhaustive_ranking.loc[exhaustive_ranking["hrir_configuration"] == label]
            reduced = adaptive_ranking.loc[adaptive_ranking["hrir_configuration"] == label]
            exhaustive_best = dense.loc[dense["intelligibility_rank"] == 1].iloc[0]
            adaptive_best = reduced.loc[reduced["intelligibility_rank"] == 1].iloc[0]
            exhaustive_at_adaptive = dense.loc[
                np.isclose(dense["sigma_deg"], adaptive_best.sigma_deg)].iloc[0]
            checks.append((float(exhaustive_best.mean_mbstoi - exhaustive_at_adaptive.mean_mbstoi),
                           str(label), exhaustive_best, adaptive_best, exhaustive_at_adaptive))
        _, worst_label, exhaustive_best, adaptive_best, exhaustive_at_adaptive = max(checks, key=lambda c: c[0])
        convergence_loss = float(
            exhaustive_best.mean_mbstoi - exhaustive_at_adaptive.mean_mbstoi
        )
        tolerance = config.sigma_intelligibility.convergence_mbstoi_tolerance
        convergence_summary = {
            "worst_hrir_configuration": worst_label,
            "configuration_losses": {c[1]: c[0] for c in checks},
            "source_separation_deg": convergence_separation,
            "pair_ids": sorted(convergence_pair_ids),
            "adaptive_head_angle_step_deg": config.sigma_intelligibility.head_angle_step_deg,
            "exhaustive_head_angle_step_deg": config.sigma_intelligibility.convergence_head_angle_step_deg,
            "adaptive_best_sigma_deg": float(adaptive_best.sigma_deg),
            "exhaustive_best_sigma_deg": float(exhaustive_best.sigma_deg),
            "sigma_difference_deg": float(
                abs(adaptive_best.sigma_deg - exhaustive_best.sigma_deg)
            ),
            "exhaustive_best_mean_mbstoi": float(exhaustive_best.mean_mbstoi),
            "exhaustive_mean_mbstoi_at_adaptive_sigma": float(
                exhaustive_at_adaptive.mean_mbstoi
            ),
            "mbstoi_loss_from_adaptive_search": convergence_loss,
            "mbstoi_tolerance": tolerance,
            "passed": convergence_loss <= tolerance,
        }
        exhaustive_trials.to_csv(
            metrics_dir / "sigma_intelligibility_convergence_trials.csv",
            index=False,
        )
        pd.DataFrame([convergence_summary]).to_csv(
            metrics_dir / "sigma_intelligibility_convergence.csv",
            index=False,
        )
        if not convergence_summary["passed"]:
            raise RuntimeError(
                f"Coarse-to-fine audit failed: worst-HATS loss {convergence_loss:.6f} > {tolerance:.6f}. "
                "Use the dense grid or revise the search on development data.")
    trials.to_csv(trials_path, index=False)
    pair_scores.to_csv(pair_scores_path, index=False)
    ranking.to_csv(ranking_path, index=False)
    write_comparison_groups(config, ranking, metrics_dir / "sigma_comparison_groups.csv")
    contrasts = []
    for (label, separation), group in ranking.groupby(["hrir_configuration", "source_separation_deg"]):
        winner = float(group.loc[group["intelligibility_rank"] == 1, "sigma_deg"].iloc[0])
        analytical = float(group.loc[group["geometric_policy"], "sigma_deg"].iloc[0])
        scores = pair_scores.loc[(pair_scores["hrir_configuration"] == label)
            & np.isclose(pair_scores["source_separation_deg"], separation)]
        wide = scores.pivot(index="pair_id", columns="sigma_deg", values="angular_mean_mbstoi")
        for pair_id, values in wide.iterrows():
            contrasts.append({"pair_id": pair_id, "hrir_configuration": label,
                "source_separation_deg": separation, "paired_policy_loss": values[winner] - values[analytical],
                "scope": "development comparison; winner selected on these data"})
    atomic_csv(pd.DataFrame(contrasts), metrics_dir / "sigma_policy_contrasts.csv")

    winners = ranking.loc[ranking["intelligibility_rank"] == 1]
    geometric = ranking.loc[ranking["geometric_policy"]]
    summary = {
        "scope": "model-based validation; not a human perceptual experiment",
        "metric": "MBSTOI without a hearing-loss model",
        "speech_styles": list(config.sigma_intelligibility.speech_styles),
        "pairs_per_style": config.sigma_intelligibility.pairs_per_style,
        "pair_level_analysis_unit_count": len({pair.pair_id for pair in pairs}),
        "style_condition_count": len(pairs),
        "candidate_mode": config.sigma_intelligibility.candidate_mode,
        "coarse_sigma_step_deg": config.sigma_intelligibility.coarse_sigma_step_deg,
        "refinement_radius_deg": config.sigma_intelligibility.refinement_radius_deg,
        "sigma_grid_deg": list(config.spatial_envelope.sigma_values_deg),
        "head_angle_step_deg": config.sigma_intelligibility.head_angle_step_deg,
        "estimated_metric_calls": estimated_metric_calls,
        "angular_aggregation": "trapezoidal mean over [-separation/2, +separation/2]",
        "uncertainty_unit": "fixed speaker dyad; speech styles averaged within dyad",
        "bootstrap_samples": config.sigma_intelligibility.bootstrap_samples,
        "practical_equivalence_margin": config.sigma_intelligibility.practical_equivalence_margin,
        "checkpoint_directory": str(
            run_dir / "checkpoints" / "sigma_intelligibility"
        ),
        "convergence": convergence_summary,
        "winners": winners.to_dict(orient="records"),
        "geometric_policy": geometric.to_dict(orient="records"),
    }
    (run_dir / "sigma_intelligibility_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8"
    )
    report = [
        "# Experiment I: Binaural Intelligibility Validation",
        "",
        f"This validation uses {config.sigma_intelligibility.pairs_per_style} fixed speaker dyads repeated across each",
        "configured EARS speech-production style. Styles are averaged within dyad before",
        "bootstrap inference. MBSTOI is evaluated against the",
        "clean binaural target image under perfect, zero-delay source estimates.",
        "Scores are integrated over head angle before aggregation by pair. It predicts",
        "intelligibility and is not a listening test.",
        "",
        "| HATS/microphone | Separation (deg) | Analytical sigma (deg) | MBSTOI-best sigma (deg) | Policy MBSTOI, mean [95% CI] | Loss from best | Paired noninferiority |",
        "|---|---:|---:|---:|---:|---:|:---:|",
    ]
    for (label, separation), condition in ranking.groupby(["hrir_configuration", "source_separation_deg"], sort=True):
        best_row = winners.loc[
            np.isclose(winners["source_separation_deg"], separation)
            & (winners["hrir_configuration"] == label)
        ].iloc[0]
        policy_row = geometric.loc[
            np.isclose(geometric["source_separation_deg"], separation)
            & (geometric["hrir_configuration"] == label)
        ].iloc[0]
        report.append(
            f"| {label} | {separation:g} | {policy_row.sigma_deg:g} | {best_row.sigma_deg:g} | "
            f"{policy_row.mean_mbstoi:.4f} "
            f"[{policy_row.ci95_low_mbstoi:.4f}, {policy_row.ci95_high_mbstoi:.4f}] | "
            f"{policy_row.mbstoi_loss_vs_best:.4f} | "
            f"{'yes' if policy_row.noninferior_to_best else 'no'} |"
        )
    if convergence_summary is not None:
        report.extend(
            [
                "",
                "## Coarse-to-Fine Convergence Audit",
                "",
                "| Separation (deg) | Adaptive sigma (deg) | Exhaustive sigma (deg) | MBSTOI loss | Tolerance | Passed |",
                "|---:|---:|---:|---:|---:|:---:|",
                f"| {convergence_summary['source_separation_deg']:g} | "
                f"{convergence_summary['adaptive_best_sigma_deg']:g} | "
                f"{convergence_summary['exhaustive_best_sigma_deg']:g} | "
                f"{convergence_summary['mbstoi_loss_from_adaptive_search']:.4f} | "
                f"{convergence_summary['mbstoi_tolerance']:.4f} | "
                f"{'yes' if convergence_summary['passed'] else 'no'} |",
            ]
        )
    (run_dir / "sigma_intelligibility_results.md").write_text(
        "\n".join(report) + "\n", encoding="utf-8"
    )
    return trials_path, pair_scores_path, ranking_path
