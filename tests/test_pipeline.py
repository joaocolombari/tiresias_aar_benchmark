from __future__ import annotations

import json
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
import pytest
import soundfile as sf
import yaml

from aar_benchmark.config import ConfigError, load_config
from aar_benchmark.figures import (
    _haspi_frames,
    _plot_haspi_control_delay,
    _plot_haspi_separator_benefit,
    generate_figures,
)
from aar_benchmark.pipeline import (
    build_oracle_report,
    build_report,
    doctor,
    evaluate_separator,
    prepare_run,
    run_oracle_pipeline,
    run_separator_pipeline,
)


def _write_ears(root: Path, sample_rate: int) -> None:
    time = np.arange(sample_rate, dtype=float) / sample_rate
    for speaker_index in range(6):
        speaker = root / f"speaker_{speaker_index:02d}"
        speaker.mkdir(parents=True)
        for utterance_index in range(2):
            frequency = 180.0 + 37.0 * speaker_index + 11.0 * utterance_index
            audio = 0.1 * np.sin(2.0 * np.pi * frequency * time)
            sf.write(speaker / f"utterance_{utterance_index}.wav", audio, sample_rate)


def _write_sofa(path: Path, sample_rate: int) -> None:
    positions = np.array(
        [
            [-60.0, 0.0, 1.0],
            [-30.0, 0.0, 1.0],
            [0.0, 0.0, 1.0],
            [30.0, 0.0, 1.0],
            [60.0, 0.0, 1.0],
        ]
    )
    impulses = np.zeros((len(positions), 2, 16), dtype=np.float64)
    for index in range(len(positions)):
        impulses[index, 0, 1 + (index % 2)] = 1.0 - 0.03 * index
        impulses[index, 1, 2 - (index % 2)] = 0.85 + 0.02 * index
    with h5py.File(path, "w") as handle:
        handle.create_dataset("Data.IR", data=impulses)
        handle.create_dataset("Data.SamplingRate", data=np.array([sample_rate], dtype=float))
        handle.create_dataset("SourcePosition", data=positions)


def test_haspi_figures_use_pair_scores_and_keep_audiograms_separate(
    tmp_path: Path,
) -> None:
    run_dir = tmp_path / "run"
    metrics_dir = run_dir / "metrics"
    metrics_dir.mkdir(parents=True)
    profiles = ("NH", "N1", "N3", "N5", "S1", "S2")
    separator_rows: list[dict[str, object]] = []
    control_rows: list[dict[str, object]] = []
    for pair_index in range(3):
        for profile_index, profile in enumerate(profiles):
            for separation in (30.0, 60.0, 90.0):
                for sdr in (float("inf"), 20.0, 10.0, 0.0):
                    separator_rows.append(
                        {
                            "pair_id": f"pair_{pair_index}",
                            "hrir_configuration": "KEMAR / ears",
                            "audiogram": profile,
                            "source_separation_deg": separation,
                            "separator_sdr_db": sdr,
                            "haspi_gain_over_unprocessed_mean": (
                                0.02 * pair_index
                                + 0.001 * separation
                                - 0.005 * profile_index
                                - (0.0 if np.isinf(sdr) else 0.001 * (20.0 - sdr))
                            ),
                            "haspi_loss_vs_ideal_mean": (
                                0.0 if np.isinf(sdr) else 0.002 * (20.0 - sdr)
                            ),
                        }
                    )
                for velocity in (30.0, 60.0, 120.0):
                    for delay in (0.0, 20.0, 40.0):
                        control_rows.append(
                            {
                                "pair_id": f"pair_{pair_index}",
                                "hrir_configuration": "KEMAR / ears",
                                "audiogram": profile,
                                "source_separation_deg": separation,
                                "angular_velocity_deg_s": velocity,
                                "control_delay_ms": delay,
                                "haspi_loss_vs_ideal_mean": (
                                    0.001 * pair_index
                                    + 0.00002 * velocity * delay
                                    + 0.001 * profile_index
                                ),
                            }
                        )
    pd.DataFrame(separator_rows).to_csv(
        metrics_dir / "haspi_separator_pair_scores.csv", index=False
    )
    pd.DataFrame(control_rows).to_csv(
        metrics_dir / "haspi_control_pair_scores.csv", index=False
    )

    frames = _haspi_frames(run_dir)
    assert set(frames) == {"control", "separator"}
    separator_figure = _plot_haspi_separator_benefit(
        frames["separator"], "KEMAR / ears"
    )
    control_figure = _plot_haspi_control_delay(frames["control"], "KEMAR / ears")
    separator_path = tmp_path / "separator.png"
    control_path = tmp_path / "control.png"
    separator_figure.savefig(separator_path)
    control_figure.savefig(control_path)
    assert separator_path.stat().st_size > 1000
    assert control_path.stat().st_size > 1000


def _write_config(path: Path, ears: Path, sofa: Path, output: Path, sample_rate: int) -> None:
    payload = {
        "experiment_id": "synthetic_pilot",
        "seed": 2026,
        "paths": {
            "ears_root": str(ears),
            "mmhr_sofa": str(sofa),
            "output_root": str(output),
        },
        "audio": {
            "sample_rate_hz": sample_rate,
            "segment_duration_s": 0.75,
            "source_rms_dbfs": -26.0,
        },
        "speech": {
            "speakers": {"train": 2, "validation": 2, "test": 2},
            "segments_per_speaker": 2,
            "scenes": {"train": 1, "validation": 1, "test": 1},
        },
        "spatial": {
            "receiver_indices": [0, 1],
            "elevation_deg": 0.0,
            "positive_azimuth_direction": "left",
            "geometries_deg": [[-30.0, 30.0]],
        },
        "attention": {
            "head_yaw_mode": "source_a",
            "head_yaw_deg": -30.0,
            "sigma_deg": 30.0,
            "maximum_gain_db": 10.0,
        },
        "spatial_envelope": {
            "hrir_configurations": [
                {
                    "hats": "SYNTHETIC",
                    "microphone": "ears",
                    "sofa_path": str(sofa),
                    "receiver_indices": [0, 1],
                },
                {
                    "hats": "SYNTHETIC-B",
                    "microphone": "ears",
                    "sofa_path": str(sofa),
                    "receiver_indices": [1, 0],
                },
            ],
            "scene_centers_deg": [-30.0, 0.0, 30.0],
            "source_separations_deg": [30.0, 60.0],
            "source_azimuth_range_deg": [-90.0, 90.0],
            "sigma_values_deg": [20.0, 30.0],
        },
        "oracles": {
            "conditions": [
                {"name": "UNPROC", "delay_ms": 0.0, "leakage_db": float("inf")},
                {"name": "ORACLE0", "delay_ms": 0.0, "leakage_db": float("inf")},
                {"name": "ORACLE-T10", "delay_ms": 10.0, "leakage_db": float("inf")},
                {"name": "ORACLE-L10", "delay_ms": 0.0, "leakage_db": 10.0},
            ]
        },
    }
    path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")


def test_validation_and_test_can_have_different_dyad_counts(
    tmp_path: Path,
) -> None:
    pilot_path = Path(__file__).parents[1] / "configs" / "pilot.yaml"
    payload = yaml.safe_load(pilot_path.read_text(encoding="utf-8"))
    payload["system_requirements"]["pairs_per_style"] = 2
    config_path = tmp_path / "mismatched_dyads.yaml"
    config_path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")

    config = load_config(config_path)
    assert config.sigma_intelligibility.pairs_per_style == 3
    assert config.system_requirements.pairs_per_style == 2


def test_complete_synthetic_pipeline(tmp_path: Path) -> None:
    sample_rate = 8000
    ears = tmp_path / "EARS"
    sofa = tmp_path / "MMHR.sofa"
    output = tmp_path / "outputs"
    config_path = tmp_path / "config.yaml"
    _write_ears(ears, sample_rate)
    _write_sofa(sofa, sample_rate)
    _write_config(config_path, ears, sofa, output, sample_rate)
    config = load_config(config_path)

    assert doctor(config)["errors"] == []
    run_dir = run_oracle_pipeline(config, "pilot")

    speech = pd.read_csv(run_dir / "speech_manifest.csv")
    split_speakers = {
        split: set(group["speaker_id"])
        for split, group in speech.groupby("split")
    }
    assert split_speakers["train"].isdisjoint(split_speakers["validation"])
    assert split_speakers["train"].isdisjoint(split_speakers["test"])
    assert split_speakers["validation"].isdisjoint(split_speakers["test"])
    assert len(list((run_dir / "scenes").iterdir())) == 3

    oracle_system = pd.read_csv(run_dir / "metrics" / "oracle_system_metrics.csv")
    assert set(oracle_system["condition"]) == {"UNPROC", "ORACLE0", "ORACLE-T10", "ORACLE-L10"}
    assert len(oracle_system) == 12
    oracle_comparison = pd.read_csv(run_dir / "metrics" / "oracle_comparison.csv")
    assert len(oracle_comparison) == 12
    assert (run_dir / "oracle_summary.json").is_file()
    sigma_curve = pd.read_csv(run_dir / "metrics" / "sigma_operating_envelope.csv")
    sigma_physical = pd.read_csv(run_dir / "metrics" / "sigma_physical_envelope.csv")
    sigma_policy = pd.read_csv(run_dir / "metrics" / "sigma_policy_by_separation.csv")
    assert len(sigma_curve) == 184
    assert len(sigma_physical) == 724
    assert sigma_physical["head_yaw_deg"].min() == -90.0
    assert sigma_physical["head_yaw_deg"].max() == 90.0
    assert len(sigma_policy) == 4
    assert (run_dir / "sigma_experiment_results.md").is_file()
    assert sigma_policy.groupby("source_separation_deg")["optimal"].sum().eq(1).all()
    aligned = sigma_curve.loc[np.isclose(sigma_curve["head_error_deg"], 0.0)]
    maxima = sigma_curve.groupby(["source_separation_deg", "sigma_deg"])[
        "mean_delta_tir_db"
    ].max()
    aligned_values = aligned.set_index(["source_separation_deg", "sigma_deg"])[
        "mean_delta_tir_db"
    ]
    assert np.allclose(aligned_values.sort_index(), maxima.sort_index())
    assert set(oracle_comparison["condition"]) == {
        "UNPROC",
        "ORACLE0",
        "ORACLE-T10",
        "ORACLE-L10",
    }
    spatial = pd.read_csv(run_dir / "metrics" / "spatial_envelope_metrics.csv")
    assert len(spatial) == 96
    assert set(spatial["source_separation_deg"]) == {30.0, 60.0}
    assert set(spatial["sigma_deg"]) == {20.0, 30.0}
    assert set(spatial["hrir_configuration"]) == {
        "SYNTHETIC:ears",
        "SYNTHETIC-B:ears",
    }
    assert np.allclose(
        spatial["output_tir_binaural_db"],
        spatial["input_tir_binaural_db"] + spatial["delta_tir_db"],
    )
    tied = spatial.loc[spatial["scene_center_deg"] == 0.0]
    assert set(tied["target"]) == {"A", "B"}
    assert np.max(np.abs(tied["delta_tir_db"])) < 1e-10
    spatial_leakage = pd.read_csv(run_dir / "metrics" / "spatial_leakage_metrics.csv")
    assert len(spatial_leakage) == 192
    assert set(spatial_leakage["leakage_sdr_db"]) == {10.0, float("inf")}
    ideal_leakage = spatial_leakage.loc[np.isinf(spatial_leakage["leakage_sdr_db"])]
    ideal = spatial.merge(
        ideal_leakage[
            [
                "pair_id",
                "hrir_configuration",
                "scene_center_deg",
                "source_separation_deg",
                "target",
                "sigma_deg",
                "delta_tir_db",
            ]
        ],
        on=[
            "pair_id",
            "hrir_configuration",
            "scene_center_deg",
            "source_separation_deg",
            "target",
            "sigma_deg",
        ],
        suffixes=("_perfect", "_leakage"),
    )
    assert np.allclose(ideal["delta_tir_db_perfect"], ideal["delta_tir_db_leakage"])
    manifest = pd.read_csv(run_dir / "spatial_scene_manifest.csv")
    assert len(manifest) == 36
    assert manifest["spatial_scene_id"].is_unique

    estimates = tmp_path / "perfect_estimates"
    for scene_dir in sorted((run_dir / "scenes").iterdir()):
        destination = estimates / scene_dir.name
        destination.mkdir(parents=True)
        for source in ("A", "B"):
            audio, rate = sf.read(scene_dir / f"source_{source}.wav", always_2d=True)
            sf.write(destination / f"estimate_{source}.wav", audio, rate, subtype="FLOAT")
        (destination / "result.json").write_text(
            json.dumps(
                {
                    "sample_rate_hz": sample_rate,
                    "delay_samples": 0,
                    "model_revision": "synthetic-perfect",
                    "output_kind": "independent_binaural_source_estimates",
                }
            ),
            encoding="utf-8",
        )

    run_separator_pipeline(config, run_dir, "PROC-PERFECT", estimates)
    metrics_path = run_dir / "metrics" / "separator_PROC-PERFECT.csv"
    metrics = pd.read_csv(metrics_path)
    assert len(metrics) == 3
    assert np.max(np.abs(metrics["delta_tir_vs_oracle_db"])) < 1e-8
    assert np.max(np.abs(metrics["gain_error_a_db"])) < 1e-8
    assert np.max(np.abs(metrics["gain_error_b_db"])) < 1e-8
    assert np.min(metrics["output_snr_vs_oracle_db"]) > 120.0

    report_path = build_report(run_dir)
    comparison = pd.read_csv(run_dir / "metrics" / "separator_comparison.csv")
    assert report_path.is_file()
    assert set(comparison["separator"]) == {"PROC-PERFECT"}
    assert set(comparison["split"]) == {"train", "validation", "test"}
    build_report(run_dir)
    repeated = pd.read_csv(run_dir / "metrics" / "separator_comparison.csv")
    pd.testing.assert_frame_equal(comparison, repeated)
    first_oracle_report = pd.read_csv(run_dir / "metrics" / "oracle_comparison.csv")
    build_oracle_report(run_dir)
    repeated_oracle_report = pd.read_csv(run_dir / "metrics" / "oracle_comparison.csv")
    pd.testing.assert_frame_equal(first_oracle_report, repeated_oracle_report)

    figures = generate_figures(run_dir, formats=("png",))
    assert {path.name for path in figures} == {
        "spatial_sigma_envelope.png",
        "sigma_policy_by_separation.png",
        "spatial_hats_microphones.png",
        "oracle_tolerance_curves.png",
        "oracle_tolerance_heatmap.png",
        "separator_system_comparison.png",
        "separator_diagnostics.png",
    }
    assert all(path.stat().st_size > 1000 for path in figures)


def test_separator_contract_rejects_residual_output(tmp_path: Path) -> None:
    sample_rate = 8000
    ears = tmp_path / "EARS"
    sofa = tmp_path / "MMHR.sofa"
    config_path = tmp_path / "config.yaml"
    _write_ears(ears, sample_rate)
    _write_sofa(sofa, sample_rate)
    _write_config(config_path, ears, sofa, tmp_path / "outputs", sample_rate)
    config = load_config(config_path)
    run_dir = prepare_run(config, "pilot")
    estimates = tmp_path / "residual_estimates"

    for scene_dir in sorted((run_dir / "scenes").iterdir()):
        destination = estimates / scene_dir.name
        destination.mkdir(parents=True)
        for source in ("A", "B"):
            audio, rate = sf.read(scene_dir / f"source_{source}.wav", always_2d=True)
            sf.write(destination / f"estimate_{source}.wav", audio, rate, subtype="FLOAT")
        (destination / "result.json").write_text(
            json.dumps(
                {
                    "sample_rate_hz": sample_rate,
                    "delay_samples": 0,
                    "model_revision": "invalid",
                    "output_kind": "target_plus_mixture_residual",
                }
            ),
            encoding="utf-8",
        )

    try:
        evaluate_separator(config, run_dir, "PROC-INVALID", estimates)
    except ValueError as error:
        assert "unsupported output_kind" in str(error)
    else:
        raise AssertionError("residual separator output should have been rejected")
