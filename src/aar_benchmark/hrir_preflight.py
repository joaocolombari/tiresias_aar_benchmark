"""SOFA inspection and receiver preflight for multi-HATS configurations.

Receiver indices are never inferred from array order alone: the inspection
lists every receiver with its SOFA position and any receiver description, and
the preflight verifies left/right orientation acoustically (a source on the
configured left side must arrive earlier and louder at the configured left
receiver) before expensive metrics run.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import h5py
import numpy as np
from scipy.signal import correlate

from .models import BenchmarkConfig, HrirConfiguration
from .provenance import atomic_text, file_digest
from .spatial import wrap_degrees


def _text(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if isinstance(value, np.ndarray):
        if value.dtype.kind in {"S", "O", "U"}:
            return " | ".join(_text(v) for v in value.reshape(-1))
    return str(value)


def inspect_sofa(path: Path) -> dict[str, Any]:
    """Describe receivers, sampling and the horizontal-plane grid of a SOFA file."""
    with h5py.File(path, "r") as handle:
        ir_shape = tuple(int(v) for v in handle["Data.IR"].shape)
        rate = float(np.asarray(handle["Data.SamplingRate"]).reshape(-1)[0])
        receivers = np.asarray(handle["ReceiverPosition"], dtype=float).reshape(ir_shape[1], -1)
        sources = np.asarray(handle["SourcePosition"], dtype=float)
        attributes = {key: _text(value) for key, value in handle.attrs.items()
                      if key.lower().startswith(("title", "listener", "receiver", "comment",
                                                     "history", "references", "sofaconventions"))}
        descriptions = {}
        for name in handle.keys():
            if "receiver" in name.lower() and name != "ReceiverPosition":
                descriptions[name] = _text(np.asarray(handle[name]))
        receiver_attributes = {key: _text(value) for key, value in handle["ReceiverPosition"].attrs.items()
                               if key not in {"DIMENSION_LIST", "REFERENCE_LIST"}}
    horizontal = sources[np.isclose(sources[:, 1], 0.0)]
    azimuths = np.unique(np.round(horizontal[:, 0], 6))
    return {
        "file": path.name,
        "sha256": file_digest(path),
        "ir_shape_mrn": ir_shape,
        "sample_rate_hz": rate,
        "attributes": attributes,
        "receiver_position_attributes": receiver_attributes,
        "receiver_descriptions": descriptions,
        "receivers": [
            {"index": index, "x_m": float(row[0]), "y_m": float(row[1]),
             "z_m": float(row[2]) if len(row) > 2 else None,
             "side_from_y": "left" if row[1] > 0 else "right" if row[1] < 0 else "median"}
            for index, row in enumerate(receivers)
        ],
        "horizontal_plane_azimuth_count": int(len(azimuths)),
        "horizontal_plane_azimuth_step_deg": float(np.min(np.diff(azimuths))) if len(azimuths) > 1 else None,
    }


def lateralization_check(path: Path, receivers: tuple[int, int], azimuth_deg: float = 90.0) -> dict[str, Any]:
    """Verify that a source at +azimuth (SOFA left) reaches receivers[0] first and louder."""
    with h5py.File(path, "r") as handle:
        ir = handle["Data.IR"]
        sources = np.asarray(handle["SourcePosition"], dtype=float)
        rate = float(np.asarray(handle["Data.SamplingRate"]).reshape(-1)[0])
        results = {}
        for label, requested in (("left", azimuth_deg), ("right", -azimuth_deg)):
            error = np.hypot(np.abs(wrap_degrees(sources[:, 0] - requested)), np.abs(sources[:, 1]))
            index = int(np.argmin(error))
            pair = np.asarray(ir[index], dtype=float)[list(receivers)]
            level_db = 10 * np.log10((np.sum(pair[0] ** 2) + 1e-20) / (np.sum(pair[1] ** 2) + 1e-20))
            xcorr = correlate(pair[0], pair[1], mode="full")
            lag = int(np.argmax(np.abs(xcorr))) - (pair.shape[1] - 1)
            results[label] = {"measurement_index": index,
                              "selected_azimuth_deg": float(sources[index, 0]),
                              "first_minus_second_level_db": float(level_db),
                              "first_minus_second_lag_us": float(lag * 1e6 / rate)}
    left, right = results["left"], results["right"]
    passed = bool(left["first_minus_second_level_db"] > 3.0 and right["first_minus_second_level_db"] < -3.0
                  and left["first_minus_second_lag_us"] < 0 < right["first_minus_second_lag_us"])
    return {"receivers": list(receivers), "passed": passed, **results,
            "rule": "SOFA +90 deg must be >3 dB louder and earlier at the first (left) receiver; mirrored at -90 deg"}


def preflight(config: BenchmarkConfig, destination: Path | None = None) -> dict[str, Any]:
    """Check every configured HATS/microphone pair before expensive processing."""
    required_angles = sorted({0.0, *(s for s in config.spatial_envelope.source_separations_deg),
                              *(-s for s in config.spatial_envelope.source_separations_deg)})
    report: dict[str, Any] = {"configurations": [], "passed": True}
    for entry in config.spatial_envelope.hrir_configurations:
        item: dict[str, Any] = {"label": entry.label, "sofa": entry.sofa_path.name,
                                "receiver_indices": list(entry.receiver_indices),
                                "comparison_groups": list(entry.comparison_groups)}
        if not entry.sofa_path.is_file():
            item.update(passed=False, error=f"missing SOFA file: {entry.sofa_path}")
            report["configurations"].append(item)
            report["passed"] = False
            continue
        description = inspect_sofa(entry.sofa_path)
        receiver_count = description["ir_shape_mrn"][1]
        item["receiver_count"] = receiver_count
        item["sample_rate_hz"] = description["sample_rate_hz"]
        if max(entry.receiver_indices) >= receiver_count:
            item.update(passed=False, error="receiver index exceeds receiver count")
        else:
            positions = {r["index"]: r for r in description["receivers"]}
            item["receiver_positions"] = [positions[i] for i in entry.receiver_indices]
            with h5py.File(entry.sofa_path, "r") as handle:
                sources = np.asarray(handle["SourcePosition"], dtype=float)
            nearest = []
            for angle in required_angles:
                requested = -angle if config.spatial.positive_azimuth_direction == "right" else angle
                error = np.hypot(np.abs(wrap_degrees(sources[:, 0] - requested)),
                                 np.abs(sources[:, 1] - config.spatial.elevation_deg))
                nearest.append(float(error.min()))
            item["worst_direction_error_deg"] = max(nearest)
            item["lateralization"] = lateralization_check(entry.sofa_path, entry.receiver_indices)
            item["passed"] = bool(item["lateralization"]["passed"] and item["worst_direction_error_deg"] <= 1.0)
        report["passed"] &= bool(item["passed"])
        report["configurations"].append(item)
    _check_groups(config.spatial_envelope.hrir_configurations, report)
    if destination is not None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        atomic_text(destination, json.dumps(report, indent=2))
    return report


def _check_groups(entries: tuple[HrirConfiguration, ...], report: dict[str, Any]) -> None:
    hbk = [e for e in entries if "hbk_microphone" in e.comparison_groups]
    problems = []
    if hbk:
        if len({e.hats for e in hbk}) != 1:
            problems.append("hbk_microphone must hold a single HATS (microphone placement varies, HATS fixed)")
        if len(hbk) < 2:
            problems.append("hbk_microphone needs at least two microphone placements")
        if not any("bte" in e.microphone.lower() for e in hbk):
            problems.append("hbk_microphone has no BTE configuration")
    report["group_problems"] = problems
    if problems:
        report["passed"] = False
