from __future__ import annotations

import numpy as np

from .spatial import wrap_degrees


def gaussian_attention_gain(
    source_azimuth_deg: float,
    head_yaw_deg: float,
    sigma_deg: float,
    maximum_gain_db: float,
) -> tuple[float, float, float]:
    separation = float(abs(wrap_degrees(source_azimuth_deg - head_yaw_deg)))
    attention = float(np.exp(-(separation**2) / (2.0 * sigma_deg**2)))
    gain_db = maximum_gain_db * attention
    gain_linear = float(10.0 ** (gain_db / 20.0))
    return attention, gain_db, gain_linear
