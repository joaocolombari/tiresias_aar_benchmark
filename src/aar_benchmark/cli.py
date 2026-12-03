from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from .config import ConfigError, load_config
from .downloads import download_datasets, offer_download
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
    try:
        if args.command == "doctor":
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
