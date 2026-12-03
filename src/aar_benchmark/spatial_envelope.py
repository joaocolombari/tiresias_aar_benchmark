from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .attention import gaussian_attention_gain
from .datasets import load_speech_segment, make_scene_plan, select_speech
from .models import BenchmarkConfig
from .spatial import HrirDatabase, render_binaural


EPS = 1e-12


def _angle_token(value: float) -> str:
    sign = "m" if value < 0 else "p"
    magnitude = f"{abs(value):05.1f}".replace(".", "p")
    return f"{sign}{magnitude}"


def _spatial_scene_id(
    pair_id: str,
    hrir_configuration: str,
    center_deg: float,
    separation_deg: float,
) -> str:
    configuration = re.sub(r"[^A-Za-z0-9]+", "-", hrir_configuration).strip("-")
    return (
        f"{pair_id}__{configuration}__c{_angle_token(center_deg)}"
        f"__s{float(separation_deg):05.1f}".replace(".", "p")
    )


def _condition_leakages(config: BenchmarkConfig) -> tuple[float, ...]:
    values = {
        float(condition.leakage_db)
        for condition in config.oracle_conditions
        if condition.name != "UNPROC" and np.isclose(condition.delay_ms, 0.0)
    }
    return tuple(sorted(values, key=lambda value: (not np.isinf(value), -value)))


def _effective_source_gains(
    gain_a_linear: float,
    gain_b_linear: float,
    leakage_sdr_db: float,
) -> tuple[float, float]:
    leakage = 0.0 if np.isinf(leakage_sdr_db) else 10.0 ** (-leakage_sdr_db / 20.0)
    effective_a = gain_a_linear + leakage * (gain_b_linear - 1.0)
    effective_b = gain_b_linear + leakage * (gain_a_linear - 1.0)
    return effective_a, effective_b


def _energy_tir(target: np.ndarray, interferer: np.ndarray) -> tuple[float, float, float]:
    target_energy = np.sum(target**2, axis=0)
    interferer_energy = np.sum(interferer**2, axis=0)
    per_ear = 10.0 * np.log10((target_energy + EPS) / (interferer_energy + EPS))
    binaural = 10.0 * np.log10(
        (float(np.sum(target_energy)) + EPS) / (float(np.sum(interferer_energy)) + EPS)
    )
    return float(per_ear[0]), float(per_ear[1]), float(binaural)


def _targets(source_a_deg: float, source_b_deg: float) -> tuple[str, ...]:
    error_a = abs(source_a_deg)
    error_b = abs(source_b_deg)
    if np.isclose(error_a, error_b):
        return ("A", "B")
    return ("A",) if error_a < error_b else ("B",)


def _geometry_grid(config: BenchmarkConfig) -> list[tuple[float, float, float, float]]:
    lower, upper = config.spatial_envelope.source_azimuth_range_deg
    geometries: list[tuple[float, float, float, float]] = []
    for center in config.spatial_envelope.scene_centers_deg:
        for separation in config.spatial_envelope.source_separations_deg:
            source_a = center - separation / 2.0
            source_b = center + separation / 2.0
            if source_a >= lower and source_b <= upper:
                geometries.append((center, separation, source_a, source_b))
    if not geometries:
        raise ValueError("spatial envelope grid contains no valid source geometry")
    return geometries


def run_spatial_envelope(config: BenchmarkConfig, run_dir: Path) -> Path:
    speech = select_speech(config)
    scenes = make_scene_plan(config, speech)
    geometries = _geometry_grid(config)
    speech_cache = {
        item.item_id: load_speech_segment(item, config)
        for item in speech
    }
    rows: list[dict[str, Any]] = []
    leakage_rows: list[dict[str, Any]] = []
    leakage_values = _condition_leakages(config)

    for hrir_configuration in config.spatial_envelope.hrir_configurations:
        hrir = HrirDatabase(
            hrir_configuration.sofa_path,
            hrir_configuration.receiver_indices,
            config.audio.sample_rate_hz,
        )
        for scene in scenes:
            mono_a = speech_cache[scene.source_a.item_id]
            mono_b = speech_cache[scene.source_b.item_id]
            for center, separation, source_a_deg, source_b_deg in geometries:
                selection_a = hrir.select(source_a_deg, config.spatial.elevation_deg)
                selection_b = hrir.select(source_b_deg, config.spatial.elevation_deg)
                source_a = render_binaural(mono_a, selection_a.impulse_responses)
                source_b = render_binaural(mono_b, selection_b.impulse_responses)
                length = max(len(source_a), len(source_b))
                source_a = np.pad(source_a, ((0, length - len(source_a)), (0, 0)))
                source_b = np.pad(source_b, ((0, length - len(source_b)), (0, 0)))

                for target_name in _targets(source_a_deg, source_b_deg):
                    if target_name == "A":
                        target_signal, interferer_signal = source_a, source_b
                        target_deg, interferer_deg = source_a_deg, source_b_deg
                    else:
                        target_signal, interferer_signal = source_b, source_a
                        target_deg, interferer_deg = source_b_deg, source_a_deg
                    input_left, input_right, input_binaural = _energy_tir(
                        target_signal, interferer_signal
                    )

                    for sigma_deg in config.spatial_envelope.sigma_values_deg:
                        _, target_gain_db, target_gain_linear = gaussian_attention_gain(
                            target_deg,
                            0.0,
                            sigma_deg,
                            config.attention.maximum_gain_db,
                        )
                        _, interferer_gain_db, interferer_gain_linear = gaussian_attention_gain(
                            interferer_deg,
                            0.0,
                            sigma_deg,
                            config.attention.maximum_gain_db,
                        )
                        delta_tir = target_gain_db - interferer_gain_db
                        output_left = input_left + delta_tir
                        output_right = input_right + delta_tir
                        output_binaural = input_binaural + delta_tir
                        base_row = {
                            "spatial_scene_id": _spatial_scene_id(
                                scene.scene_id,
                                hrir_configuration.label,
                                center,
                                separation,
                            ),
                            "pair_id": scene.scene_id,
                            "split": scene.split,
                            "source_a_item_id": scene.source_a.item_id,
                            "source_b_item_id": scene.source_b.item_id,
                            "hats": hrir_configuration.hats,
                            "microphone": hrir_configuration.microphone,
                            "hrir_configuration": hrir_configuration.label,
                            "sofa_path": str(hrir_configuration.sofa_path),
                            "receiver_left": hrir_configuration.receiver_indices[0],
                            "receiver_right": hrir_configuration.receiver_indices[1],
                            "scene_center_deg": center,
                            "source_separation_deg": separation,
                            "source_a_azimuth_deg": source_a_deg,
                            "source_b_azimuth_deg": source_b_deg,
                            "source_a_selected_hrir_deg": selection_a.selected_azimuth_deg,
                            "source_b_selected_hrir_deg": selection_b.selected_azimuth_deg,
                            "target": target_name,
                            "target_azimuth_deg": target_deg,
                            "interferer_azimuth_deg": interferer_deg,
                            "target_angular_error_deg": abs(target_deg),
                            "interferer_angular_error_deg": abs(interferer_deg),
                            "sigma_deg": sigma_deg,
                            "target_gain_db": target_gain_db,
                            "interferer_gain_db": interferer_gain_db,
                            "delta_tir_db": delta_tir,
                            "input_tir_left_db": input_left,
                            "input_tir_right_db": input_right,
                            "input_tir_binaural_db": input_binaural,
                            "output_tir_left_db": output_left,
                            "output_tir_right_db": output_right,
                            "output_tir_binaural_db": output_binaural,
                            "output_tir_better_ear_db": max(output_left, output_right),
                            "output_tir_worse_ear_db": min(output_left, output_right),
                        }
                        rows.append(base_row)

                        if target_name == "A":
                            gain_a_linear = target_gain_linear
                            gain_b_linear = interferer_gain_linear
                        else:
                            gain_a_linear = interferer_gain_linear
                            gain_b_linear = target_gain_linear
                        for leakage_sdr_db in leakage_values:
                            effective_a, effective_b = _effective_source_gains(
                                gain_a_linear,
                                gain_b_linear,
                                leakage_sdr_db,
                            )
                            if target_name == "A":
                                target_effective = effective_a
                                interferer_effective = effective_b
                            else:
                                target_effective = effective_b
                                interferer_effective = effective_a
                            effective_delta_tir = 20.0 * np.log10(
                                (abs(target_effective) + EPS)
                                / (abs(interferer_effective) + EPS)
                            )
                            leakage_rows.append(
                                {
                                    **base_row,
                                    "leakage_sdr_db": leakage_sdr_db,
                                    "target_effective_gain_db": 20.0
                                    * np.log10(abs(target_effective) + EPS),
                                    "interferer_effective_gain_db": 20.0
                                    * np.log10(abs(interferer_effective) + EPS),
                                    "delta_tir_db": effective_delta_tir,
                                    "output_tir_left_db": input_left + effective_delta_tir,
                                    "output_tir_right_db": input_right + effective_delta_tir,
                                    "output_tir_binaural_db": input_binaural
                                    + effective_delta_tir,
                                }
                            )

    metrics_dir = run_dir / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = metrics_dir / "spatial_envelope_metrics.csv"
    frame = pd.DataFrame(rows)
    frame.to_csv(metrics_path, index=False)
    leakage_frame = pd.DataFrame(leakage_rows)
    leakage_frame.to_csv(metrics_dir / "spatial_leakage_metrics.csv", index=False)
    manifest_columns = [
        "spatial_scene_id",
        "pair_id",
        "split",
        "source_a_item_id",
        "source_b_item_id",
        "hats",
        "microphone",
        "hrir_configuration",
        "sofa_path",
        "receiver_left",
        "receiver_right",
        "scene_center_deg",
        "source_separation_deg",
        "source_a_azimuth_deg",
        "source_b_azimuth_deg",
        "source_a_selected_hrir_deg",
        "source_b_selected_hrir_deg",
    ]
    frame[manifest_columns].drop_duplicates().to_csv(
        run_dir / "spatial_scene_manifest.csv", index=False
    )
    summary = {
        "rows": len(frame),
        "leakage_rows": len(leakage_frame),
        "speech_pairs": int(frame["pair_id"].nunique()),
        "hrir_configurations": sorted(frame["hrir_configuration"].unique().tolist()),
        "scene_centers_deg": sorted(frame["scene_center_deg"].unique().tolist()),
        "source_separations_deg": sorted(frame["source_separation_deg"].unique().tolist()),
        "sigma_values_deg": sorted(frame["sigma_deg"].unique().tolist()),
        "leakage_sdr_db": [
            "infinity" if np.isinf(value) else value for value in leakage_values
        ],
        "target_rule": "source nearest to head-forward direction; both sources on angular ties",
        "interpretation": {
            "delta_tir_db": "controller selectivity; independent of HRIR for perfect scalar source gains",
            "output_tir_binaural_db": "absolute acoustic output TIR; includes HATS and microphone response",
        },
    }
    (run_dir / "spatial_envelope_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8"
    )
    return metrics_path
