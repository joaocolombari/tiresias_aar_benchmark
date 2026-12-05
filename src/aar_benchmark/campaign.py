from __future__ import annotations

import logging
from pathlib import Path

from .downloads import download_datasets
from .figures import generate_figures
from .haspi_requirements import run_haspi_requirements
from .models import BenchmarkConfig
from .pipeline import (
    build_oracle_report,
    build_report,
    reevaluate_oracles,
    run_oracle_pipeline,
    run_separator_pipeline,
)
from .sigma_experiment import run_sigma_experiment
from .sigma_intelligibility import run_sigma_intelligibility
from .spatial_envelope import run_spatial_envelope
from .system_requirements import run_system_requirements


LOGGER = logging.getLogger("aar_benchmark.campaign")


def parse_separator_spec(value: str) -> tuple[str, Path]:
    name, separator, directory = value.partition("=")
    name = name.strip()
    directory = directory.strip()
    if separator != "=" or not name or not directory:
        raise ValueError(
            "separator must use NAME=ESTIMATES_DIRECTORY, for example "
            "STAT=D:\\estimates\\statistical"
        )
    if any(character in name for character in "/\\"):
        raise ValueError("separator name must not contain path separators")
    return name, Path(directory).expanduser().resolve()


def _resume_phase_a(config: BenchmarkConfig, run_dir: Path) -> None:
    required = (run_dir / "run_manifest.json", run_dir / "scene_manifest.csv")
    missing = [path.name for path in required if not path.is_file()]
    if missing:
        raise RuntimeError(
            f"cannot resume incomplete scene preparation in {run_dir}; "
            "rerun campaign with --restart. Missing: " + ", ".join(missing)
        )
    LOGGER.info("resuming Phase A in %s", run_dir)
    run_sigma_experiment(config, run_dir)
    run_sigma_intelligibility(config, run_dir)
    reevaluate_oracles(config, run_dir)
    run_spatial_envelope(config, run_dir)
    build_oracle_report(run_dir)


def run_campaign(
    config: BenchmarkConfig,
    run_id: str,
    data_scope: str = "none",
    separators: tuple[tuple[str, Path], ...] = (),
    restart: bool = False,
    overwrite_separators: bool = False,
    figure_formats: tuple[str, ...] = ("png", "pdf"),
) -> Path:
    if data_scope not in {"none", "smoke", "full"}:
        raise ValueError("data scope must be none, smoke or full")
    if data_scope != "none":
        download_datasets(config, data_scope)

    run_dir = (config.output_root / run_id).resolve()
    if restart or not run_dir.exists():
        LOGGER.info("starting Phase A in %s", run_dir)
        run_oracle_pipeline(config, run_id, overwrite=restart)
    else:
        _resume_phase_a(config, run_dir)

    LOGGER.info("running resumable control-path and separator-SDR analyses")
    run_system_requirements(config, run_dir, stage="all")
    if config.haspi_requirements.enabled:
        LOGGER.info("running resumable HASPI analyses without hearing-aid processing")
        run_haspi_requirements(config, run_dir, stage="all")

    for separator_name, estimates_dir in separators:
        metrics_path = run_dir / "metrics" / f"separator_{separator_name}.csv"
        if metrics_path.is_file() and not overwrite_separators:
            LOGGER.info("Phase B already complete for %s; skipping", separator_name)
            continue
        LOGGER.info("running Phase B evaluation for %s", separator_name)
        run_separator_pipeline(
            config,
            run_dir,
            separator_name,
            estimates_dir,
            overwrite=overwrite_separators,
        )

    generate_figures(run_dir, figure_formats, overwrite=True)
    build_report(run_dir)
    LOGGER.info("campaign complete: %s", run_dir)
    return run_dir
