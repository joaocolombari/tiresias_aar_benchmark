import numpy as np

from aar_benchmark.metrics import (
    binaural_intelligibility_metrics,
    separator_metrics,
    system_metrics,
)
from aar_benchmark.oracles import reinforce_scene


def _sources() -> tuple[np.ndarray, np.ndarray]:
    time = np.arange(4096, dtype=float)
    source_a = np.stack((np.sin(0.071 * time), np.sin(0.073 * time)), axis=1)
    source_b = np.stack((np.cos(0.113 * time), np.cos(0.117 * time)), axis=1)
    return source_a, source_b


def test_perfect_separator_has_no_retention_or_leakage_error() -> None:
    source_a, source_b = _sources()

    metrics = separator_metrics(source_a, source_b, source_a, source_b)

    assert abs(metrics["separator_a_target_retention_db"]) < 1e-8
    assert abs(metrics["separator_b_target_retention_db"]) < 1e-8
    assert metrics["separator_a_leakage_ratio_db"] > 200.0
    assert metrics["separator_b_leakage_ratio_db"] > 200.0
    assert metrics["separator_si_sdr_a_db"] > 140.0
    assert metrics["separator_si_sdr_b_db"] > 140.0


def test_perfect_processed_output_matches_oracle0() -> None:
    source_a, source_b = _sources()
    direct = source_a + source_b
    oracle = reinforce_scene(direct, source_a, source_b, 2.0, 1.25)

    metrics = system_metrics(oracle.copy(), oracle, source_a, source_b)

    assert abs(metrics["delta_tir_vs_oracle_db"]) < 1e-8
    assert abs(metrics["gain_error_a_db"]) < 1e-8
    assert abs(metrics["gain_error_b_db"]) < 1e-8
    assert abs(metrics["output_tir_improvement_db"] - metrics["oracle_tir_improvement_db"]) < 1e-8
    assert metrics["output_snr_vs_oracle_db"] > 140.0


def test_mbstoi_loss_uses_common_clean_target_reference() -> None:
    target, _ = _sources()
    oracle = 0.8 * target
    output = 0.6 * target

    def fake_mbstoi(
        clean_left: np.ndarray,
        clean_right: np.ndarray,
        degraded_left: np.ndarray,
        degraded_right: np.ndarray,
        sample_rate_hz: int,
        grid_coarseness: int,
    ) -> float:
        del clean_left, clean_right, degraded_right, sample_rate_hz, grid_coarseness
        return float(np.max(np.abs(degraded_left)))

    metrics = binaural_intelligibility_metrics(
        output,
        oracle,
        target,
        44100,
        10,
        metric=fake_mbstoi,
    )

    assert np.isclose(metrics["oracle_mbstoi"], 0.8)
    assert np.isclose(metrics["output_mbstoi"], 0.6)
    assert np.isclose(metrics["mbstoi_loss_vs_oracle"], 0.2)
