from __future__ import annotations

import json
import logging
import sys
from dataclasses import replace
from pathlib import Path
from typing import Callable

from .downloads import download_datasets
from .figures import generate_figures
from .haspi_requirements import run_haspi_requirements
from .models import BenchmarkConfig
from .pipeline import (
    build_oracle_report,
    build_report,
    doctor,
    reevaluate_oracles,
    run_oracle_pipeline,
    run_separator_pipeline,
)
from .sigma_experiment import run_sigma_experiment
from .sigma_intelligibility import run_sigma_intelligibility
from .spatial_envelope import run_spatial_envelope
from .system_requirements import run_system_requirements
from .sigma_robustness import run_sigma_robustness
from .provenance import atomic_text, require_compatible_run, configure_cache


LOGGER = logging.getLogger("aar_benchmark.campaign")
PromptFunction = Callable[[str], str]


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


def with_custom_data_paths(
    config: BenchmarkConfig,
    ears_root: Path,
    mmhr_root: Path,
) -> BenchmarkConfig:
    """Return a config pointed at existing EARS and MMHR-HRIR data."""
    resolved_ears = ears_root.expanduser().resolve()
    resolved_mmhr = mmhr_root.expanduser().resolve()
    mmhr_directory = (
        resolved_mmhr.parent
        if resolved_mmhr.suffix.lower() == ".sofa"
        else resolved_mmhr
    )
    primary_sofa = (
        resolved_mmhr
        if resolved_mmhr.suffix.lower() == ".sofa"
        else mmhr_directory / config.mmhr_sofa.name
    )
    hrir_configurations = tuple(
        replace(hrir, sofa_path=mmhr_directory / hrir.sofa_path.name)
        for hrir in config.spatial_envelope.hrir_configurations
    )
    return replace(
        config,
        ears_root=resolved_ears,
        mmhr_sofa=primary_sofa,
        spatial_envelope=replace(
            config.spatial_envelope,
            hrir_configurations=hrir_configurations,
        ),
    )


def _validate_campaign_data(config: BenchmarkConfig) -> BenchmarkConfig:
    report = doctor(config)
    if report["errors"]:
        raise ValueError("; ".join(report["errors"]))
    LOGGER.info(
        "data ready: %d EARS speakers, %d audio files, %d SOFA measurements",
        report["ears_speakers"],
        report["ears_audio_files"],
        report["sofa_measurements"],
    )
    return config


def resolve_campaign_data(
    config: BenchmarkConfig,
    data_scope: str = "auto",
    ears_root: Path | None = None,
    mmhr_root: Path | None = None,
    prompt: PromptFunction = input,
    interactive: bool | None = None,
) -> BenchmarkConfig:
    """Resolve downloads or existing paths before any campaign work starts."""
    if data_scope not in {"auto", "none", "smoke", "full", "custom"}:
        raise ValueError("data scope must be auto, none, smoke, full or custom")
    if (ears_root is None) != (mmhr_root is None):
        raise ValueError("--ears-root and --mmhr-root must be supplied together")
    if ears_root is not None and mmhr_root is not None:
        config = with_custom_data_paths(config, ears_root, mmhr_root)
        return _validate_campaign_data(config)
    if data_scope in {"smoke", "full"}:
        download_datasets(config, data_scope)
        return _validate_campaign_data(config)
    if data_scope == "none":
        return _validate_campaign_data(config)

    can_prompt = sys.stdin.isatty() if interactive is None else interactive
    if data_scope == "custom":
        if not can_prompt:
            raise ValueError(
                "--data custom requires --ears-root and --mmhr-root in a "
                "non-interactive session"
            )
        custom_ears = Path(prompt("Existing EARS root: ").strip())
        custom_mmhr = Path(
            prompt("Existing MMHR-HRIR directory or primary SOFA file: ").strip()
        )
        return _validate_campaign_data(
            with_custom_data_paths(config, custom_ears, custom_mmhr)
        )

    initial = doctor(config)
    if not initial["errors"]:
        return _validate_campaign_data(config)
    if not can_prompt:
        raise ValueError(
            "; ".join(initial["errors"])
            + ". Use --data smoke, --data full, or --data custom with "
            "--ears-root and --mmhr-root."
        )

    print("\nRequired benchmark data are missing or incomplete:")
    for error in initial["errors"]:
        print(f"  - {error}")
    print("\nChoose benchmark data:")
    print("  [s] smoke: 6 EARS speakers + configured MMHR-HRIR SOFA")
    print("  [f] full: 107 EARS speakers + four short MMHR-HRIR SOFA files")
    print("  [c] custom: use existing EARS and MMHR-HRIR paths")
    print("  [q] quit without starting the campaign")
    choice = prompt("Choice [s/f/c/q]: ").strip().lower()
    if choice in {"s", "smoke"}:
        download_datasets(config, "smoke")
        return _validate_campaign_data(config)
    if choice in {"f", "full"}:
        confirmation = prompt(
            "The full EARS corpus requires substantial disk space. Continue [y/N]? "
        ).strip().lower()
        if confirmation not in {"y", "yes"}:
            raise ValueError("full dataset download cancelled")
        download_datasets(config, "full")
        return _validate_campaign_data(config)
    if choice in {"c", "custom"}:
        custom_ears = Path(prompt("Existing EARS root: ").strip())
        custom_mmhr = Path(
            prompt("Existing MMHR-HRIR directory or primary SOFA file: ").strip()
        )
        return _validate_campaign_data(
            with_custom_data_paths(config, custom_ears, custom_mmhr)
        )
    if choice in {"q", "quit", "n", "none"}:
        raise ValueError("campaign cancelled before data preparation")
    raise ValueError(f"unknown data choice: {choice or '<empty>'}")


def _resume_phase_a(config: BenchmarkConfig, run_dir: Path) -> None:
    require_compatible_run(config, run_dir)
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
    data_scope: str = "auto",
    ears_root: Path | None = None,
    mmhr_root: Path | None = None,
    separators: tuple[tuple[str, Path], ...] = (),
    restart: bool = False,
    overwrite_separators: bool = False,
    figure_formats: tuple[str, ...] = ("png", "pdf"),
) -> Path:
    config = resolve_campaign_data(
        config,
        data_scope=data_scope,
        ears_root=ears_root,
        mmhr_root=mmhr_root,
    )

    run_dir = (config.output_root / run_id).resolve()
    configure_cache(run_dir)
    from .hrir_preflight import preflight
    # Gate before any expensive work; the report is written after Phase A setup
    # because --restart removes the run directory.
    preflight_report = preflight(config)
    if not preflight_report["passed"]:
        raise RuntimeError(
            "HRIR preflight failed (receiver map, lateralization, direction grid or "
            "comparison groups): " + json.dumps(preflight_report, indent=2))
    if restart or not run_dir.exists():
        LOGGER.info("starting Phase A in %s", run_dir)
        run_oracle_pipeline(config, run_id, overwrite=restart)
    else:
        _resume_phase_a(config, run_dir)
    atomic_text(run_dir / "hrir_preflight.json", json.dumps(preflight_report, indent=2))

    LOGGER.info("running resumable control-path and separator-SDR analyses")
    run_system_requirements(config, run_dir, stage="all")
    if config.sigma_robustness.enabled:
        LOGGER.info("running resumable estimate-delay x leakage sigma-robustness study")
        run_sigma_robustness(config, run_dir)
    for study in ("impairment_surface", "delay_surface", "gain_sweep"):
        settings = getattr(config, study)
        if settings.enabled:
            LOGGER.info("running resumable %s study at the analytical sigma", study)
            run_sigma_robustness(replace(config, sigma_robustness=settings), run_dir / study)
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
