"""Figures and summary tables for the sigma-robustness and reinforcement-scale runs.

Inputs are the ``metrics/sigma_robustness_surface.csv`` and
``metrics/sigma_robustness_ranking.csv`` files written by
:func:`aar_benchmark.sigma_robustness.run_sigma_robustness`. Every number is a
model prediction (MBSTOI), averaged over speaker dyads; with three local dyads
the intervals are descriptive only.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402

from .provenance import atomic_csv  # noqa: E402

# Reference categorical order (validated palette): blue, orange, aqua, yellow, magenta.
CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
TEXT = "#191919"
MUTED = "#666666"
ALIGNMENT_LABEL = {"q0": "Q0 (reference on direct clock)", "qd": "QD (reference shifted by τ)",
                   "qstar": "Q* = max(Q0, QD)"}


def _style() -> None:
    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9, "legend.fontsize": 8,
        "xtick.labelsize": 8, "ytick.labelsize": 8, "figure.dpi": 150, "savefig.dpi": 300,
        "savefig.bbox": "tight", "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6,
        "axes.edgecolor": "#bbbbbb", "text.color": TEXT, "axes.labelcolor": TEXT,
        "xtick.color": MUTED, "ytick.color": MUTED, "lines.linewidth": 2.0,
        "lines.markersize": 5, "svg.fonttype": "none",
    })


def _sequential(count: int) -> list:
    """Single-hue blue ramp, light to dark, for ordered levels (delay, lambda)."""
    return [plt.get_cmap("Blues")(v) for v in np.linspace(0.35, 0.95, count)]


def _save(fig: plt.Figure, base: Path, formats: Iterable[str]) -> list[Path]:
    paths = []
    for extension in formats:
        path = base.with_suffix(f".{extension}")
        fig.savefig(path)
        paths.append(path)
    plt.close(fig)
    return paths


def _sdr(value: float) -> str:
    return "ideal" if math.isinf(value) else f"{value:g} dB"


def _scale(value: float) -> str:
    return "only" if math.isinf(value) else f"{value:g}"


def _read(run_dir: Path, name: str) -> pd.DataFrame | None:
    path = run_dir / "metrics" / name
    return pd.read_csv(path) if path.is_file() else None


def sigma_degradation_figure(ranking: pd.DataFrame, destination: Path, hrir: str,
                             formats: Iterable[str]) -> list[Path]:
    """MBSTOI vs sigma multiplier per separation; one line per estimate delay (ideal leakage)."""
    frame = ranking.loc[(ranking.reference_alignment == "q0") & (ranking.hrir_configuration == hrir)
                        & np.isinf(ranking.separator_sdr_db) & (ranking.reinforcement_scale == 1.0)]
    separations = sorted(frame.source_separation_deg.unique())
    delays = sorted(frame.estimate_delay_ms.unique())
    colors = _sequential(len(delays))
    fig, axes = plt.subplots(1, len(separations), figsize=(2.3 * len(separations), 2.6), sharey=True)
    axes = np.atleast_1d(axes)
    for axis, separation in zip(axes, separations):
        part = frame.loc[frame.source_separation_deg == separation]
        for color, delay in zip(colors, delays):
            curve = part.loc[part.estimate_delay_ms == delay].sort_values("sigma_multiplier")
            axis.plot(curve.sigma_multiplier, curve.mean_mbstoi, color=color, marker="o",
                      label=f"τ = {delay:g} ms")
        axis.axvline(1.0, color=MUTED, linewidth=1, linestyle="--")
        axis.set_xscale("log", base=2)
        axis.set_xticks(sorted(part.sigma_multiplier.unique()))
        axis.set_xticklabels([f"{v:g}" for v in sorted(part.sigma_multiplier.unique())],
                             rotation=45)
        axis.minorticks_off()
        axis.set_title(f"Δ = {separation:g}°")
        axis.set_xlabel("σ / σ_analytical")
    axes[0].set_ylabel("Angular-mean MBSTOI")
    axes[-1].legend(frameon=False, loc="center left", bbox_to_anchor=(1.02, 0.5))
    fig.suptitle(f"Analytical-σ degradation under estimate delay ({hrir}, ideal separation, λ = 1, Q0)",
                 fontsize=10, y=1.06)
    return _save(fig, destination, formats)


def benefit_heatmap_figure(surface: pd.DataFrame, destination: Path, hrir: str,
                           formats: Iterable[str], alignment: str = "q0",
                           scale: float = 1.0) -> list[Path]:
    """B = Q - Q(UNPROC) at the analytical width over delay x leakage, per separation."""
    frame = surface.loc[(surface.reference_alignment == alignment)
                        & (surface.hrir_configuration == hrir)
                        & (surface.reinforcement_scale == scale)]
    separations = sorted(frame.source_separation_deg.unique())
    sdrs = sorted(frame.separator_sdr_db.unique(), key=lambda v: (not math.isinf(v), -v))
    delays = sorted(frame.estimate_delay_ms.unique())
    limit = float(np.nanmax(np.abs(frame.mean_gain_over_unprocessed))) or 0.1
    norm = TwoSlopeNorm(vmin=-limit, vcenter=0.0, vmax=limit)
    fig, axes = plt.subplots(1, len(separations), figsize=(2.2 * len(separations), 2.6), sharey=True)
    axes = np.atleast_1d(axes)
    image = None
    for axis, separation in zip(axes, separations):
        part = frame.loc[frame.source_separation_deg == separation]
        grid = np.full((len(delays), len(sdrs)), np.nan)
        for i, delay in enumerate(delays):
            for j, sdr in enumerate(sdrs):
                cell = part.loc[(part.estimate_delay_ms == delay) & (part.separator_sdr_db == sdr)]
                if len(cell):
                    grid[i, j] = cell.mean_gain_over_unprocessed.iloc[0]
        image = axis.imshow(grid, cmap="RdBu", norm=norm, aspect="auto")
        for i in range(len(delays)):
            for j in range(len(sdrs)):
                value = grid[i, j]
                if np.isfinite(value):
                    axis.text(j, i, f"{value:+.3f}", ha="center", va="center", fontsize=7,
                              color="white" if abs(value) > 0.6 * limit else TEXT)
        axis.set_xticks(range(len(sdrs)), [_sdr(v) for v in sdrs])
        axis.set_yticks(range(len(delays)), [f"{v:g}" for v in delays])
        axis.set_title(f"Δ = {separation:g}°")
        axis.set_xlabel("Leakage SDR")
        axis.grid(False)
    axes[0].set_ylabel("Estimate delay τ (ms)")
    fig.colorbar(image, ax=axes, shrink=0.85, label="B = MBSTOI − MBSTOI(UNPROC)")
    fig.suptitle(f"Benefit over the unprocessed scene ({hrir}, analytical σ, λ = {_scale(scale)}, "
                 f"{alignment.upper() if alignment != 'qstar' else 'Q*'})", fontsize=10, y=1.06)
    return _save(fig, destination, formats)


def lambda_figure(surface: pd.DataFrame, destination: Path, formats: Iterable[str],
                  sdr: float = math.inf) -> list[Path]:
    """B vs reinforcement scale, mean over separations, one panel per alignment."""
    frame = surface.loc[surface.separator_sdr_db == sdr]
    alignments = [a for a in ("q0", "qd", "qstar") if a in set(frame.reference_alignment)]
    scales = sorted(frame.reinforcement_scale.unique())
    positions = {s: i for i, s in enumerate(scales)}
    delays = sorted(frame.estimate_delay_ms.unique())
    colors = _sequential(len(delays))
    fig, axes = plt.subplots(1, len(alignments), figsize=(3.0 * len(alignments), 2.8), sharey=True)
    axes = np.atleast_1d(axes)
    for axis, alignment in zip(axes, alignments):
        part = frame.loc[frame.reference_alignment == alignment]
        mean = part.groupby(["estimate_delay_ms", "reinforcement_scale"], as_index=False)[
            "mean_gain_over_unprocessed"].mean()
        for color, delay in zip(colors, delays):
            curve = mean.loc[mean.estimate_delay_ms == delay].sort_values("reinforcement_scale")
            axis.plot([positions[s] for s in curve.reinforcement_scale], curve.mean_gain_over_unprocessed,
                      color=color, marker="o", label=f"τ = {delay:g} ms")
        axis.axhline(0.0, color=MUTED, linewidth=1)
        axis.set_xticks(range(len(scales)), [_scale(s) for s in scales])
        axis.set_xlabel("Reinforcement scale λ")
        axis.set_title(ALIGNMENT_LABEL[alignment], fontsize=9)
    axes[0].set_ylabel("B (mean over separations)")
    axes[-1].legend(frameon=False, loc="center left", bbox_to_anchor=(1.02, 0.5))
    fig.suptitle(f"Benefit vs reinforcement scale (analytical σ, leakage {_sdr(sdr)})", fontsize=10, y=1.06)
    return _save(fig, destination, formats)


def decomposition_figure(surface: pd.DataFrame, destination: Path, formats: Iterable[str],
                         alignment: str = "q0", sdr: float = 10.0) -> list[Path]:
    """L_delay and L_res vs lambda at each delay (mean over separations)."""
    frame = surface.loc[(surface.reference_alignment == alignment) & (surface.separator_sdr_db == sdr)
                        & (surface.estimate_delay_ms > 0)]
    scales = sorted(frame.reinforcement_scale.unique())
    delays = sorted(frame.estimate_delay_ms.unique())
    mean = frame.groupby(["estimate_delay_ms", "reinforcement_scale"], as_index=False)[
        ["mean_l_delay", "mean_l_res"]].mean()
    fig, axes = plt.subplots(1, len(delays), figsize=(2.3 * len(delays), 2.6), sharey=True)
    axes = np.atleast_1d(axes)
    width = 0.38
    for axis, delay in zip(axes, delays):
        part = mean.loc[mean.estimate_delay_ms == delay].set_index("reinforcement_scale").reindex(scales)
        x = np.arange(len(scales))
        axis.bar(x - width / 2, part.mean_l_delay, width, color=CATEGORICAL[0], label="L_delay")
        axis.bar(x + width / 2, part.mean_l_res, width, color=CATEGORICAL[1], label="L_res")
        axis.set_xticks(x, [_scale(s) for s in scales])
        axis.set_title(f"τ = {delay:g} ms")
        axis.set_xlabel("λ")
    axes[0].set_ylabel("MBSTOI loss")
    axes[-1].legend(frameon=False, loc="center left", bbox_to_anchor=(1.02, 0.5))
    fig.suptitle(f"Loss decomposition (analytical σ, leakage {_sdr(sdr)}, "
                 f"{alignment.upper() if alignment != 'qstar' else 'Q*'}, mean over separations)",
                 fontsize=10, y=1.06)
    return _save(fig, destination, formats)


HATS_ORDER = ["KEMAR:ears", "HEAD:ears", "DADEC:ears", "HBK:ears", "HBK:bte_front"]


def hats_figure(surface: pd.DataFrame, destination: Path, formats: Iterable[str]) -> list[Path]:
    """Ideal-separation benefit and refined best width per HATS/microphone (tau = 0)."""
    frame = surface.loc[(surface.reference_alignment == "q0") & (surface.reinforcement_scale == 1.0)
                        & (surface.estimate_delay_ms == 0.0) & np.isinf(surface.separator_sdr_db)]
    present = list(frame.hrir_configuration.unique())
    hrirs = [h for h in HATS_ORDER if h in present] + sorted(set(present) - set(HATS_ORDER))
    separations = sorted(frame.source_separation_deg.unique())
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 2.8), gridspec_kw={"wspace": 0.35})
    width = 0.8 / len(hrirs)
    x = np.arange(len(separations))
    for index, hrir in enumerate(hrirs):
        part = frame.loc[frame.hrir_configuration == hrir].set_index("source_separation_deg").reindex(separations)
        offset = (index - (len(hrirs) - 1) / 2) * width
        color = CATEGORICAL[index % len(CATEGORICAL)]
        axes[0].bar(x + offset, part.mean_gain_over_unprocessed, width * 0.9, color=color, label=hrir)
        axes[1].plot(x + offset, part.best_multiplier_refined, linestyle="none", marker="o",
                     markersize=6, color=color)
    for axis in axes:
        axis.set_xticks(x, [f"{v:g}°" for v in separations])
        axis.set_xlabel("Source separation")
    axes[0].set_ylabel("B = MBSTOI − MBSTOI(UNPROC)")
    axes[0].set_title("Benefit, ideal separation", fontsize=9)
    axes[1].axhline(1.0, color=MUTED, linestyle="--", linewidth=1)
    axes[1].set_ylim(0.8, 1.2)
    axes[1].set_ylabel("Refined best σ / σ_analytical")
    axes[1].set_title("Empirical MBSTOI optimum (reference)", fontsize=9)
    axes[1].legend(*axes[0].get_legend_handles_labels(), frameon=False, loc="center left",
                   bbox_to_anchor=(1.02, 0.5))
    fig.suptitle("HATS/microphone comparison at τ = 0, λ = 1, Q0", fontsize=10, y=1.06)
    return _save(fig, destination, formats)


def build_robustness_report(sigma_run: Path | None, lambda_run: Path | None, destination: Path,
                            formats: tuple[str, ...] = ("png", "pdf")) -> list[Path]:
    _style()
    destination.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    if sigma_run is not None:
        ranking = _read(sigma_run, "sigma_robustness_ranking.csv")
        surface = _read(sigma_run, "sigma_robustness_surface.csv")
        if ranking is not None and surface is not None:
            for frame in (ranking, surface):
                if "reinforcement_scale" not in frame:
                    frame["reinforcement_scale"] = 1.0
                if "reference_alignment" not in frame:
                    frame["reference_alignment"] = "q0"
            for hrir in sorted(surface.hrir_configuration.unique()):
                tag = hrir.replace(":", "_")
                outputs += sigma_degradation_figure(ranking, destination / f"fig_sigma_degradation_{tag}",
                                                    hrir, formats)
                outputs += benefit_heatmap_figure(surface, destination / f"fig_benefit_heatmap_{tag}",
                                                  hrir, formats)
            if surface.hrir_configuration.nunique() > 1:
                outputs += hats_figure(surface, destination / "fig_hats_comparison", formats)
                table = surface.loc[(surface.reference_alignment == "q0")
                                    & (surface.estimate_delay_ms == 0.0)].copy()
                path = destination / "table_hats_tau0.csv"
                atomic_csv(table, path)
                outputs.append(path)
    if lambda_run is not None:
        surface = _read(lambda_run, "sigma_robustness_surface.csv")
        if surface is not None:
            for sdr in sorted(surface.separator_sdr_db.unique(), key=lambda v: (not math.isinf(v), -v)):
                name = "ideal" if math.isinf(sdr) else f"{sdr:g}dB"
                outputs += lambda_figure(surface, destination / f"fig_lambda_benefit_{name}", formats, sdr)
            for alignment in sorted(surface.reference_alignment.unique()):
                outputs += decomposition_figure(surface, destination / f"fig_lambda_decomposition_{alignment}",
                                                formats, alignment)
            summary = surface.groupby(["reference_alignment", "reinforcement_scale", "estimate_delay_ms",
                                       "separator_sdr_db"], as_index=False)[[
                "mean_mbstoi", "mean_gain_over_unprocessed", "mean_l_delay", "mean_l_res",
                "positive_benefit_dyads", "speech_pair_count"]].agg({
                    "mean_mbstoi": "mean", "mean_gain_over_unprocessed": "mean", "mean_l_delay": "mean",
                    "mean_l_res": "mean", "positive_benefit_dyads": "sum", "speech_pair_count": "sum"})
            summary = summary.rename(columns={"positive_benefit_dyads": "positive_dyad_separation_cells",
                                              "speech_pair_count": "dyad_separation_cells"})
            path = destination / "table_lambda_mean_over_separations.csv"
            atomic_csv(summary, path)
            outputs.append(path)
    return outputs
