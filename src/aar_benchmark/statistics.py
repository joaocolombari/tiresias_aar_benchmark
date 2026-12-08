"""Paired precision planning and non-pooled comparison groups."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t

from .provenance import atomic_csv, atomic_text, file_digest


def precision_plan(path: Path, metric: str, destination: Path,
                   half_width: float = 0.005, margin: float = 0.01,
                   max_dyads: int = 50) -> Path:
    """Planning approximation, not a power guarantee or a perceptual threshold."""
    if half_width <= 0 or margin <= 0 or max_dyads < 2:
        raise ValueError("Precision, margin and maximum dyads must be positive (N >= 2).")
    frame = pd.read_csv(path)
    if "pair_id" not in frame or metric not in frame:
        raise ValueError("Input must contain pair_id and the prespecified paired-difference column.")
    conditions = [c for c in ("hrir_configuration", "source_separation_deg", "sigma_deg",
        "control_delay_ms", "angular_velocity_deg_s", "separator_sdr_db", "audiogram")
        if c in frame]
    rows = []
    groups = frame.groupby(conditions, dropna=False, sort=True) if conditions else [((), frame)]
    for keys, group in groups:
        keys = keys if isinstance(keys, tuple) else (keys,)
        values = group.groupby("pair_id")[metric].mean().dropna().to_numpy()
        if len(values) < 3:
            raise ValueError("At least three independent DEVELOPMENT dyads are required; never size N from test outcomes.")
        sd = float(np.std(values, ddof=1))
        n = max(3, math.ceil((1.96 * sd / half_width) ** 2))
        while t.ppf(0.975, n - 1) * sd / np.sqrt(n) > half_width:
            n += 1
        rows.append({**dict(zip(conditions, keys)), "development_dyads": len(values),
                     "paired_sd": sd, "required_dyads": n,
                     "feasible_under_cap": n <= max_dyads,
                     "half_width_at_cap": float(t.ppf(.975, max_dyads - 1) * sd / np.sqrt(max_dyads))})
    result = {"input_sha256": file_digest(path), "paired_difference": metric,
              "scope": "Development-only Student-t precision approximation; no equivalence/power guarantee.",
              "margin": margin, "target_ci95_half_width": half_width, "max_dyads": max_dyads,
              "required_dyads_worst_prespecified_contrast": max(r["required_dyads"] for r in rows),
              "small_pilot_warning": "Three dyads give an unstable variance estimate; audit sensitivity before freezing N.",
              "conditions": rows}
    atomic_text(destination, json.dumps(result, indent=2))
    return destination


def write_comparison_groups(config, frame: pd.DataFrame, destination: Path) -> None:
    """Duplicate HBK ears into two views, never pool or count these as repetitions."""
    views = []
    for hrir in config.spatial_envelope.hrir_configurations:
        for group in hrir.comparison_groups:
            subset = frame.loc[frame["hrir_configuration"] == hrir.label].copy()
            subset["comparison_group"] = group
            views.append(subset)
    if views:
        atomic_csv(pd.concat(views, ignore_index=True), destination)
