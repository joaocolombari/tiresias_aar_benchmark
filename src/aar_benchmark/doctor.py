"""Environment, dataset and SOFA checks before a run (``aar-benchmark doctor``)."""
from __future__ import annotations

import platform
import sys
from typing import Any

from .config import validate_paths
from .datasets import discover_ears
from .models import BenchmarkConfig
from .provenance import file_digest
from .spatial import load_hrir


def doctor(config: BenchmarkConfig) -> dict[str, Any]:
    errors = validate_paths(config)
    report: dict[str, Any] = {"python": sys.version, "platform": platform.platform(), "errors": errors}
    if errors:
        return report
    speakers = discover_ears(config.ears_root)
    report["ears_speakers"] = len(speakers)
    report["ears_audio_files"] = sum(len(files) for files in speakers.values())
    report["hrir_configurations"] = []
    for entry in config.spatial_envelope.hrir_configurations:
        database = load_hrir(entry.sofa_path, entry.receiver_indices, config.audio.sample_rate_hz)
        report["hrir_configurations"].append({
            "label": entry.label, "sha256": file_digest(entry.sofa_path),
            "receiver_indices": entry.receiver_indices,
            "measurement_count": database.measurement_count,
            "directions": [{"requested": angle,
                            "selected": database.select(angle, config.spatial.elevation_deg).selected_azimuth_deg}
                           for angle in (-90, 0, 90, 180)],
        })
    from .sigma_intelligibility import select_ears_style_pairs
    try:
        report["dyads"] = sorted({p.pair_id for p in select_ears_style_pairs(config)})
    except ValueError as error:
        errors.append(str(error))
    if config.networks.enabled:
        from .networks import verify_checkpoints
        try:
            report["networks"] = verify_checkpoints(config)
        except (FileNotFoundError, ValueError) as error:
            errors.append(str(error))
    return report
