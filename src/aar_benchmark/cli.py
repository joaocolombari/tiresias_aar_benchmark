from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from .config import ConfigError, load_config


def _parser() -> argparse.ArgumentParser:
    from .runner import STAGES

    parser = argparse.ArgumentParser(prog="aar-benchmark")
    parser.add_argument("--verbose", action="store_true")
    subcommands = parser.add_subparsers(dest="command", required=True)

    doctor = subcommands.add_parser("doctor", help="check configuration, datasets, SOFA and model checkpoints")
    doctor.add_argument("--config", required=True, type=Path)

    run_all = subcommands.add_parser(
        "run-all", help="every stage of the configuration into one run directory (resumable)")
    run_all.add_argument("--config", required=True, type=Path)
    run_all.add_argument("--run-dir", required=True, type=Path)
    run_all.add_argument("--workers", type=int, default=0,
                         help="worker processes for every stage; 0 keeps the configured value (0 = auto)")
    run_all.add_argument("--only", nargs="+", choices=STAGES, default=(),
                         help="run only these stages (same run directory, same checkpoints)")
    run_all.add_argument("--min-free-gb", type=float, default=1.0,
                         help="stop before a stage when the disk has less free space")
    run_all.add_argument("--log-file", type=Path)

    plan = subcommands.add_parser("plan", help="stages and metric-call counts of a configuration (no compute)")
    plan.add_argument("--config", required=True, type=Path)

    figures = subcommands.add_parser("paper-figures", help="rebuild the figures of one run directory")
    figures.add_argument("--run-dir", required=True, type=Path)
    figures.add_argument("--config", type=Path, help="takes G and the HRIR label from this configuration")
    figures.add_argument("--output", type=Path, help="default: <run-dir>/paper_figures")
    figures.add_argument("--uncertainty", choices=["sem", "sd"], default="sem",
                         help="shaded band of the line figures: ±1 SEM (default) or ±1 SD across dyads")
    figures.add_argument("--formats", nargs="+", default=["png", "pdf"])

    tables = subcommands.add_parser("network-tables", help="rebuild the network tables of one run directory")
    tables.add_argument("--run-dir", required=True, type=Path)

    preflight = subcommands.add_parser(
        "hrir-preflight", help="inspect SOFA receivers and verify left/right lateralization")
    preflight.add_argument("--config", required=True, type=Path)
    preflight.add_argument("--output", type=Path, help="JSON report path (default: print only)")
    preflight.add_argument("--inspect", type=Path, action="append", default=[],
                           help="additionally dump the receiver/metadata description of a SOFA file")
    return parser


def _plan(config_path: Path) -> dict:
    from .networks import call_count
    from .runner import enabled_stages
    from .sigma_robustness import mbstoi_call_count
    from dataclasses import replace

    config = load_config(config_path)
    report = {"stages": enabled_stages(config), "mbstoi_calls": {}}
    for block in ("sigma_robustness", "impairment_surface", "gain_sweep"):
        settings = getattr(config, block)
        if settings.enabled:
            from .sigma_robustness import robustness_pairs
            scoped = replace(config, sigma_robustness=settings)
            report["mbstoi_calls"][block] = mbstoi_call_count(scoped) * len(robustness_pairs(scoped))
    if config.networks.enabled:
        report["networks"] = call_count(config)
    return report


def main(argv: list[str] | None = None) -> None:
    parser = _parser()
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    if getattr(args, "log_file", None) is not None:
        log_path = args.log_file.resolve()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logging.getLogger().addHandler(handler)
    try:
        if args.command == "doctor":
            from .doctor import doctor
            report = doctor(load_config(args.config))
            print(json.dumps(report, indent=2, default=str))
            if report["errors"]:
                raise SystemExit(2)
        elif args.command == "run-all":
            from .runner import run_all
            print(run_all(args.config, args.run_dir, workers=args.workers, only=tuple(args.only),
                          min_free_gb=args.min_free_gb))
        elif args.command == "plan":
            print(json.dumps(_plan(args.config), indent=2))
        elif args.command == "paper-figures":
            from .paper_figures import FROZEN_GAIN_DB, build_paper_figures
            gain, hrir = FROZEN_GAIN_DB, "KEMAR:ears"
            if args.config:
                config = load_config(args.config)
                gain = float(config.attention.maximum_gain_db)
                hrir = config.spatial_envelope.hrir_configurations[0].label
            run_dir = args.run_dir.resolve()
            paths = build_paper_figures(run_dir, (args.output or run_dir / "paper_figures").resolve(),
                                        hrir=hrir, frozen_gain_db=gain, formats=tuple(args.formats),
                                        uncertainty=args.uncertainty)
            print(json.dumps([str(p) for p in paths], indent=2))
        elif args.command == "network-tables":
            from .network_tables import write_network_tables
            print(json.dumps([str(p) for p in write_network_tables(args.run_dir.resolve())], indent=2))
        elif args.command == "hrir-preflight":
            from .hrir_preflight import inspect_sofa, preflight
            for sofa in args.inspect:
                print(json.dumps(inspect_sofa(sofa.resolve()), indent=2))
            report = preflight(load_config(args.config), args.output.resolve() if args.output else None)
            print(json.dumps(report, indent=2))
            if not report["passed"]:
                raise SystemExit(2)
    except (ConfigError, FileExistsError, FileNotFoundError, RuntimeError, ValueError) as error:
        parser.error(str(error))
