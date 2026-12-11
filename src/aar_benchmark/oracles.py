from __future__ import annotations

import math

import numpy as np


def delay_signal(signal: np.ndarray, delay_samples: int) -> np.ndarray:
    if delay_samples < 0:
        raise ValueError("delay_samples must be non-negative")
    if delay_samples == 0:
        return signal.copy()
    output = np.zeros_like(signal)
    if delay_samples < len(signal):
        output[delay_samples:] = signal[:-delay_samples]
    return output


def oracle_estimates(
    source_a: np.ndarray,
    source_b: np.ndarray,
    delay_samples: int,
    leakage_db: float,
) -> tuple[np.ndarray, np.ndarray]:
    leakage = 0.0 if math.isinf(leakage_db) else 10.0 ** (-leakage_db / 20.0)
    estimate_a = delay_signal(source_a + leakage * source_b, delay_samples)
    estimate_b = delay_signal(source_b + leakage * source_a, delay_samples)
    return estimate_a, estimate_b


def reinforce_scene(
    direct_scene: np.ndarray,
    estimate_a: np.ndarray,
    estimate_b: np.ndarray,
    gain_a: float,
    gain_b: float,
) -> np.ndarray:
    if not (direct_scene.shape == estimate_a.shape == estimate_b.shape):
        raise ValueError("direct scene and estimates must have identical shapes")
    return direct_scene + (gain_a - 1.0) * estimate_a + (gain_b - 1.0) * estimate_b
