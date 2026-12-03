from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.integrate import trapezoid

from .attention import gaussian_attention_gain
from .models import BenchmarkConfig


def _gain_db(angle_deg: float, head_error_deg: float, sigma_deg: float, maximum_gain_db: float) -> float:
    return gaussian_attention_gain(
        angle_deg,
        head_error_deg,
        sigma_deg,
        maximum_gain_db,
    )[1]


def run_sigma_experiment(config: BenchmarkConfig, run_dir: Path) -> tuple[Path, Path, Path]:
    rows: list[dict[str, float]] = []
    physical_rows: list[dict[str, float]] = []
    ranking_rows: list[dict[str, float | int | bool]] = []

    for separation_deg in config.spatial_envelope.source_separations_deg:
        half_width = separation_deg / 2.0
        head_errors = np.arange(-half_width, half_width + 0.5, 1.0)
        if not np.isclose(head_errors[-1], half_width):
            head_errors = np.append(head_errors, half_width)

        separation_results: list[dict[str, float | int | bool]] = []
        for sigma_deg in config.spatial_envelope.sigma_values_deg:
            target_azimuth_deg = -half_width
            interferer_azimuth_deg = half_width
            for head_yaw_deg in np.arange(-90.0, 91.0, 1.0):
                target_gain_db = _gain_db(
                    target_azimuth_deg,
                    float(head_yaw_deg),
                    sigma_deg,
                    config.attention.maximum_gain_db,
                )
                interferer_gain_db = _gain_db(
                    interferer_azimuth_deg,
                    float(head_yaw_deg),
                    sigma_deg,
                    config.attention.maximum_gain_db,
                )
                physical_rows.append(
                    {
                        "source_separation_deg": separation_deg,
                        "sigma_deg": sigma_deg,
                        "head_yaw_deg": float(head_yaw_deg),
                        "target_azimuth_deg": target_azimuth_deg,
                        "interferer_azimuth_deg": interferer_azimuth_deg,
                        "target_gain_db": target_gain_db,
                        "interferer_gain_db": interferer_gain_db,
                        "delta_tir_db": target_gain_db - interferer_gain_db,
                    }
                )

            curve: list[float] = []
            target_curve: list[float] = []
            for head_error_deg in head_errors:
                target_gain_db = _gain_db(
                    0.0,
                    float(head_error_deg),
                    sigma_deg,
                    config.attention.maximum_gain_db,
                )
                interferer_left_gain_db = _gain_db(
                    -separation_deg,
                    float(head_error_deg),
                    sigma_deg,
                    config.attention.maximum_gain_db,
                )
                interferer_right_gain_db = _gain_db(
                    separation_deg,
                    float(head_error_deg),
                    sigma_deg,
                    config.attention.maximum_gain_db,
                )
                mean_interferer_gain_db = (
                    interferer_left_gain_db + interferer_right_gain_db
                ) / 2.0
                mean_delta_tir_db = target_gain_db - mean_interferer_gain_db
                curve.append(mean_delta_tir_db)
                target_curve.append(target_gain_db)
                rows.append(
                    {
                        "source_separation_deg": separation_deg,
                        "sigma_deg": sigma_deg,
                        "head_error_deg": float(head_error_deg),
                        "target_gain_db": target_gain_db,
                        "interferer_left_gain_db": interferer_left_gain_db,
                        "interferer_right_gain_db": interferer_right_gain_db,
                        "mean_interferer_gain_db": mean_interferer_gain_db,
                        "mean_delta_tir_db": mean_delta_tir_db,
                    }
                )

            curve_array = np.asarray(curve)
            target_array = np.asarray(target_curve)
            angular_mean = float(
                trapezoid(curve_array, head_errors) / (head_errors[-1] - head_errors[0])
            )
            aligned_index = int(np.argmin(np.abs(head_errors)))
            separation_results.append(
                {
                    "source_separation_deg": separation_deg,
                    "sigma_deg": sigma_deg,
                    "sigma_to_separation_ratio": sigma_deg / separation_deg,
                    "sigma_le_half_separation": sigma_deg <= half_width,
                    "angular_mean_delta_tir_db": angular_mean,
                    "aligned_delta_tir_db": float(curve_array[aligned_index]),
                    "minimum_delta_tir_db": float(np.min(curve_array)),
                    "target_gain_at_boundary_db": float(
                        (target_array[0] + target_array[-1]) / 2.0
                    ),
                }
            )

        ordered = sorted(
            separation_results,
            key=lambda row: (-float(row["angular_mean_delta_tir_db"]), float(row["sigma_deg"])),
        )
        for rank, result in enumerate(ordered, start=1):
            result["rank"] = rank
            result["optimal"] = rank == 1
            ranking_rows.append(result)

    metrics_dir = run_dir / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    curve_path = metrics_dir / "sigma_operating_envelope.csv"
    physical_path = metrics_dir / "sigma_physical_envelope.csv"
    ranking_path = metrics_dir / "sigma_policy_by_separation.csv"
    curve_frame = pd.DataFrame(rows)
    physical_frame = pd.DataFrame(physical_rows)
    ranking_frame = pd.DataFrame(ranking_rows)
    curve_frame.to_csv(curve_path, index=False)
    physical_frame.to_csv(physical_path, index=False)
    ranking_frame.to_csv(ranking_path, index=False)

    winners = ranking_frame.loc[ranking_frame["optimal"]].sort_values("source_separation_deg")
    summary = {
        "definition": {
            "target_azimuth_deg": 0.0,
            "interferer_azimuths_deg": "balanced at plus and minus source separation",
            "head_error_interval": "[-source_separation/2, +source_separation/2]",
            "primary_score": "trapezoidal angular mean of balanced delta TIR",
            "physical_figure": {
                "head_yaw_range_deg": [-90.0, 90.0],
                "target_azimuth": "-source_separation/2",
                "interferer_azimuth": "+source_separation/2",
            },
        },
        "winners": winners.to_dict(orient="records"),
    }
    (run_dir / "sigma_experiment_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8"
    )
    report_lines = [
        "# Experiment I: Geometry-Dependent Sigma",
        "",
        "The target is fixed at 0 degrees and the interferer is balanced at",
        "plus and minus the source separation. Head error spans half the",
        "separation in either direction. The primary score is the normalized",
        "trapezoidal area of the balanced delta-TIR curve.",
        "",
        "| Separation (deg) | Selected sigma (deg) | Sigma/separation | Angular-mean delta TIR (dB) | Aligned delta TIR (dB) |",
        "|---:|---:|---:|---:|---:|",
    ]
    for row in winners.itertuples(index=False):
        report_lines.append(
            f"| {row.source_separation_deg:g} | {row.sigma_deg:g} | "
            f"{row.sigma_to_separation_ratio:.3f} | "
            f"{row.angular_mean_delta_tir_db:.3f} | {row.aligned_delta_tir_db:.3f} |"
        )
    report_lines.extend(
        [
            "",
            "This controller-level result does not by itself establish speech",
            "intelligibility. The selected policy must be frozen on validation",
            "conditions and evaluated later with rendered speech.",
        ]
    )
    (run_dir / "sigma_experiment_results.md").write_text(
        "\n".join(report_lines) + "\n", encoding="utf-8"
    )
    return curve_path, physical_path, ranking_path
