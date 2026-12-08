from __future__ import annotations

import csv
import json
import logging
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import soundfile as sf

from .attention import gaussian_attention_gain
from .config import validate_paths
from .datasets import discover_ears, load_speech_segment, make_scene_plan, select_speech
from .metrics import (
    binaural_intelligibility_metrics,
    mbstoi_score,
    separator_metrics,
    system_metrics,
)
from .models import BenchmarkConfig, SceneRecord
from .oracles import oracle_estimates, reinforce_scene
from .spatial import HrirDatabase, render_binaural, wrap_degrees
from .sigma_experiment import run_sigma_experiment
from .sigma_experiment import analytical_optimal_sigma_deg
from .sigma_intelligibility import _ProgressBar, run_sigma_intelligibility
from .provenance import (atomic_csv, atomic_text, configure_cache, fingerprint,
                         preparation_payload, require_compatible_run, implementation, file_digest)


LOGGER = logging.getLogger("aar_benchmark")
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_SEPARATOR_OUTPUT_KIND = "independent_binaural_source_estimates"


def _json_ready(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, float) and np.isinf(value):
        return "infinity"
    if isinstance(value, dict):
        return {key: _json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(item) for item in value]
    return value


def write_json(path: Path, payload: dict[str, Any]) -> None:
    atomic_text(path, json.dumps(_json_ready(payload), indent=2, sort_keys=True))


def read_audio(path: Path, expected_rate: int) -> np.ndarray:
    audio, rate = sf.read(path, always_2d=True, dtype="float64")
    if rate != expected_rate:
        raise ValueError(f"sample-rate mismatch for {path}: {rate} != {expected_rate}")
    if audio.shape[1] != 2:
        raise ValueError(f"expected stereo audio in {path}, got {audio.shape[1]} channels")
    return audio


def write_audio(path: Path, audio: np.ndarray, sample_rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, np.asarray(audio, dtype=np.float32), sample_rate, subtype="FLOAT")


def git_revision(path: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def doctor(config: BenchmarkConfig) -> dict[str, Any]:
    errors = validate_paths(config)
    report: dict[str, Any] = {
        "python": sys.version,
        "platform": platform.platform(),
        "errors": errors,
    }
    if not errors:
        speakers = discover_ears(config.ears_root)
        hrir = HrirDatabase(
            config.mmhr_sofa,
            config.spatial.receiver_indices,
            config.audio.sample_rate_hz,
        )
        report.update(
            {
                "ears_speakers": len(speakers),
                "ears_audio_files": sum(len(files) for files in speakers.values()),
                "sofa_measurements": hrir.measurement_count,
                "sofa_source_rate_hz": hrir.source_rate,
                "benchmark_rate_hz": hrir.output_rate,
            }
        )
        report["hrir_configurations"] = []
        from .spatial import load_hrir
        for entry in config.spatial_envelope.hrir_configurations:
            database = load_hrir(entry.sofa_path, entry.receiver_indices, config.audio.sample_rate_hz)
            report["hrir_configurations"].append({
                "label": entry.label, "sha256": file_digest(entry.sofa_path),
                "receiver_indices": entry.receiver_indices,
                "comparison_groups": entry.comparison_groups,
                "receiver_map_status": "configured; requires documented anatomical verification",
                "measurement_count": database.measurement_count,
                "directions": [{"requested": angle,
                    "selected": database.select(angle, config.spatial.elevation_deg).selected_azimuth_deg}
                    for angle in (-90, 0, 90, 180)],
            })
        if config.sigma_intelligibility.enabled or config.system_requirements.enabled:
            from .haspi_requirements import _system_pairs
            from .sigma_intelligibility import select_ears_style_pairs
            try:
                validation = select_ears_style_pairs(config)
                pairs = _system_pairs(config) if config.system_requirements.enabled else validation
                report["validation_dyads"] = len({p.pair_id for p in validation})
                report["system_dyads"] = len({p.pair_id for p in pairs})
            except ValueError as error:
                errors.append(str(error))
    return report


def _head_yaw(config: BenchmarkConfig, source_a_azimuth_deg: float) -> float:
    if config.attention.head_yaw_mode == "source_a":
        return source_a_azimuth_deg
    return config.attention.head_yaw_deg


def _scene_angles(config: BenchmarkConfig, scene: SceneRecord) -> tuple[float, float]:
    head_yaw_deg = _head_yaw(config, scene.source_a_azimuth_deg)
    relative_a = float(wrap_degrees(scene.source_a_azimuth_deg - head_yaw_deg))
    relative_b = float(wrap_degrees(scene.source_b_azimuth_deg - head_yaw_deg))
    if config.spatial.positive_azimuth_direction == "right":
        return -relative_a, -relative_b
    return relative_a, relative_b


def _scene_gains(config: BenchmarkConfig, scene_meta: dict[str, Any]) -> tuple[float, float, dict[str, Any]]:
    head_yaw_deg = float(scene_meta["head_yaw_deg"])
    separation = abs(float(wrap_degrees(
        scene_meta["source_b_azimuth_deg"] - scene_meta["source_a_azimuth_deg"])))
    sigma_deg = analytical_optimal_sigma_deg(separation)
    a = gaussian_attention_gain(
        scene_meta["source_a_azimuth_deg"],
        head_yaw_deg,
        sigma_deg,
        config.attention.maximum_gain_db,
    )
    b = gaussian_attention_gain(
        scene_meta["source_b_azimuth_deg"],
        head_yaw_deg,
        sigma_deg,
        config.attention.maximum_gain_db,
    )
    metadata = {
        "head_yaw_mode": config.attention.head_yaw_mode,
        "head_yaw_deg": head_yaw_deg,
        "sigma_deg": sigma_deg,
        "sigma_policy": "analytical_circular",
        "maximum_gain_db": config.attention.maximum_gain_db,
        "source_a_attention": a[0],
        "source_a_gain_db": a[1],
        "source_a_gain_linear": a[2],
        "source_b_attention": b[0],
        "source_b_gain_db": b[1],
        "source_b_gain_linear": b[2],
    }
    return a[2], b[2], metadata


def _prepare_scene(
    config: BenchmarkConfig,
    hrir: HrirDatabase,
    scene: SceneRecord,
    scene_dir: Path,
) -> dict[str, Any]:
    mono_a = load_speech_segment(scene.source_a, config)
    mono_b = load_speech_segment(scene.source_b, config)
    sofa_a, sofa_b = _scene_angles(config, scene)
    selection_a = hrir.select(sofa_a, config.spatial.elevation_deg)
    selection_b = hrir.select(sofa_b, config.spatial.elevation_deg)
    source_a = render_binaural(mono_a, selection_a.impulse_responses)
    source_b = render_binaural(mono_b, selection_b.impulse_responses)
    length = max(len(source_a), len(source_b))
    source_a = np.pad(source_a, ((0, length - len(source_a)), (0, 0)))
    source_b = np.pad(source_b, ((0, length - len(source_b)), (0, 0)))
    mixture = source_a + source_b

    write_audio(scene_dir / "source_A.wav", source_a, config.audio.sample_rate_hz)
    write_audio(scene_dir / "source_B.wav", source_b, config.audio.sample_rate_hz)
    write_audio(scene_dir / "mixture.wav", mixture, config.audio.sample_rate_hz)
    metadata: dict[str, Any] = {
        "scene_id": scene.scene_id,
        "split": scene.split,
        "sample_rate_hz": config.audio.sample_rate_hz,
        "source_a_item_id": scene.source_a.item_id,
        "source_a_speaker_id": scene.source_a.speaker_id,
        "source_a_path": str(scene.source_a.path),
        "source_b_item_id": scene.source_b.item_id,
        "source_b_speaker_id": scene.source_b.speaker_id,
        "source_b_path": str(scene.source_b.path),
        "source_a_azimuth_deg": scene.source_a_azimuth_deg,
        "source_b_azimuth_deg": scene.source_b_azimuth_deg,
        "head_yaw_mode": config.attention.head_yaw_mode,
        "head_yaw_deg": _head_yaw(config, scene.source_a_azimuth_deg),
        "sofa_file": str(config.mmhr_sofa),
        "sofa_positive_azimuth_direction": "left",
        "configured_positive_azimuth_direction": config.spatial.positive_azimuth_direction,
        "source_a_hrir": asdict(selection_a),
        "source_b_hrir": asdict(selection_b),
        "separator_contract": {
            "input": "mixture.wav",
            "expected_outputs": ["estimate_A.wav", "estimate_B.wav", "result.json"],
            "output_channels": ["left", "right"],
        },
    }
    metadata["source_a_hrir"].pop("impulse_responses")
    metadata["source_b_hrir"].pop("impulse_responses")
    _, _, attention = _scene_gains(config, metadata)
    metadata["attention"] = attention
    write_json(scene_dir / "scene.json", metadata)
    return metadata


def _evaluate_oracles(config: BenchmarkConfig, run_dir: Path, scene_meta: list[dict[str, Any]]) -> None:
    configure_cache(run_dir)
    separator_rows: list[dict[str, Any]] = []
    system_rows: list[dict[str, Any]] = []
    progress = _ProgressBar(
        len(scene_meta) * (len(config.oracle_conditions) + 1),
        label="oracle MBSTOI",
    )
    try:
        for scene_index, metadata in enumerate(scene_meta, start=1):
            scene_id = metadata["scene_id"]
            LOGGER.info(
                "oracle scene %d/%d: %s (%d conditions)",
                scene_index,
                len(scene_meta),
                scene_id,
                len(config.oracle_conditions),
            )
            scene_dir = run_dir / "scenes" / scene_id
            token = fingerprint({
                "metadata": metadata, "conditions": config.oracle_conditions,
                "gain": config.attention.maximum_gain_db, "audio": config.audio,
                "coarseness": config.sigma_intelligibility.mbstoi_grid_coarseness,
                "source_a": scene_dir / "source_A.wav", "source_b": scene_dir / "source_B.wav",
                "implementation": implementation("pipeline", "metrics", "oracles", "sigma_experiment"),
            })
            checkpoint = run_dir / "checkpoints" / "oracles" / f"{scene_id}__{token}.json"
            if checkpoint.is_file():
                saved = json.loads(checkpoint.read_text())
                separator_rows.extend(saved["separator"])
                system_rows.extend(saved["system"])
                progress.update(len(config.oracle_conditions) + 1)
                continue
            separator_start, system_start = len(separator_rows), len(system_rows)
            source_a = read_audio(scene_dir / "source_A.wav", config.audio.sample_rate_hz)
            source_b = read_audio(scene_dir / "source_B.wav", config.audio.sample_rate_hz)
            direct = source_a + source_b
            gain_a, gain_b, attention = _scene_gains(config, metadata)
            ideal_output = reinforce_scene(direct, source_a, source_b, gain_a, gain_b)
            ideal_mbstoi = mbstoi_score(
                source_a[:, 0],
                source_a[:, 1],
                ideal_output[:, 0],
                ideal_output[:, 1],
                config.audio.sample_rate_hz,
                config.sigma_intelligibility.mbstoi_grid_coarseness,
            )
            progress.update(1)

            for condition in config.oracle_conditions:
                if condition.name == "UNPROC":
                    output = direct.copy()
                    estimate_a = estimate_b = None
                else:
                    delay_samples = int(
                        round(
                            condition.delay_ms
                            * config.audio.sample_rate_hz
                            / 1000.0
                        )
                    )
                    estimate_a, estimate_b = oracle_estimates(
                        source_a,
                        source_b,
                        delay_samples,
                        condition.leakage_db,
                    )
                    output = reinforce_scene(
                        direct, estimate_a, estimate_b, gain_a, gain_b
                    )
                    aligned_a = _aligned_for_separator_metric(
                        estimate_a, delay_samples
                    )
                    aligned_b = _aligned_for_separator_metric(
                        estimate_b, delay_samples
                    )
                    valid_length = len(source_a) - delay_samples
                    if valid_length < int(0.5 * config.audio.sample_rate_hz):
                        raise ValueError(
                            "oracle delay leaves too little aligned audio in "
                            f"{condition.name} for {scene_id}"
                        )
                    separator_rows.append(
                        {
                            "scene_id": scene_id,
                            "split": metadata["split"],
                            "condition": condition.name,
                            "delay_ms": condition.delay_ms,
                            "leakage_db": condition.leakage_db,
                            **separator_metrics(
                                aligned_a[:valid_length],
                                aligned_b[:valid_length],
                                source_a[:valid_length],
                                source_b[:valid_length],
                            ),
                        }
                    )
                system_rows.append(
                    {
                        "scene_id": scene_id,
                        "split": metadata["split"],
                        "condition": condition.name,
                        "delay_ms": condition.delay_ms,
                        "leakage_db": condition.leakage_db,
                        **attention,
                        **system_metrics(
                            output, ideal_output, source_a, source_b
                        ),
                        **binaural_intelligibility_metrics(
                            output,
                            ideal_output,
                            source_a,
                            config.audio.sample_rate_hz,
                            config.sigma_intelligibility.mbstoi_grid_coarseness,
                            oracle_score=ideal_mbstoi,
                        ),
                    }
                )
                progress.update(1)
            atomic_text(checkpoint, json.dumps({
                "separator": separator_rows[separator_start:], "system": system_rows[system_start:]}))
    finally:
        progress.close()
    metrics_dir = run_dir / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(separator_rows).to_csv(metrics_dir / "oracle_separator_metrics.csv", index=False)
    pd.DataFrame(system_rows).to_csv(metrics_dir / "oracle_system_metrics.csv", index=False)


def prepare_run(
    config: BenchmarkConfig,
    run_id: str | None = None,
    overwrite: bool = False,
    evaluate_oracles: bool = True,
) -> Path:
    errors = validate_paths(config)
    if errors:
        raise ValueError("; ".join(errors))
    run_dir = config.output_root / (run_id or config.experiment_id)
    if run_dir.exists():
        if not overwrite:
            raise FileExistsError(f"run directory already exists: {run_dir}")
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True)
    configure_cache(run_dir)

    speech = select_speech(config)
    scenes = make_scene_plan(config, speech)
    hrir = HrirDatabase(
        config.mmhr_sofa,
        config.spatial.receiver_indices,
        config.audio.sample_rate_hz,
    )
    scene_meta = [
        _prepare_scene(config, hrir, scene, run_dir / "scenes" / scene.scene_id)
        for scene in scenes
    ]

    with (run_dir / "speech_manifest.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["item_id", "speaker_id", "split", "path"])
        writer.writeheader()
        writer.writerows(
            {
                "item_id": item.item_id,
                "speaker_id": item.speaker_id,
                "split": item.split,
                "path": item.path,
            }
            for item in speech
        )
    pd.DataFrame(scene_meta).drop(columns=["source_a_hrir", "source_b_hrir", "separator_contract", "attention"]).to_csv(
        run_dir / "scene_manifest.csv", index=False
    )
    write_json(
        run_dir / "run_manifest.json",
        {
            "experiment_id": config.experiment_id,
            "run_id": run_dir.name,
            "seed": config.seed,
            "benchmark_git_revision": git_revision(REPOSITORY_ROOT),
            "separator_submodule_revision": git_revision(
                REPOSITORY_ROOT / "external" / "jaes-special-issue-nov26"
            ),
            "python": sys.version,
            "platform": platform.platform(),
            "config": asdict(config),
            "scene_count": len(scenes),
            "signal_model": "direct + (gain_A - 1) * estimate_A + (gain_B - 1) * estimate_B",
        },
    )
    atomic_text(run_dir / "preparation_fingerprint.json", json.dumps({
        "fingerprint": fingerprint(preparation_payload(config)),
        "inputs": {str(item.path): file_digest(item.path) for item in speech},
    }, indent=2))
    if evaluate_oracles:
        _evaluate_oracles(config, run_dir, scene_meta)
    LOGGER.info("prepared %d scenes in %s", len(scenes), run_dir)
    return run_dir


def reevaluate_oracles(config: BenchmarkConfig, run_dir: Path) -> tuple[Path, Path]:
    if not run_dir.is_dir():
        raise FileNotFoundError(f"run directory not found: {run_dir}")
    scene_paths = sorted((run_dir / "scenes").glob("*/scene.json"))
    if not scene_paths:
        raise FileNotFoundError(f"no prepared scenes found in {run_dir / 'scenes'}")
    scene_meta = [
        json.loads(path.read_text(encoding="utf-8")) for path in scene_paths
    ]
    require_compatible_run(config, run_dir)
    for path, metadata in zip(scene_paths, scene_meta, strict=True):
        _, _, attention = _scene_gains(config, metadata)
        metadata["attention_sigma_deg"] = attention["sigma_deg"]
        metadata["attention"] = attention
        write_json(path, metadata)
    _evaluate_oracles(config, run_dir, scene_meta)
    build_oracle_report(run_dir)
    return (
        run_dir / "metrics" / "oracle_separator_metrics.csv",
        run_dir / "metrics" / "oracle_system_metrics.csv",
    )


def _fit_length(audio: np.ndarray, length: int) -> np.ndarray:
    if len(audio) >= length:
        return audio[:length]
    return np.pad(audio, ((0, length - len(audio)), (0, 0)))


def _aligned_for_separator_metric(audio: np.ndarray, delay_samples: int) -> np.ndarray:
    if delay_samples <= 0:
        return audio
    aligned = np.zeros_like(audio)
    if delay_samples < len(audio):
        aligned[:-delay_samples] = audio[delay_samples:]
    return aligned


def evaluate_separator(
    config: BenchmarkConfig,
    run_dir: Path,
    separator_name: str,
    estimates_root: Path,
    overwrite: bool = False,
) -> Path:
    configure_cache(run_dir)
    require_compatible_run(config, run_dir)
    separator_name = separator_name.strip()
    if not separator_name or any(char in separator_name for char in "/\\"):
        raise ValueError("separator name must be a simple non-empty name")
    destination = run_dir / "separators" / separator_name
    metrics_path = run_dir / "metrics" / f"separator_{separator_name}.csv"
    if destination.exists() or metrics_path.exists():
        if not overwrite:
            raise FileExistsError(f"separator evaluation already exists: {separator_name}")
        shutil.rmtree(destination, ignore_errors=True)
        metrics_path.unlink(missing_ok=True)

    rows: list[dict[str, Any]] = []
    scene_dirs = sorted(path for path in (run_dir / "scenes").iterdir() if path.is_dir())
    for scene_dir in scene_dirs:
        metadata = json.loads((scene_dir / "scene.json").read_text(encoding="utf-8"))
        estimate_dir = estimates_root / scene_dir.name
        result_path = estimate_dir / "result.json"
        if not result_path.is_file():
            raise FileNotFoundError(f"missing separator metadata: {result_path}")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        required_metadata = {"sample_rate_hz", "delay_samples", "model_revision", "output_kind"}
        missing_metadata = sorted(required_metadata - set(result))
        if missing_metadata:
            raise ValueError(f"missing fields in {result_path}: {', '.join(missing_metadata)}")
        if int(result.get("sample_rate_hz", -1)) != config.audio.sample_rate_hz:
            raise ValueError(f"sample-rate mismatch in {result_path}")
        if result["output_kind"] != EXPECTED_SEPARATOR_OUTPUT_KIND:
            raise ValueError(
                f"unsupported output_kind in {result_path}: {result['output_kind']!r}; "
                f"expected {EXPECTED_SEPARATOR_OUTPUT_KIND!r}"
            )
        delay_samples = int(result.get("delay_samples", 0))
        if delay_samples < 0:
            raise ValueError(f"negative delay in {result_path}")
        if result.get("mixture_sha256") is not None and result["mixture_sha256"] != file_digest(scene_dir / "mixture.wav"):
            raise ValueError(f"Separator input checksum differs for {scene_dir.name}")
        if (run_dir / "batch_manifest.json").is_file() and result.get("mixture_sha256") is None:
            raise ValueError("Factorial estimates must record mixture_sha256; use run-adapter or add it in Brian's adaptor.")

        source_a = read_audio(scene_dir / "source_A.wav", config.audio.sample_rate_hz)
        source_b = read_audio(scene_dir / "source_B.wav", config.audio.sample_rate_hz)
        direct = source_a + source_b
        estimate_a = _fit_length(read_audio(estimate_dir / "estimate_A.wav", config.audio.sample_rate_hz), len(direct))
        estimate_b = _fit_length(read_audio(estimate_dir / "estimate_B.wav", config.audio.sample_rate_hz), len(direct))
        aligned_a = _aligned_for_separator_metric(estimate_a, delay_samples)
        aligned_b = _aligned_for_separator_metric(estimate_b, delay_samples)
        valid_length = len(direct) - delay_samples if delay_samples < len(direct) else 0
        if valid_length < int(0.5 * config.audio.sample_rate_hz):
            raise ValueError(f"too little aligned audio remains for {scene_dir.name}")

        gain_a, gain_b, attention = _scene_gains(config, metadata)
        oracle_output = reinforce_scene(direct, source_a, source_b, gain_a, gain_b)
        output = reinforce_scene(direct, estimate_a, estimate_b, gain_a, gain_b)
        output_dir = destination / scene_dir.name
        write_audio(output_dir / "output.wav", output, config.audio.sample_rate_hz)
        shutil.copy2(result_path, output_dir / "result.json")
        rows.append(
            {
                "scene_id": scene_dir.name,
                "split": metadata["split"],
                "separator": separator_name,
                "delay_samples": delay_samples,
                "delay_ms": 1000.0 * delay_samples / config.audio.sample_rate_hz,
                "model_revision": result.get("model_revision", "unknown"),
                "output_kind": result["output_kind"],
                **{key: metadata[key] for key in ("pair_id", "speech_style", "hrir_configuration",
                    "hats", "microphone", "source_separation_deg", "interferer_side") if key in metadata},
                "delay_measurement_status": result.get("delay_measurement", {}).get("status", "declared_only"),
                "inference_rtf": result.get("runtime", {}).get("rtf", float("nan")),
                "runtime_measurement_scope": result.get("runtime", {}).get("scope", "not_measured"),
                **attention,
                **separator_metrics(
                    aligned_a[:valid_length],
                    aligned_b[:valid_length],
                    source_a[:valid_length],
                    source_b[:valid_length],
                    config.audio.sample_rate_hz,
                ),
                **system_metrics(output, oracle_output, source_a, source_b),
                **binaural_intelligibility_metrics(
                    output,
                    oracle_output,
                    source_a,
                    config.audio.sample_rate_hz,
                    config.sigma_intelligibility.mbstoi_grid_coarseness,
                ),
            }
        )
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(metrics_path, index=False)
    write_json(
        destination / "evaluation_manifest.json",
        {
            "separator": separator_name,
            "estimates_root": str(estimates_root),
            "scene_count": len(rows),
            "separator_metrics_alignment": "declared fixed delay removed over valid overlap",
            "system_metrics_alignment": "no delay compensation; compared with ORACLE0 output",
            "signal_model": "direct + (gain_A - 1) * estimate_A + (gain_B - 1) * estimate_B",
        },
    )
    LOGGER.info("evaluated separator %s over %d scenes", separator_name, len(rows))
    return metrics_path


def _aggregate_metrics(
    frame: pd.DataFrame,
    group_columns: list[str],
    metric_columns: list[str],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for keys, group in frame.groupby(group_columns, dropna=False, sort=True):
        key_values = keys if isinstance(keys, tuple) else (keys,)
        row = dict(zip(group_columns, key_values, strict=True))
        row["scene_count"] = len(group)
        for column in metric_columns:
            if column not in group:
                continue
            row[f"{column}_mean"] = float(group[column].mean())
            row[f"{column}_std"] = float(group[column].std(ddof=1)) if len(group) > 1 else 0.0
        rows.append(row)
    return pd.DataFrame(rows)


def build_oracle_report(run_dir: Path) -> tuple[Path, Path]:
    metrics_dir = run_dir / "metrics"
    system_path = metrics_dir / "oracle_system_metrics.csv"
    separator_path = metrics_dir / "oracle_separator_metrics.csv"
    if not system_path.is_file() or not separator_path.is_file():
        raise FileNotFoundError(f"oracle metrics are incomplete in {metrics_dir}")

    system = pd.read_csv(system_path)
    separator = pd.read_csv(separator_path)
    system_metrics_columns = [
        "output_snr_vs_oracle_db",
        "output_si_sdr_vs_oracle_db",
        "output_tir_improvement_db",
        "oracle_tir_improvement_db",
        "delta_tir_vs_oracle_db",
        "gain_error_a_db",
        "gain_error_b_db",
    ]
    separator_metrics_columns = [
        "separator_si_sdr_a_db",
        "separator_si_sdr_b_db",
        "separator_a_target_retention_db",
        "separator_b_target_retention_db",
        "separator_a_leakage_ratio_db",
        "separator_b_leakage_ratio_db",
    ]
    comparison = _aggregate_metrics(
        system,
        ["condition", "split", "delay_ms", "leakage_db"],
        system_metrics_columns,
    )
    separator_comparison = _aggregate_metrics(
        separator,
        ["condition", "split", "delay_ms", "leakage_db"],
        separator_metrics_columns,
    )
    separator_comparison = separator_comparison.drop(columns=["scene_count"], errors="ignore")
    comparison = comparison.merge(
        separator_comparison,
        on=["condition", "split", "delay_ms", "leakage_db"],
        how="left",
        validate="one_to_one",
    ).sort_values(["split", "condition"])
    comparison_path = metrics_dir / "oracle_comparison.csv"
    comparison.to_csv(comparison_path, index=False)

    conditions = sorted(system["condition"].unique().tolist())
    imperfect = [name for name in conditions if name not in {"UNPROC", "ORACLE0"}]
    summary_path = run_dir / "oracle_summary.json"
    write_json(
        summary_path,
        {
            "run_dir": str(run_dir),
            "reference_conditions": [name for name in ("UNPROC", "ORACLE0") if name in conditions],
            "imperfect_oracle_conditions": imperfect,
            "comparison_rows": len(comparison),
            "separator_diagnostics_alignment": "declared delay removed over valid overlap",
            "system_comparison_alignment": "no delay compensation; every output compared with ORACLE0",
            "primary_system_fields": [
                "output_tir_improvement_db",
                "delta_tir_vs_oracle_db",
                "gain_error_a_db",
                "gain_error_b_db",
            ],
        },
    )
    return comparison_path, summary_path


def run_oracle_pipeline(
    config: BenchmarkConfig,
    run_id: str | None = None,
    overwrite: bool = False,
) -> Path:
    LOGGER.info("Phase A: preparing binaural scenes")
    run_dir = prepare_run(
        config, run_id, overwrite, evaluate_oracles=False
    )
    LOGGER.info("Phase A: deriving and validating the sigma policy")
    run_sigma_experiment(config, run_dir)
    run_sigma_intelligibility(config, run_dir)
    LOGGER.info("Phase A: evaluating controlled oracle conditions")
    reevaluate_oracles(config, run_dir)
    from .spatial_envelope import run_spatial_envelope

    LOGGER.info("Phase A: evaluating the spatial operating envelope")
    run_spatial_envelope(config, run_dir)
    build_oracle_report(run_dir)
    return run_dir


def run_separator_pipeline(
    config: BenchmarkConfig,
    run_dir: Path,
    separator_name: str,
    estimates_root: Path,
    overwrite: bool = False,
) -> Path:
    evaluate_separator(config, run_dir, separator_name, estimates_root, overwrite)
    build_report(run_dir)
    return run_dir


def build_report(run_dir: Path) -> Path:
    metrics_dir = run_dir / "metrics"
    tables: dict[str, Any] = {}
    separator_frames: list[pd.DataFrame] = []
    for path in sorted(metrics_dir.glob("*.csv")):
        frame = pd.read_csv(path)
        numeric = frame.select_dtypes(include="number")
        tables[path.stem] = {
            "rows": len(frame),
            "numeric_mean": numeric.mean(numeric_only=True).to_dict(),
            "numeric_median": numeric.median(numeric_only=True).to_dict(),
        }
        if (
            path.name.startswith("separator_")
            and path.name != "separator_comparison.csv"
            and "separator" in frame.columns
        ):
            separator_frames.append(frame)
    if separator_frames:
        combined = pd.concat(separator_frames, ignore_index=True)
        comparison_metrics = [
            "delay_ms",
            "separator_si_sdr_a_db",
            "separator_si_sdr_b_db",
            "separator_a_target_retention_db",
            "separator_b_target_retention_db",
            "separator_a_leakage_ratio_db",
            "separator_b_leakage_ratio_db",
            "output_snr_vs_oracle_db",
            "output_si_sdr_vs_oracle_db",
            "output_tir_improvement_db",
            "oracle_tir_improvement_db",
            "delta_tir_vs_oracle_db",
            "gain_error_a_db",
            "gain_error_b_db",
            "output_mbstoi",
            "oracle_mbstoi",
            "mbstoi_loss_vs_oracle",
            "separator_a_ild_error_db",
            "separator_b_ild_error_db",
            "separator_a_itd_error_us",
            "separator_b_itd_error_us",
            "separator_a_unexplained_energy_fraction",
            "separator_b_unexplained_energy_fraction",
            "inference_rtf",
        ]
        available = [column for column in comparison_metrics if column in combined.columns]
        comparison = _aggregate_metrics(
            combined,
            ["separator", "split"],
            available,
        ).sort_values(["split", "separator"])
        comparison.to_csv(metrics_dir / "separator_comparison.csv", index=False)
        tables["separator_comparison"] = {
            "rows": len(comparison),
            "separators": sorted(comparison["separator"].unique().tolist()),
        }
    report_path = run_dir / "summary.json"
    write_json(report_path, {"run_dir": str(run_dir), "tables": tables})
    return report_path
