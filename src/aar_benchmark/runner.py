"""One command, one configuration, one run directory: ``aar-benchmark run-all``.

Every stage reads only the configuration and writes only below ``run_dir``; the
figures and tables are built from the same directory. Stages resume from their
own checkpoints, which are content-addressed, so re-running the command after an
interruption (or after a stage was added) recomputes only what is missing. A run
directory is bound to the SHA-256 of its configuration file: running it with a
different configuration is refused (use a new run directory).

Layout::

    <run>/provenance.json             config, repository, submodule, weights, manifest
    <run>/metrics/                    envelope (fig. 1), sigma grid (fig. 2), HASPI, control path
    <run>/impairment_surface/         tau x leakage at the analytical sigma (figs. 3-5)
    <run>/gain_sweep/                 gain ceiling G x tau x leakage (fig. 7)
    <run>/networks/                   ONNX graphs, timing, scores, tables (fig. 8)
    <run>/paper_figures/              every manuscript and supplementary figure
"""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
import time
from dataclasses import replace
from pathlib import Path
from typing import Callable

from .config import load_config
from .models import BenchmarkConfig
from .provenance import atomic_text, file_digest

LOGGER = logging.getLogger("aar_benchmark.runner")
REPOSITORY = Path(__file__).resolve().parents[2]
STAGES = ("envelope", "sigma_grid", "surface", "gain_sweep", "haspi_separator", "control_path",
          "networks", "figures")


def _git(*args: str, cwd: Path = REPOSITORY) -> str | None:
    try:
        return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True,
                              text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def provenance(config_path: Path, config: BenchmarkConfig) -> dict:
    record = {
        "config": str(config_path), "config_sha256": file_digest(config_path),
        "repository_commit": _git("rev-parse", "HEAD"),
        "repository_dirty": bool(_git("status", "--porcelain", "--untracked-files=no")),
        "speech_manifest": str(config.frozen_manifest) if config.frozen_manifest else None,
        "speech_manifest_sha256": file_digest(config.frozen_manifest) if config.frozen_manifest else None,
        "hrir_sha256": {h.label: file_digest(h.sofa_path) for h in config.spatial_envelope.hrir_configurations},
    }
    if config.networks.enabled:
        record["model_repository"] = str(config.networks.repository)
        record["model_repository_commit"] = _git("rev-parse", "HEAD", cwd=config.networks.repository)
        record["model_checkpoints"] = {c.name: c.sha256 for c in config.networks.checkpoints}
    return record


def _bind(run_dir: Path, record: dict) -> None:
    path = run_dir / "provenance.json"
    if path.is_file():
        previous = json.loads(path.read_text())
        if previous.get("config_sha256") != record["config_sha256"]:
            raise ValueError(f"{run_dir} was created with another configuration "
                             f"({previous.get('config')}); use a new run directory")
        record = previous | {"last_resumed": record}
    else:
        record = record | {"created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    atomic_text(path, json.dumps(record, indent=2, default=str))


def _with_workers(config: BenchmarkConfig, workers: int) -> BenchmarkConfig:
    if not workers:
        return config
    blocks = {name: replace(getattr(config, name), workers=workers) for name in (
        "sigma_intelligibility", "system_requirements", "haspi_requirements", "sigma_robustness",
        "impairment_surface", "gain_sweep", "networks")}
    return replace(config, **blocks)


def _engine(config: BenchmarkConfig, block: str, run_dir: Path) -> None:
    from .sigma_robustness import run_sigma_robustness
    settings = getattr(config, block)
    run_sigma_robustness(replace(config, sigma_robustness=replace(settings, enabled=True)), run_dir)


def _figures(config: BenchmarkConfig, run_dir: Path) -> None:
    from .paper_figures import build_paper_figures
    hrir = config.spatial_envelope.hrir_configurations[0].label
    build_paper_figures(run_dir, run_dir / "paper_figures", hrir=hrir,
                        frozen_gain_db=float(config.attention.maximum_gain_db))


def stage_functions(config: BenchmarkConfig, run_dir: Path) -> dict[str, Callable[[], object]]:
    from .haspi_requirements import run_haspi_requirements
    from .networks import run_networks
    from .sigma_experiment import run_sigma_experiment
    from .system_requirements import run_system_requirements

    def control_path() -> None:
        run_system_requirements(config, run_dir, stage="coarse")
        run_haspi_requirements(config, run_dir, stage="control")

    return {
        "envelope": lambda: run_sigma_experiment(config, run_dir),
        "sigma_grid": lambda: _engine(config, "sigma_robustness", run_dir),
        "surface": lambda: _engine(config, "impairment_surface", run_dir / "impairment_surface"),
        "gain_sweep": lambda: _engine(config, "gain_sweep", run_dir / "gain_sweep"),
        "haspi_separator": lambda: run_haspi_requirements(config, run_dir, stage="separator"),
        "control_path": control_path,
        "networks": lambda: run_networks(config, run_dir),
        "figures": lambda: _figures(config, run_dir),
    }


def enabled_stages(config: BenchmarkConfig) -> list[str]:
    flags = {"envelope": True, "sigma_grid": config.sigma_robustness.enabled,
             "surface": config.impairment_surface.enabled, "gain_sweep": config.gain_sweep.enabled,
             "haspi_separator": config.haspi_requirements.enabled,
             "control_path": config.system_requirements.enabled, "networks": config.networks.enabled,
             "figures": True}
    return [name for name in STAGES if flags[name]]


def run_all(config_path: Path, run_dir: Path, *, workers: int = 0, only: tuple[str, ...] = (),
            min_free_gb: float = 1.0) -> Path:
    config_path = config_path.resolve()
    config = _with_workers(load_config(config_path), workers)
    run_dir = run_dir.resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    if config.networks.enabled:
        from .networks import verify_checkpoints
        verify_checkpoints(config)
    _bind(run_dir, provenance(config_path, config))
    stages = enabled_stages(config)
    unknown = set(only) - set(STAGES)
    if unknown:
        raise ValueError(f"unknown stages {sorted(unknown)}; choose from {STAGES}")
    if only:
        stages = [name for name in stages if name in only]
    functions = stage_functions(config, run_dir)
    for name in stages:
        free_gb = shutil.disk_usage(run_dir).free / 1e9
        if free_gb < min_free_gb:
            raise RuntimeError(f"free disk {free_gb:.2f} GB < {min_free_gb} GB before stage {name}; "
                               "completed stages are preserved, free space and re-run the same command")
        started = time.monotonic()
        LOGGER.info("stage %s: start", name)
        functions[name]()
        LOGGER.info("stage %s: done in %.1f min", name, (time.monotonic() - started) / 60)
    return run_dir
