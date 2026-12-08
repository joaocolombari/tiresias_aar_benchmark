"""Content-addressed provenance and crash-safe, worker-safe metric checkpoints."""
from __future__ import annotations

import dataclasses
import functools
import hashlib
import importlib.metadata
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np


def atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=path.name + ".", suffix=".tmp",
                                         delete=False, newline="") as stream:
            name = stream.name
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if name is not None:
            Path(name).unlink(missing_ok=True)


def atomic_csv(frame: Any, path: Path) -> None:
    atomic_text(path, frame.to_csv(index=False))


@functools.lru_cache(maxsize=4096)
def _file_digest(path: str, size: int, modified: int) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def file_digest(path: Path) -> str:
    stat = path.stat()
    return _file_digest(str(path.resolve()), stat.st_size, stat.st_mtime_ns)


def canonical(value: Any) -> Any:
    if dataclasses.is_dataclass(value):
        return canonical(dataclasses.asdict(value))
    if isinstance(value, Path):
        return {"name": value.name, "sha256": file_digest(value)} if value.is_file() else str(value)
    if isinstance(value, dict):
        return {str(k): canonical(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple)):
        return [canonical(v) for v in value]
    if isinstance(value, np.ndarray):
        array = np.ascontiguousarray(value)
        return {"shape": array.shape, "dtype": str(array.dtype),
                "sha256": hashlib.sha256(array.tobytes()).hexdigest()}
    if isinstance(value, np.generic):
        return value.item()
    return value


def fingerprint(value: Any) -> str:
    return hashlib.sha256(json.dumps(canonical(value), sort_keys=True).encode()).hexdigest()


@functools.lru_cache(maxsize=1)
def package_versions() -> dict[str, str]:
    versions = {}
    for name in ("numpy", "scipy", "pyclarity", "numba", "soundfile"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = "not-installed"
    return versions


def implementation(*modules: str) -> dict[str, Any]:
    return {"versions": package_versions(),
            "source": {name: file_digest(Path(__file__).with_name(name + ".py"))
                       for name in (*modules, "provenance")}}


def scientific_payload(config: Any, pair: Any, hrir: Any, kind: str) -> dict[str, Any]:
    """Exclude execution/report settings; retain every signal/metric input."""
    requirements = dataclasses.asdict(config.system_requirements)
    for key in ("workers", "bootstrap_samples", "bootstrap_seed", "enabled"):
        requirements.pop(key, None)
    if kind == "control":
        for key in ("separator_sdr_candidate_mode", "coarse_leakage_sdr_db", "leakage_sdr_db"):
            requirements.pop(key, None)
    else:
        for key in ("control_delays_ms", "angular_velocities_deg_s", "dynamic_hrir_step_deg",
                    "complete_cycles"):
            requirements.pop(key, None)
    return {
        "pair": pair, "hrir": hrir, "seed": config.seed, "audio": config.audio,
        "spatial": config.spatial, "gain": config.attention.maximum_gain_db,
        "requirements": requirements,
        "grid_coarseness": config.sigma_intelligibility.mbstoi_grid_coarseness,
        "implementation": implementation("metrics", "spatial", "datasets", "system_requirements",
                                         "sigma_experiment"),
    }


def cached_metric(function: Any) -> Any:
    """Each completed scalar survives task interruption. Only finite scores are cached.

    The run cache is inherited by spawned workers through the environment.
    Tests/custom metrics are not wrapped implicitly.
    """
    @functools.wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> float:
        deadline = os.environ.get("AAR_METRIC_DEADLINE")
        if deadline and time.monotonic() > float(deadline):
            raise RuntimeError("Validation time budget exhausted; completed metric cells are preserved.")
        root = os.environ.get("AAR_METRIC_CACHE")
        if not root:
            return float(function(*args, **kwargs))
        token = fingerprint({"function": function.__name__, "args": args, "kwargs": kwargs,
                             "implementation": implementation("metrics")})
        path = Path(root) / token[:2] / (token + ".json")
        if path.is_file():
            try:
                result = float(json.loads(path.read_text())["score"])
                if np.isfinite(result):
                    return result
            except (ValueError, KeyError, TypeError):
                pass
        result = float(function(*args, **kwargs))
        if np.isfinite(result):
            atomic_text(path, json.dumps({"score": result}))
        return result
    return wrapped


def configure_cache(run_dir: Path) -> None:
    os.environ["AAR_METRIC_CACHE"] = str((run_dir / "checkpoints" / "metric_cells").resolve())
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ.setdefault(name, "1")


def preparation_payload(config: Any) -> dict[str, Any]:
    return {
        "seed": config.seed, "audio": config.audio, "spatial": config.spatial,
        "ears": config.ears_root.resolve().as_posix(),
        "sofa": config.mmhr_sofa, "speakers": config.speaker_counts,
        "segments": config.segments_per_speaker, "scenes": config.scene_counts,
        "frozen_manifest": config.frozen_manifest,
        "implementation": implementation("datasets", "spatial", "attention", "pipeline"),
    }


def require_compatible_run(config: Any, run_dir: Path) -> None:
    path = run_dir / "preparation_fingerprint.json"
    if not path.is_file():
        raise ValueError("Legacy run has no preparation fingerprint. Preserve it and use a new run-id.")
    if json.loads(path.read_text())["fingerprint"] != fingerprint(preparation_payload(config)):
        raise ValueError("Scene preparation changed; preserve the previous run and use a new run-id.")
    for name, expected in json.loads(path.read_text()).get("inputs", {}).items():
        if not Path(name).is_file() or file_digest(Path(name)) != expected:
            raise ValueError(f"Prepared speech input changed: {Path(name).name}; use a new run-id.")
