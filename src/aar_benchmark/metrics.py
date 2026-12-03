from __future__ import annotations

import math
import logging
from typing import Callable

import numpy as np


EPS = 1e-12
MbstoiFunction = Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int, int], float]


def mbstoi_score(
    clean_left: np.ndarray,
    clean_right: np.ndarray,
    degraded_left: np.ndarray,
    degraded_right: np.ndarray,
    sample_rate_hz: int,
    grid_coarseness: int,
) -> float:
    try:
        from clarity.evaluator.mbstoi import mbstoi
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "MBSTOI requires the intelligibility extra: "
            "python -m pip install -e '.[intelligibility]'"
        ) from error
    root_logger = logging.getLogger()
    previous_level = root_logger.level
    try:
        root_logger.setLevel(max(previous_level, logging.WARNING))
        return float(
            mbstoi(
                clean_left,
                clean_right,
                degraded_left,
                degraded_right,
                sample_rate_hz,
                gridcoarseness=grid_coarseness,
            )
        )
    finally:
        root_logger.setLevel(previous_level)


def binaural_intelligibility_metrics(
    output: np.ndarray,
    oracle_output: np.ndarray,
    target: np.ndarray,
    sample_rate_hz: int,
    grid_coarseness: int,
    metric: MbstoiFunction = mbstoi_score,
    oracle_score: float | None = None,
) -> dict[str, float]:
    if oracle_score is None:
        oracle_score = metric(
            target[:, 0],
            target[:, 1],
            oracle_output[:, 0],
            oracle_output[:, 1],
            sample_rate_hz,
            grid_coarseness,
        )
    output_score = metric(
        target[:, 0],
        target[:, 1],
        output[:, 0],
        output[:, 1],
        sample_rate_hz,
        grid_coarseness,
    )
    return {
        "output_mbstoi": output_score,
        "oracle_mbstoi": oracle_score,
        "mbstoi_loss_vs_oracle": oracle_score - output_score,
    }


def si_sdr(reference: np.ndarray, estimate: np.ndarray) -> float:
    reference = np.asarray(reference, dtype=np.float64).reshape(-1)
    estimate = np.asarray(estimate, dtype=np.float64).reshape(-1)
    reference = reference - np.mean(reference)
    estimate = estimate - np.mean(estimate)
    reference_energy = float(np.dot(reference, reference))
    if reference_energy < EPS:
        return math.nan
    scale = float(np.dot(estimate, reference) / (reference_energy + EPS))
    projected = scale * reference
    residual = estimate - projected
    return float(10.0 * np.log10((np.dot(projected, projected) + EPS) / (np.dot(residual, residual) + EPS)))


def snr(reference: np.ndarray, estimate: np.ndarray) -> float:
    error = np.asarray(estimate) - np.asarray(reference)
    return float(10.0 * np.log10((np.sum(np.asarray(reference) ** 2) + EPS) / (np.sum(error**2) + EPS)))


def _coefficients(signal: np.ndarray, source_a: np.ndarray, source_b: np.ndarray) -> tuple[float, float, float]:
    design = np.column_stack((source_a.reshape(-1), source_b.reshape(-1)))
    values, *_ = np.linalg.lstsq(design, signal.reshape(-1), rcond=None)
    residual = signal.reshape(-1) - design @ values
    return float(values[0]), float(values[1]), float(np.sum(residual**2))


def source_projection_metrics(signal: np.ndarray, source_a: np.ndarray, source_b: np.ndarray) -> dict[str, float]:
    coefficient_a, coefficient_b, residual_energy = _coefficients(signal, source_a, source_b)
    component_a = coefficient_a * source_a
    component_b = coefficient_b * source_b
    tir = 10.0 * np.log10((np.sum(component_a**2) + EPS) / (np.sum(component_b**2) + EPS))
    return {
        "coefficient_a": coefficient_a,
        "coefficient_b": coefficient_b,
        "effective_gain_a_db": float(20.0 * np.log10(abs(coefficient_a) + EPS)),
        "effective_gain_b_db": float(20.0 * np.log10(abs(coefficient_b) + EPS)),
        "tir_db": float(tir),
        "unmodelled_energy": residual_energy,
    }


def separator_metrics(
    estimate_a: np.ndarray,
    estimate_b: np.ndarray,
    source_a: np.ndarray,
    source_b: np.ndarray,
) -> dict[str, float]:
    projection_a = source_projection_metrics(estimate_a, source_a, source_b)
    projection_b = source_projection_metrics(estimate_b, source_a, source_b)
    return {
        "separator_si_sdr_a_db": float(np.nanmean([si_sdr(source_a[:, ear], estimate_a[:, ear]) for ear in range(2)])),
        "separator_si_sdr_b_db": float(np.nanmean([si_sdr(source_b[:, ear], estimate_b[:, ear]) for ear in range(2)])),
        "separator_a_target_retention_db": projection_a["effective_gain_a_db"],
        "separator_a_leakage_ratio_db": float(
            20.0 * np.log10((abs(projection_a["coefficient_a"]) + EPS) / (abs(projection_a["coefficient_b"]) + EPS))
        ),
        "separator_b_target_retention_db": projection_b["effective_gain_b_db"],
        "separator_b_leakage_ratio_db": float(
            20.0 * np.log10((abs(projection_b["coefficient_b"]) + EPS) / (abs(projection_b["coefficient_a"]) + EPS))
        ),
    }


def system_metrics(
    output: np.ndarray,
    oracle_output: np.ndarray,
    source_a: np.ndarray,
    source_b: np.ndarray,
) -> dict[str, float]:
    unprocessed = source_projection_metrics(source_a + source_b, source_a, source_b)
    measured = source_projection_metrics(output, source_a, source_b)
    ideal = source_projection_metrics(oracle_output, source_a, source_b)
    return {
        "output_si_sdr_vs_oracle_db": float(
            np.nanmean([si_sdr(oracle_output[:, ear], output[:, ear]) for ear in range(2)])
        ),
        "output_snr_vs_oracle_db": snr(oracle_output, output),
        "output_tir_db": measured["tir_db"],
        "oracle_tir_db": ideal["tir_db"],
        "unprocessed_tir_db": unprocessed["tir_db"],
        "output_tir_improvement_db": measured["tir_db"] - unprocessed["tir_db"],
        "oracle_tir_improvement_db": ideal["tir_db"] - unprocessed["tir_db"],
        "delta_tir_vs_oracle_db": measured["tir_db"] - ideal["tir_db"],
        "gain_error_a_db": measured["effective_gain_a_db"] - ideal["effective_gain_a_db"],
        "gain_error_b_db": measured["effective_gain_b_db"] - ideal["effective_gain_b_db"],
        "output_unmodelled_energy": measured["unmodelled_energy"],
    }
