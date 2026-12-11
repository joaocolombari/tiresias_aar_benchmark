"""Paired precision planning and non-pooled comparison groups."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t

from .provenance import atomic_csv, atomic_text, file_digest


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
