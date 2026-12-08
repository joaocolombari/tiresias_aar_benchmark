"""Figures and summary tables for the sigma-robustness and gain-sweep runs.

Inputs are the ``metrics/sigma_robustness_surface.csv`` and
``metrics/sigma_robustness_ranking.csv`` files written by
:func:`aar_benchmark.sigma_robustness.run_sigma_robustness`. Every number is a
model prediction (MBSTOI), averaged over speaker dyads; with three local dyads
the intervals are descriptive only.

Visual identity follows :mod:`aar_benchmark.figures` (pilot campaign): seaborn
``whitegrid``/``colorblind`` theme, ``vlag`` centred at zero for signed
differences, ``rocket_r`` for non-negative spreads and ``viridis`` for ordered
levels. When more than one HATS/microphone is present, results are first
averaged per HATS and then summarised as the mean across HATS, with the
between-HATS standard deviation reported separately.

MBSTOI always uses the clean target on the direct-path clock as reference.
Notation: ``ΔMBSTOI vs. UNPROC`` = MBSTOI(condition) − MBSTOI(UNPROC);
``MBSTOI loss from delay`` = MBSTOI(ORACLE0) − MBSTOI(τ, ideal separation);
``MBSTOI loss from leakage`` = MBSTOI(τ, ideal separation) − MBSTOI(condition).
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
import seaborn as sns  # noqa: E402
from matplotlib.cm import ScalarMappable  # noqa: E402
from matplotlib.colors import Normalize  # noqa: E402

from .figures import _style  # noqa: E402  (pilot-campaign visual identity)
from .provenance import atomic_csv  # noqa: E402

HATS_ORDER = ["KEMAR:ears", "HEAD:ears", "DADEC:ears", "HBK:ears", "HBK:bte_front"]
ZERO_LINE = {"color": "0.35", "linewidth": 0.8, "linestyle": "--"}


def _ordered(count: int) -> list:
    return sns.color_palette("viridis", count)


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


def _sdr_order(values) -> list[float]:
    return sorted(values, key=lambda v: (not math.isinf(v), -v))


def _read(run_dir: Path, name: str) -> pd.DataFrame | None:
    path = run_dir / "metrics" / name
    return pd.read_csv(path) if path.is_file() else None


def _hats_label(frame: pd.DataFrame) -> str:
    count = frame.hrir_configuration.nunique()
    if count == 1:
        return str(frame.hrir_configuration.iloc[0])
    return f"mean ± 1 SD across {count} HATS/microphones"


def _across_hats(frame: pd.DataFrame, keys: list[str], value: str) -> pd.DataFrame:
    """Average per HATS over ``keys``, then mean and SD across HATS."""
    per_hats = frame.groupby(["hrir_configuration", *keys], as_index=False)[value].mean()
    stats = per_hats.groupby(keys)[value].agg(["mean", "std"]).reset_index()
    stats["std"] = stats["std"].fillna(0.0)
    return stats


def _band(axis, x, mean, spread, color, label) -> None:
    axis.fill_between(x, mean - spread, mean + spread, color=color, alpha=0.2, linewidth=0)
    axis.plot(x, mean, color=color, marker="o", label=label)


def sigma_degradation_figure(ranking: pd.DataFrame, destination: Path,
                             formats: Iterable[str]) -> list[Path]:
    """ΔMBSTOI vs σ multiplier, relative to each HATS's analytical σ at τ = 0.

    One panel per separation, one line per estimate delay (ideal separation,
    unit reinforcement scale, direct-path reference). Band = ±1 SD across HATS.
    """
    frame = _frozen(ranking)
    frame = frame.loc[np.isinf(frame.separator_sdr_db)].copy()
    reference = frame.loc[np.isclose(frame.sigma_multiplier, 1.0) & (frame.estimate_delay_ms == 0.0),
                          ["hrir_configuration", "source_separation_deg", "mean_mbstoi"]].rename(
        columns={"mean_mbstoi": "reference_mbstoi"})
    frame = frame.merge(reference, on=["hrir_configuration", "source_separation_deg"], how="left")
    frame["delta_mbstoi"] = frame["mean_mbstoi"] - frame["reference_mbstoi"]
    label = _hats_label(frame)
    stats = _across_hats(frame, ["source_separation_deg", "estimate_delay_ms", "sigma_multiplier"],
                         "delta_mbstoi")
    separations = sorted(stats.source_separation_deg.unique())
    delays = sorted(stats.estimate_delay_ms.unique())
    colors = _ordered(len(delays))
    fig, axes = plt.subplots(1, len(separations), figsize=(3.0 * len(separations) + 1.2, 3.4),
                             sharey=True, constrained_layout=True)
    axes = np.atleast_1d(axes)
    for index, (axis, separation) in enumerate(zip(axes, separations)):
        part = stats.loc[stats.source_separation_deg == separation]
        for color, delay in zip(colors, delays):
            curve = part.loc[part.estimate_delay_ms == delay].sort_values("sigma_multiplier")
            _band(axis, curve.sigma_multiplier.to_numpy(float), curve["mean"].to_numpy(float),
                  curve["std"].to_numpy(float), color, f"{delay:g}")
        axis.axvline(1.0, **ZERO_LINE)
        axis.axhline(0.0, **ZERO_LINE)
        axis.set_xscale("log", base=2)
        ticks = sorted(part.sigma_multiplier.unique())
        axis.set_xticks(ticks)
        axis.set_xticklabels([f"{v:g}" for v in ticks])
        axis.tick_params(axis="x", rotation=45)
        axis.minorticks_off()
        axis.set_title(f"({chr(97 + index)}) {separation:g} deg", loc="left")
        axis.set_xlabel("σ / σ_analytical")
    axes[0].set_ylabel("ΔMBSTOI vs. analytical σ at τ = 0")
    axes[-1].legend(title="Estimate delay (ms)", loc="center left", bbox_to_anchor=(1.02, 0.5))
    fig.suptitle(f"Analytical-σ degradation under estimate delay | {label}", fontsize=11)
    return _save(fig, destination, formats)


def benefit_heatmap_figure(surface: pd.DataFrame, destination: Path,
                           formats: Iterable[str]) -> list[Path]:
    """ΔMBSTOI vs. UNPROC at the analytical σ: separation x delay, one column per leakage.

    Top row: mean across HATS. Bottom row (multi-HATS only): SD across HATS.
    """
    frame = _frozen(surface)
    label = _hats_label(frame)
    stats = _across_hats(frame, ["separator_sdr_db", "source_separation_deg", "estimate_delay_ms"],
                         "mean_delta_vs_unprocessed")
    multi = frame.hrir_configuration.nunique() > 1
    sdrs = _sdr_order(stats.separator_sdr_db.unique())
    limit = max(float(np.nanmax(np.abs(stats["mean"]))), 1e-6)
    spread_max = max(float(np.nanmax(stats["std"])), 1e-6)
    rows = 2 if multi else 1
    fig, axes = plt.subplots(rows, len(sdrs), figsize=(3.6 * len(sdrs) + 0.8, 3.6 * rows),
                             sharey=True, squeeze=False, constrained_layout=True)
    for column, sdr in enumerate(sdrs):
        part = stats.loc[stats.separator_sdr_db == sdr]
        mean = part.pivot(index="source_separation_deg", columns="estimate_delay_ms", values="mean")
        mean.columns = [f"{v:g}" for v in mean.columns]
        mean.index = [f"{v:g}" for v in mean.index]
        sns.heatmap(mean, annot=True, fmt=".3f", cmap="vlag", center=0.0, vmin=-limit, vmax=limit,
                    linewidths=0.4, linecolor="white", cbar=False, ax=axes[0, column])
        axes[0, column].set_title(f"({chr(97 + column)}) Leakage: {_sdr(sdr)}", loc="left")
        if multi:
            spread = part.pivot(index="source_separation_deg", columns="estimate_delay_ms", values="std")
            spread.columns = [f"{v:g}" for v in spread.columns]
            spread.index = [f"{v:g}" for v in spread.index]
            sns.heatmap(spread, annot=True, fmt=".3f", cmap="rocket_r", vmin=0.0, vmax=spread_max,
                        linewidths=0.4, linecolor="white", cbar=False, ax=axes[1, column])
            axes[1, column].set_title(f"({chr(97 + len(sdrs) + column)}) SD across HATS, {_sdr(sdr)}",
                                      loc="left")
    for axis in axes.flat:
        axis.set_xlabel("Estimate delay τ (ms)")
        axis.set_ylabel("Source separation (deg)")
        axis.grid(False)
    fig.colorbar(ScalarMappable(norm=Normalize(-limit, limit), cmap="vlag"), ax=axes[0].tolist(),
                 shrink=0.82, label="ΔMBSTOI vs. UNPROC" + (" (mean)" if multi else ""))
    if multi:
        fig.colorbar(ScalarMappable(norm=Normalize(0.0, spread_max), cmap="rocket_r"),
                     ax=axes[1].tolist(), shrink=0.82, label="SD across HATS")
    gain = float(frame.maximum_gain_db.iloc[0])
    fig.suptitle(f"Benefit over the unprocessed scene, analytical σ, G = {gain:g} dB | {label}",
                 fontsize=11)
    return _save(fig, destination, formats)


def _gain_label(gain: float, direct_path: bool) -> str:
    return f"{gain:g}" if direct_path else f"only ({gain:g})"


def _gain_axis(frame: pd.DataFrame) -> list[tuple[float, bool]]:
    pairs = {(float(g), bool(d)) for g, d in zip(frame.maximum_gain_db, frame.direct_path)}
    return sorted(pairs, key=lambda item: (not item[1], item[0]))


def gain_figure(surface: pd.DataFrame, destination: Path, formats: Iterable[str]) -> list[Path]:
    """ΔMBSTOI vs. UNPROC against the gain ceiling G, one panel per leakage level.

    Mean over separations per HATS, then mean ± 1 SD across HATS.
    """
    frame = surface.copy()
    label = _hats_label(frame)
    frame["condition"] = [_gain_label(g, d) for g, d in zip(frame.maximum_gain_db, frame.direct_path)]
    order = [_gain_label(g, d) for g, d in _gain_axis(frame)]
    positions = {name: i for i, name in enumerate(order)}
    stats = _across_hats(frame, ["separator_sdr_db", "estimate_delay_ms", "condition"],
                         "mean_delta_vs_unprocessed")
    sdrs = _sdr_order(stats.separator_sdr_db.unique())
    delays = sorted(stats.estimate_delay_ms.unique())
    colors = _ordered(len(delays))
    fig, axes = plt.subplots(1, len(sdrs), figsize=(3.8 * len(sdrs) + 1.2, 3.6), sharey=True,
                             constrained_layout=True)
    axes = np.atleast_1d(axes)
    for index, (axis, sdr) in enumerate(zip(axes, sdrs)):
        part = stats.loc[stats.separator_sdr_db == sdr]
        for color, delay in zip(colors, delays):
            curve = part.loc[part.estimate_delay_ms == delay].copy()
            curve["x"] = curve.condition.map(positions)
            curve = curve.sort_values("x")
            _band(axis, curve.x.to_numpy(float), curve["mean"].to_numpy(float),
                  curve["std"].to_numpy(float), color, f"{delay:g}")
        axis.axhline(0.0, **ZERO_LINE)
        axis.set_xticks(range(len(order)), order)
        axis.set_xlabel("Gain ceiling G (dB)")
        axis.set_title(f"({chr(97 + index)}) Leakage: {_sdr(sdr)}", loc="left")
    axes[0].set_ylabel("ΔMBSTOI vs. UNPROC (mean over separations)")
    axes[-1].legend(title="Estimate delay (ms)", loc="center left", bbox_to_anchor=(1.02, 0.5))
    fig.suptitle(f"Benefit vs. gain ceiling, analytical σ | {label}", fontsize=11)
    return _save(fig, destination, formats)


def decomposition_figure(surface: pd.DataFrame, destination: Path, formats: Iterable[str],
                         sdr: float = 10.0) -> list[Path]:
    """MBSTOI loss from delay and from leakage vs. G at each delay (mean over separations and HATS)."""
    frame = surface.loc[(surface.separator_sdr_db == sdr) & (surface.estimate_delay_ms > 0)].copy()
    label = _hats_label(frame)
    frame["condition"] = [_gain_label(g, d) for g, d in zip(frame.maximum_gain_db, frame.direct_path)]
    order = [_gain_label(g, d) for g, d in _gain_axis(frame)]
    keys = ["estimate_delay_ms", "condition"]
    delay_loss = _across_hats(frame, keys, "mean_loss_delay")
    leak_loss = _across_hats(frame, keys, "mean_loss_leakage")
    delays = sorted(frame.estimate_delay_ms.unique())
    palette = sns.color_palette("colorblind", 2)
    fig, axes = plt.subplots(1, len(delays), figsize=(3.0 * len(delays) + 1.2, 3.4), sharey=True,
                             constrained_layout=True)
    axes = np.atleast_1d(axes)
    width = 0.38
    x = np.arange(len(order))
    for index, (axis, delay) in enumerate(zip(axes, delays)):
        for offset, color, stats, name in ((-width / 2, palette[0], delay_loss, "Delay"),
                                           (width / 2, palette[1], leak_loss, "Leakage")):
            part = stats.loc[stats.estimate_delay_ms == delay].set_index("condition").reindex(order)
            axis.bar(x + offset, part["mean"], width, yerr=part["std"], color=color, label=name,
                     error_kw={"elinewidth": 0.8, "capsize": 2})
        axis.set_xticks(x, order)
        axis.tick_params(axis="x", rotation=45)
        axis.set_title(f"({chr(97 + index)}) τ = {delay:g} ms", loc="left")
        axis.set_xlabel("Gain ceiling G (dB)")
    axes[0].set_ylabel("MBSTOI loss")
    axes[-1].legend(title="Loss source", loc="center left", bbox_to_anchor=(1.02, 0.5))
    fig.suptitle(f"Loss decomposition, analytical σ, leakage {_sdr(sdr)}, mean over separations"
                 f" | {label}", fontsize=11)
    return _save(fig, destination, formats)


def hats_figure(surface: pd.DataFrame, destination: Path, formats: Iterable[str]) -> list[Path]:
    """Ideal-separation benefit and refined best width per HATS/microphone (τ = 0)."""
    frame = _frozen(surface)
    frame = frame.loc[(frame.estimate_delay_ms == 0.0) & np.isinf(frame.separator_sdr_db)]
    present = list(frame.hrir_configuration.unique())
    hrirs = [h for h in HATS_ORDER if h in present] + sorted(set(present) - set(HATS_ORDER))
    separations = sorted(frame.source_separation_deg.unique())
    palette = sns.color_palette("colorblind", len(hrirs))
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.6), constrained_layout=True)
    width = 0.8 / len(hrirs)
    x = np.arange(len(separations))
    for index, hrir in enumerate(hrirs):
        part = frame.loc[frame.hrir_configuration == hrir].set_index("source_separation_deg").reindex(separations)
        offset = (index - (len(hrirs) - 1) / 2) * width
        axes[0].bar(x + offset, part.mean_delta_vs_unprocessed, width * 0.9, color=palette[index], label=hrir)
        axes[1].plot(x + offset, part.best_multiplier_refined, linestyle="none", marker="o",
                     markersize=6, color=palette[index])
    for axis in axes:
        axis.set_xticks(x, [f"{v:g}" for v in separations])
        axis.set_xlabel("Source separation (deg)")
    axes[0].set_ylabel("ΔMBSTOI vs. UNPROC")
    axes[0].set_title("(a) Benefit, ideal separation", loc="left")
    axes[1].axhline(1.0, **ZERO_LINE)
    axes[1].set_ylim(0.8, 1.2)
    axes[1].set_ylabel("Refined best σ / σ_analytical")
    axes[1].set_title("(b) Empirical MBSTOI optimum (reference)", loc="left")
    axes[1].legend(*axes[0].get_legend_handles_labels(), title="HATS:microphone", loc="center left",
                   bbox_to_anchor=(1.02, 0.5))
    fig.suptitle("HATS/microphone comparison at τ = 0", fontsize=11)
    return _save(fig, destination, formats)


def _between_hats_table(surface: pd.DataFrame) -> pd.DataFrame:
    keys = ["maximum_gain_db", "direct_path", "source_separation_deg", "estimate_delay_ms",
            "separator_sdr_db"]
    frame = surface.loc[:, ["hrir_configuration", *keys, "mean_mbstoi", "mean_delta_vs_unprocessed",
                            "mean_loss_delay", "mean_loss_leakage"]]
    table = frame.groupby(keys).agg(
        hats_count=("hrir_configuration", "nunique"),
        mbstoi_mean=("mean_mbstoi", "mean"), mbstoi_sd=("mean_mbstoi", "std"),
        delta_vs_unproc_mean=("mean_delta_vs_unprocessed", "mean"),
        delta_vs_unproc_sd=("mean_delta_vs_unprocessed", "std"),
        delta_vs_unproc_min=("mean_delta_vs_unprocessed", "min"),
        delta_vs_unproc_max=("mean_delta_vs_unprocessed", "max"),
        loss_delay_mean=("mean_loss_delay", "mean"), loss_delay_sd=("mean_loss_delay", "std"),
        loss_leakage_mean=("mean_loss_leakage", "mean"), loss_leakage_sd=("mean_loss_leakage", "std"),
    ).reset_index()
    return table


FROZEN_GAIN_DB = 10.0
LEGACY_COLUMNS = {"mean_gain_over_unprocessed": "mean_delta_vs_unprocessed",
                  "mean_l_delay": "mean_loss_delay", "mean_l_res": "mean_loss_leakage"}


def _normalise(frame: pd.DataFrame) -> pd.DataFrame:
    """Accept current outputs and legacy (lambda / alignment) outputs.

    Legacy rows are reduced to the direct-path reference; lambda = 1 maps to the
    frozen ceiling and lambda = inf to the reinforcement-only oracle. Other
    lambda values have no exact G equivalent and are dropped.
    """
    frame = frame.rename(columns=LEGACY_COLUMNS)
    if "reference_alignment" in frame:
        frame = frame.loc[frame.reference_alignment == "q0"].drop(columns="reference_alignment")
    if "maximum_gain_db" not in frame:
        scale = frame["reinforcement_scale"] if "reinforcement_scale" in frame else pd.Series(1.0, frame.index)
        frame = frame.loc[(scale == 1.0) | np.isinf(scale)].copy()
        frame["direct_path"] = ~np.isinf(scale.loc[frame.index])
        frame["maximum_gain_db"] = FROZEN_GAIN_DB
        frame = frame.drop(columns=["reinforcement_scale"], errors="ignore")
    frame["direct_path"] = frame["direct_path"].astype(bool)
    return frame


def _frozen(frame: pd.DataFrame) -> pd.DataFrame:
    """Direct path present at the frozen gain ceiling (the protocol condition)."""
    present = frame.loc[frame.direct_path]
    gain = FROZEN_GAIN_DB if (present.maximum_gain_db == FROZEN_GAIN_DB).any() else present.maximum_gain_db.min()
    return present.loc[present.maximum_gain_db == gain]


def build_robustness_report(sigma_run: Path | None, gain_run: Path | None, destination: Path,
                            formats: tuple[str, ...] = ("png", "pdf")) -> list[Path]:
    _style()
    destination.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    if sigma_run is not None:
        ranking = _read(sigma_run, "sigma_robustness_ranking.csv")
        surface = _read(sigma_run, "sigma_robustness_surface.csv")
        if ranking is not None and surface is not None:
            ranking, surface = _normalise(ranking), _normalise(surface)
            outputs += sigma_degradation_figure(ranking, destination / "fig_sigma_degradation", formats)
            outputs += benefit_heatmap_figure(surface, destination / "fig_benefit_heatmap", formats)
            path = destination / "table_sigma_between_hats.csv"
            atomic_csv(_between_hats_table(surface), path)
            outputs.append(path)
            if surface.hrir_configuration.nunique() > 1:
                outputs += hats_figure(surface, destination / "fig_hats_comparison", formats)
    if gain_run is not None:
        surface = _read(gain_run, "sigma_robustness_surface.csv")
        if surface is not None:
            surface = _normalise(surface)
            outputs += gain_figure(surface, destination / "fig_gain_benefit", formats)
            outputs += decomposition_figure(surface, destination / "fig_gain_decomposition", formats)
            path = destination / "table_gain_between_hats.csv"
            atomic_csv(_between_hats_table(surface), path)
            outputs.append(path)
    return outputs
