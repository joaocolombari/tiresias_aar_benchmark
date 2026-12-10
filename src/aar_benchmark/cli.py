from __future__ import annotations

import argparse
import json
import logging
from dataclasses import replace
from pathlib import Path

from .campaign import parse_separator_spec, run_campaign
from .config import ConfigError, load_config
from .downloads import download_datasets, offer_download
from .haspi_requirements import run_haspi_requirements
from .pipeline import (
    build_report,
    doctor,
    evaluate_separator,
    prepare_run,
    reevaluate_oracles,
    run_oracle_pipeline,
    run_separator_pipeline,
)
from .sigma_intelligibility import run_sigma_intelligibility
from .sigma_robustness import run_sigma_robustness
from .system_requirements import run_system_requirements


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aar-benchmark")
    parser.add_argument("--verbose", action="store_true")
    subcommands = parser.add_subparsers(dest="command", required=True)

    doctor_parser = subcommands.add_parser("doctor", help="validate configuration, datasets and SOFA")
    doctor_parser.add_argument("--config", required=True, type=Path)

    prepare = subcommands.add_parser("prepare", help="prepare scenes and controlled oracle outputs")
    prepare.add_argument("--config", required=True, type=Path)
    prepare.add_argument("--run-id")
    prepare.add_argument("--overwrite", action="store_true")

    run_oracles = subcommands.add_parser(
        "run-oracles",
        help="run Phase A: scene preparation and controlled oracle evaluation",
    )
    run_oracles.add_argument("--config", required=True, type=Path)
    run_oracles.add_argument("--run-id")
    run_oracles.add_argument("--overwrite", action="store_true")

    refresh_oracles = subcommands.add_parser(
        "oracles-evaluate",
        help="re-evaluate controlled oracle conditions in an existing run",
    )
    refresh_oracles.add_argument("--config", required=True, type=Path)
    refresh_oracles.add_argument("--run-dir", required=True, type=Path)

    evaluate = subcommands.add_parser("evaluate", help="evaluate external separator estimates")
    evaluate.add_argument("--config", required=True, type=Path)
    evaluate.add_argument("--run-dir", required=True, type=Path)
    evaluate.add_argument("--separator", required=True)
    evaluate.add_argument("--estimates-dir", required=True, type=Path)
    evaluate.add_argument("--overwrite", action="store_true")

    run_separator = subcommands.add_parser(
        "run-separator",
        help="run Phase B evaluation for one adapted real separator",
    )
    run_separator.add_argument("--config", required=True, type=Path)
    run_separator.add_argument("--run-dir", required=True, type=Path)
    run_separator.add_argument("--separator", required=True)
    run_separator.add_argument("--estimates-dir", required=True, type=Path)
    run_separator.add_argument("--overwrite", action="store_true")

    envelope = subcommands.add_parser(
        "sigma-envelope",
        help="analytical ΔTIR envelope and sigma policy (Fig. 1 input; no audio, seconds)")
    envelope.add_argument("--config", required=True, type=Path)
    envelope.add_argument("--run-dir", required=True, type=Path)
    envelope.add_argument("--log-file", type=Path)

    report = subcommands.add_parser("report", help="aggregate available run metrics")
    report.add_argument("--run-dir", required=True, type=Path)

    figures = subcommands.add_parser(
        "figures",
        help="generate available Phase A and Phase B result figures",
    )
    figures.add_argument("--run-dir", required=True, type=Path)
    figures.add_argument(
        "--formats",
        nargs="+",
        default=["png", "pdf"],
        choices=["png", "pdf", "svg"],
    )
    figures.add_argument("--overwrite", action="store_true")

    intelligibility = subcommands.add_parser(
        "sigma-intelligibility",
        help="run or resume the pair-level MBSTOI validation of the sigma policy",
    )
    intelligibility.add_argument("--config", required=True, type=Path)
    intelligibility.add_argument("--run-dir", required=True, type=Path)

    requirements = subcommands.add_parser(
        "system-requirements",
        help="evaluate control-path delay and separator-SDR requirements with MBSTOI",
    )
    requirements.add_argument("--config", required=True, type=Path)
    requirements.add_argument("--run-dir", required=True, type=Path)
    requirements.add_argument(
        "--stage",
        choices=("coarse", "fine", "all"),
        default="all",
        help="run the coarse SDR grid, complete the fine grid, or do both",
    )
    requirements.add_argument(
        "--workers",
        type=int,
        help="override system-requirements workers; 0 selects up to eight automatically",
    )
    requirements.add_argument("--log-file", type=Path)

    robustness = subcommands.add_parser(
        "sigma-robustness",
        help="joint estimate-delay x leakage surface and analytical-sigma robustness (MBSTOI)",
    )
    robustness.add_argument("--config", required=True, type=Path)
    robustness.add_argument("--run-dir", required=True, type=Path)
    robustness.add_argument("--workers", type=int,
                            help="override workers; 0 selects up to eight automatically")
    robustness.add_argument("--log-file", type=Path)
    robustness.add_argument("--study", choices=["sigma_robustness", "impairment_surface", "delay_surface", "gain_sweep"],
                            default="sigma_robustness",
                            help="configuration block to run (default: sigma_robustness)")
    robustness.add_argument("--sigma-star-run", type=Path,
                            help="sigma-robustness run with an absolute sigma grid; adds the "
                                 "sigma*(separation, tau) policy selected there at the config's "
                                 "attention.maximum_gain_db")
    robustness.add_argument("--pair-selection-mode", choices=["reuse_sigma_validation", "speaker_disjoint"],
                            help="override the block's dyad selection (speaker_disjoint = test dyads)")

    report_parser = subcommands.add_parser(
        "robustness-report",
        help="figures and tables for sigma-robustness / gain-sweep runs",
    )
    report_parser.add_argument("--sigma-run", type=Path)
    report_parser.add_argument("--gain-run", type=Path)
    report_parser.add_argument("--output", required=True, type=Path)
    report_parser.add_argument("--formats", nargs="+", default=["png", "pdf"])

    paper_parser = subcommands.add_parser(
        "paper-figures",
        help="manuscript and supplementary figures for one primary HATS from existing metric tables",
    )
    paper_parser.add_argument("--run-dir", required=True, type=Path)
    paper_parser.add_argument("--sigma-run", type=Path)
    paper_parser.add_argument("--surface-run", type=Path)
    paper_parser.add_argument("--delay-run", type=Path)
    paper_parser.add_argument("--haspi-run", type=Path)
    paper_parser.add_argument("--gain-run", type=Path)
    paper_parser.add_argument("--hrir", default="KEMAR:ears")
    paper_parser.add_argument("--separations", nargs="+", type=float, default=[10.0, 90.0, 180.0])
    paper_parser.add_argument("--fig2-delays", nargs="+", type=float, default=[0.0, 5.0, 10.0])
    paper_parser.add_argument("--frozen-gain-db", type=float, default=20.0,
                              help="gain ceiling G of the fixed-gain figures (2, 5, 6, 7, 8)")
    paper_parser.add_argument("--uncertainty", choices=["sem", "sd"], default="sem",
                              help="shaded band of the line figures: ±1 SEM (default) or ±1 SD across dyads")
    paper_parser.add_argument("--with-haspi-tau", action="store_true",
                              help="also draw HASPI against tau (Fig. 8 HASPI row, Fig. 7b); dropped by "
                                   "DECISOES_2026-12-09 sec. 5, kept for older campaigns")
    paper_parser.add_argument("--fig4-source", choices=["surface", "separator_sdr"], default="surface",
                              help="Fig. 4 from the tau = 0 column of --surface-run (default) or from the "
                                   "separator-SDR stage of --run-dir (e.g. pilot_001)")
    paper_parser.add_argument("--output", required=True, type=Path)
    paper_parser.add_argument("--formats", nargs="+", default=["png", "pdf"])

    preflight_parser = subcommands.add_parser(
        "hrir-preflight",
        help="inspect SOFA receivers and verify left/right lateralization for every HRIR configuration",
    )
    preflight_parser.add_argument("--config", required=True, type=Path)
    preflight_parser.add_argument("--output", type=Path,
                                  help="JSON report path (default: print only)")
    preflight_parser.add_argument("--inspect", type=Path, action="append", default=[],
                                  help="additionally dump the receiver/metadata description of a SOFA file")

    haspi = subcommands.add_parser(
        "haspi-requirements",
        help="evaluate hearing-loss-aware oracle requirements without hearing-aid processing",
    )
    haspi.add_argument("--config", required=True, type=Path)
    haspi.add_argument("--run-dir", required=True, type=Path)
    haspi.add_argument(
        "--stage",
        choices=("control", "separator", "estimate_delay", "gain_sweep", "all"),
        default="all",
    )
    haspi.add_argument(
        "--workers",
        type=int,
        help="override HASPI workers; 0 selects up to eight automatically",
    )
    haspi.add_argument("--log-file", type=Path)

    campaign = subcommands.add_parser(
        "campaign",
        help="run or resume the complete Phase A and Phase B campaign",
    )
    campaign.add_argument("--config", required=True, type=Path)
    campaign.add_argument("--run-id", required=True)
    campaign.add_argument(
        "--data",
        choices=("auto", "none", "smoke", "full", "custom"),
        default="auto",
        help="resolve campaign data; auto prompts only when configured data are missing",
    )
    campaign.add_argument(
        "--ears-root",
        type=Path,
        help="existing EARS root for --data custom or non-interactive execution",
    )
    campaign.add_argument(
        "--mmhr-root",
        type=Path,
        help="existing MMHR-HRIR directory or primary SOFA file",
    )
    campaign.add_argument(
        "--separator",
        action="append",
        default=[],
        metavar="NAME=ESTIMATES_DIR",
        help="add one Phase B separator result directory; may be repeated",
    )
    campaign.add_argument(
        "--workers",
        type=int,
        default=0,
        help="worker count for MBSTOI analyses; 0 selects up to eight automatically",
    )
    campaign.add_argument(
        "--restart",
        action="store_true",
        help="delete and rebuild the configured run directory",
    )
    campaign.add_argument("--overwrite-separators", action="store_true")
    campaign.add_argument(
        "--formats",
        nargs="+",
        default=["png", "pdf"],
        choices=["png", "pdf", "svg"],
    )
    campaign.add_argument("--log-file", type=Path)

    freeze = subcommands.add_parser("freeze-manifests", help="freeze portable training/validation/test speakers and files")
    freeze.add_argument("--config", type=Path, required=True)
    freeze.add_argument("--output", type=Path, required=True)
    precision = subcommands.add_parser("precision-plan", help="size held-out dyads using development paired differences")
    precision.add_argument("--input", type=Path, required=True)
    precision.add_argument("--metric", required=True)
    precision.add_argument("--output", type=Path, required=True)
    precision.add_argument("--half-width", type=float, default=.005)
    precision.add_argument("--margin", type=float, default=.01)
    precision.add_argument("--max-dyads", type=int, default=50)
    for name in ("factorial-manifest", "materialize-batch"):
        batch = subcommands.add_parser(name)
        batch.add_argument("--config", type=Path, required=True)
        batch.add_argument("--run-dir", type=Path, required=True)
        if name == "materialize-batch":
            batch.add_argument("--offset", type=int, default=0)
            batch.add_argument("--size", type=int, default=16)
    adapter = subcommands.add_parser("run-adapter", help="execute a separator command contract over one batch")
    adapter.add_argument("--batch-dir", type=Path, required=True)
    adapter.add_argument("--spec", type=Path, required=True)
    adapter.add_argument("--estimates-dir", type=Path, required=True)
    collect = subcommands.add_parser("collect-batches", help="require complete, non-overlapping factorial results")
    collect.add_argument("--run-dir", type=Path, required=True)
    collect.add_argument("--separator", required=True)
    validation = subcommands.add_parser("validate-local", help="time-bounded real-model and reduced-grid audit")
    validation.add_argument("--config", type=Path, default=Path("configs/validation.yaml"))
    validation.add_argument("--output", type=Path, required=True)
    validation.add_argument("--max-seconds", type=float, default=3600)
    validation.add_argument("--dense-angle-step", type=float, default=10)
    validation.add_argument("--dense-sigma-step", type=float, default=None,
                            help="exhaustive sigma grid step for the dense reference; default uses configured sigma values")

    for scope in ("smoke", "full"):
        download = subcommands.add_parser(
            f"data-download-{scope}",
            help=f"download the {scope} EARS/MMHR-HRIR dataset bundle",
        )
        download.add_argument("--config", required=True, type=Path)
        download.add_argument("--overwrite", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = _parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    if getattr(args, "log_file", None) is not None:
        log_path = args.log_file.resolve()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logging.getLogger().addHandler(handler)
    try:
        if args.command == "validate-local":
            from .validation import validate_local
            result = validate_local(args.config, args.output.resolve(), args.max_seconds, args.dense_angle_step,
                                    args.dense_sigma_step)
            print(result)
            if json.loads(result.read_text())["status"] != "passed":
                raise SystemExit(2)
        elif args.command == "freeze-manifests":
            from .manifests import freeze_manifest
            print(freeze_manifest(load_config(args.config), args.output.resolve()))
        elif args.command == "precision-plan":
            from .statistics import precision_plan
            print(precision_plan(args.input, args.metric, args.output, args.half_width, args.margin, args.max_dyads))
        elif args.command in {"factorial-manifest", "materialize-batch"}:
            from .batches import factorial_manifest, materialize_batch
            config, run_dir = load_config(args.config), args.run_dir.resolve()
            print(factorial_manifest(config, run_dir) if args.command == "factorial-manifest"
                  else materialize_batch(config, run_dir, args.offset, args.size))
        elif args.command == "run-adapter":
            from .batches import run_adapter
            print(run_adapter(args.batch_dir.resolve(), args.spec.resolve(), args.estimates_dir.resolve()))
        elif args.command == "collect-batches":
            from .batches import collect_batches
            print(collect_batches(args.run_dir.resolve(), args.separator))
        elif args.command == "doctor":
            config = load_config(args.config)
            initial = doctor(config)
            if initial["errors"] and offer_download(config, initial["errors"]):
                initial = doctor(config)
            report = initial
            print(json.dumps(report, indent=2))
            if report["errors"]:
                raise SystemExit(2)
        elif args.command == "prepare":
            config = load_config(args.config)
            initial = doctor(config)
            if initial["errors"]:
                offer_download(config, initial["errors"])
            path = prepare_run(config, args.run_id, args.overwrite)
            print(path)
        elif args.command == "run-oracles":
            config = load_config(args.config)
            initial = doctor(config)
            if initial["errors"]:
                offer_download(config, initial["errors"])
            path = run_oracle_pipeline(config, args.run_id, args.overwrite)
            print(path)
        elif args.command == "oracles-evaluate":
            paths = reevaluate_oracles(
                load_config(args.config), args.run_dir.resolve()
            )
            print(json.dumps([str(path) for path in paths], indent=2))
        elif args.command == "evaluate":
            path = evaluate_separator(
                load_config(args.config),
                args.run_dir.resolve(),
                args.separator,
                args.estimates_dir.resolve(),
                args.overwrite,
            )
            print(path)
        elif args.command == "sigma-envelope":
            from .sigma_experiment import run_sigma_experiment

            for path in run_sigma_experiment(load_config(args.config), args.run_dir.resolve()):
                print(path)
        elif args.command == "report":
            print(build_report(args.run_dir.resolve()))
        elif args.command == "figures":
            from .figures import generate_figures

            paths = generate_figures(
                args.run_dir.resolve(),
                tuple(args.formats),
                args.overwrite,
            )
            print(json.dumps([str(path) for path in paths], indent=2))
        elif args.command == "sigma-intelligibility":
            result = run_sigma_intelligibility(
                load_config(args.config), args.run_dir.resolve()
            )
            print(json.dumps([str(path) for path in result or ()], indent=2))
        elif args.command == "system-requirements":
            config = load_config(args.config)
            if args.workers is not None:
                if args.workers < 0:
                    raise ValueError("workers cannot be negative")
                config = replace(
                    config,
                    system_requirements=replace(
                        config.system_requirements, workers=args.workers
                    ),
                )
            result = run_system_requirements(
                config, args.run_dir.resolve(), stage=args.stage
            )
            print(json.dumps([str(path) for path in result], indent=2))
        elif args.command == "sigma-robustness":
            config = load_config(args.config)
            if args.study != "sigma_robustness":
                config = replace(config, sigma_robustness=getattr(config, args.study))
            if not config.sigma_robustness.enabled:
                config = replace(config, sigma_robustness=replace(config.sigma_robustness, enabled=True))
            if args.workers is not None:
                if args.workers < 0:
                    raise ValueError("workers cannot be negative")
                config = replace(config, sigma_robustness=replace(
                    config.sigma_robustness, workers=args.workers))
            if args.pair_selection_mode:
                config = replace(config, sigma_robustness=replace(
                    config.sigma_robustness, pair_selection_mode=args.pair_selection_mode))
            if args.sigma_star_run:
                import pandas as pd
                from .provenance import atomic_csv
                from .sigma_robustness import select_sigma_star
                source = args.sigma_star_run.resolve() / "metrics" / "sigma_robustness_pair_scores.csv"
                if not source.is_file():
                    raise FileNotFoundError(source)
                star = select_sigma_star(pd.read_csv(source), float(config.attention.maximum_gain_db),
                                         config.sigma_robustness.practical_margin)
                star["selection_run"] = str(args.sigma_star_run)
                atomic_csv(star, args.run_dir.resolve() / "metrics" / "sigma_star_selection.csv")
                config = replace(config, sigma_robustness=replace(
                    config.sigma_robustness, sigma_star_deg=tuple(
                        (float(r.source_separation_deg), float(r.estimate_delay_ms), float(r.sigma_star_deg))
                        for r in star.itertuples())))
            result = run_sigma_robustness(config, args.run_dir.resolve())
            print(json.dumps([str(path) for path in result], indent=2))
        elif args.command == "robustness-report":
            from .robustness_report import build_robustness_report
            paths = build_robustness_report(
                args.sigma_run.resolve() if args.sigma_run else None,
                args.gain_run.resolve() if args.gain_run else None,
                args.output.resolve(), tuple(args.formats))
            print(json.dumps([str(p) for p in paths], indent=2))
        elif args.command == "paper-figures":
            from .paper_figures import build_paper_figures
            paths = build_paper_figures(
                args.run_dir.resolve(), args.output.resolve(),
                sigma_run=args.sigma_run.resolve() if args.sigma_run else None,
                surface_run=args.surface_run.resolve() if args.surface_run else None,
                delay_run=args.delay_run.resolve() if args.delay_run else None,
                haspi_run=args.haspi_run.resolve() if args.haspi_run else None,
                gain_run=args.gain_run.resolve() if args.gain_run else None,
                hrir=args.hrir, separations=tuple(args.separations),
                fig2_delays_ms=tuple(args.fig2_delays), formats=tuple(args.formats),
                frozen_gain_db=args.frozen_gain_db, fig4_source=args.fig4_source,
                with_haspi_tau=args.with_haspi_tau, uncertainty=args.uncertainty)
            print(json.dumps([str(p) for p in paths], indent=2))
        elif args.command == "hrir-preflight":
            from .hrir_preflight import inspect_sofa, preflight
            for sofa in args.inspect:
                print(json.dumps(inspect_sofa(sofa.resolve()), indent=2))
            report = preflight(load_config(args.config),
                               args.output.resolve() if args.output else None)
            print(json.dumps(report, indent=2))
            if not report["passed"]:
                raise SystemExit(2)
        elif args.command == "haspi-requirements":
            config = load_config(args.config)
            if not config.haspi_requirements.enabled:
                config = replace(
                    config,
                    haspi_requirements=replace(
                        config.haspi_requirements, enabled=True
                    ),
                )
            if args.workers is not None:
                if args.workers < 0:
                    raise ValueError("workers cannot be negative")
                config = replace(
                    config,
                    haspi_requirements=replace(
                        config.haspi_requirements, workers=args.workers
                    ),
                )
            result = run_haspi_requirements(
                config, args.run_dir.resolve(), stage=args.stage
            )
            print(json.dumps([str(path) for path in result], indent=2))
        elif args.command == "campaign":
            if args.workers < 0:
                raise ValueError("workers cannot be negative")
            config = load_config(args.config)
            config = replace(
                config,
                sigma_intelligibility=replace(
                    config.sigma_intelligibility, workers=args.workers
                ),
                system_requirements=replace(
                    config.system_requirements, workers=args.workers
                ),
                haspi_requirements=replace(
                    config.haspi_requirements, workers=args.workers
                ),
                sigma_robustness=replace(config.sigma_robustness, workers=args.workers),
                impairment_surface=replace(config.impairment_surface, workers=args.workers),
                delay_surface=replace(config.delay_surface, workers=args.workers),
                gain_sweep=replace(config.gain_sweep, workers=args.workers),
            )
            separators = tuple(parse_separator_spec(value) for value in args.separator)
            path = run_campaign(
                config,
                args.run_id,
                data_scope=args.data,
                ears_root=args.ears_root,
                mmhr_root=args.mmhr_root,
                separators=separators,
                restart=args.restart,
                overwrite_separators=args.overwrite_separators,
                figure_formats=tuple(args.formats),
            )
            print(path)
        elif args.command == "run-separator":
            path = run_separator_pipeline(
                load_config(args.config),
                args.run_dir.resolve(),
                args.separator,
                args.estimates_dir.resolve(),
                args.overwrite,
            )
            print(path)
        elif args.command in {"data-download-smoke", "data-download-full"}:
            scope = "smoke" if args.command.endswith("smoke") else "full"
            summary = download_datasets(load_config(args.config), scope, args.overwrite)
            print(json.dumps(summary, indent=2))
    except (ConfigError, FileExistsError, FileNotFoundError, RuntimeError, ValueError) as error:
        parser.error(str(error))
