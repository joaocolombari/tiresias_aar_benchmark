"""Manuscript figure set for the JAES submission (single primary HATS).

The figures follow the visual identity of :mod:`aar_benchmark.figures` and the
notation frozen for the manuscript:

* every comparison is a signed difference ``Δmetric = metric(condition) -
  metric(reference)``; the references are ``UNPROC`` (no reinforcement),
  ``ORACLE0`` (ideal separation, no estimate delay) and, for the control path,
  instantaneous control;
* ``τ`` is the source-estimate delay; the control delay (head-tracking latency)
  is a different quantity and is always named as such;
* the horizontal geometry is the *angular source separation*.

Uncertainty bands are over speaker dyads: speech styles are averaged within a
dyad before any interval is computed. Inputs are the metric tables written by
the campaign stages; this module never recomputes a metric.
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
from matplotlib.colors import Normalize, TwoSlopeNorm  # noqa: E402

from .figures import _audiogram_order, _style  # noqa: E402
from .sigma_experiment import (  # noqa: E402
    ANALYTICAL_SIGMA_RATIO,
    analytical_angular_mean_delta_tir_db,
    analytical_circular_angular_mean_delta_tir_db,
    analytical_optimal_sigma_deg,
)

SEPARATION = "Angular source separation (deg)"
TAU = "Source-estimate delay τ (ms)"
SDR = "Leakage SDR (dB)"
ZERO_LINE = {"color": "0.35", "linewidth": 0.8, "linestyle": "--"}
# Fixed gain ceiling G (dB) of figs. 2, 5, 6, 7 and 8 (raised from 10 to 20 dB on
# 2026-12-08); build_paper_figures(frozen_gain_db=...) overrides it per call.
FROZEN_GAIN_DB = 20.0
# Shaded band of the line figures (João, 10/12): "sem" = ±1 standard error of the
# mean across dyads (default), "sd" = ±1 standard deviation across dyads.
# build_paper_figures(uncertainty=...) overrides it per call.
UNCERTAINTY = "sem"
_BAND_N: list[int] = []


def _band(std: np.ndarray, count: np.ndarray) -> np.ndarray:
    """Half-width of the shaded band from the per-point SD and dyad count."""
    std, count = np.asarray(std, dtype=float), np.asarray(count, dtype=float)
    if count.size:
        _BAND_N.append(int(np.nanmax(count)))
    half = std / np.sqrt(count) if UNCERTAINTY == "sem" else std
    return np.nan_to_num(half)


def _band_note() -> str:
    """Caption for the bands drawn since the last call, e.g. "±1 SEM across dyads (n = 6)"."""
    n = max(_BAND_N) if _BAND_N else 0
    _BAND_N.clear()
    return f"bands: ±1 {'SEM' if UNCERTAINTY == 'sem' else 'SD'} across dyads (n = {n})"
HASPI_PROFILE_NOTE = "Bisgaard audiogram profiles, no fitting"


# --------------------------------------------------------------------------- helpers
def _save(fig: plt.Figure, base: Path, formats: Iterable[str]) -> list[Path]:
    paths = []
    for extension in formats:
        path = base.with_suffix(f".{extension}")
        fig.savefig(path)
        paths.append(path)
    plt.close(fig)
    return paths


def _tau_tick(value: float) -> str:
    """τ in ms: integers as such, sample-defined values (e.g. 64 samples = 1.45 ms) to 0.01 ms."""
    value = float(value)
    return f"{value:g}" if np.isclose(value, round(value)) else f"{value:.2f}"


def _sdr_label(value: float) -> str:
    return "∞" if math.isinf(float(value)) else f"{float(value):g}"


def _sdr_order(values) -> list[float]:
    return sorted({float(v) for v in values}, key=lambda v: (not math.isinf(v), -v))


def _dyad_average(frame: pd.DataFrame, keys: list[str], metrics: list[str]) -> pd.DataFrame:
    """Average speech styles within a speaker dyad (pair ids are ``<style>_<dyad>``)."""
    frame = frame.copy()
    frame["dyad"] = frame["pair_id"].astype(str).str.rsplit("_", n=1).str[-1]
    return frame.groupby(["dyad", *keys], as_index=False, dropna=False)[metrics].mean()


def _primary(frame: pd.DataFrame, hrir: str | None) -> pd.DataFrame:
    if "hrir_configuration" not in frame or hrir is None:
        return frame
    subset = frame.loc[frame["hrir_configuration"] == hrir]
    if subset.empty:
        raise ValueError(f"no rows for HRIR configuration {hrir}")
    return subset


def _is_direct(frame: pd.DataFrame) -> pd.Series:
    return frame["direct_path"].astype(str).str.lower().isin(["true", "1", "1.0"])


def _frozen_protocol(frame: pd.DataFrame) -> pd.DataFrame:
    """Direct path present at the frozen gain ceiling (accepts legacy lambda runs)."""
    if "maximum_gain_db" in frame:
        direct = _is_direct(frame)
        subset = frame.loc[np.isclose(frame["maximum_gain_db"], FROZEN_GAIN_DB) & direct]
        if subset.empty:
            available = sorted(frame.loc[direct, "maximum_gain_db"].unique())
            raise ValueError(f"no rows at the frozen gain G = {FROZEN_GAIN_DB:g} dB "
                             f"(available: {available}); pass frozen_gain_db")
        return subset
    if "reinforcement_scale" in frame:
        return frame.loc[frame["reinforcement_scale"] == 1.0]
    return frame


def _closest(values: Iterable[float], wanted: Iterable[float]) -> list[float]:
    available = np.array(sorted({float(v) for v in values}))
    chosen = []
    for value in wanted:
        candidate = float(available[np.argmin(np.abs(available - float(value)))])
        if candidate not in chosen:
            chosen.append(candidate)
    return chosen


def _line_with_band(axis, frame: pd.DataFrame, x: str, y: str, hue: str, order: list,
                    palette: dict, x_positions: dict | None = None, label_fn=str) -> None:
    for level in order:
        part = frame.loc[frame[hue] == level]
        stats = part.groupby(x)[y].agg(["mean", "std", "count"]).reset_index()
        xs = stats[x].map(x_positions) if x_positions else stats[x]
        order_index = np.argsort(np.asarray(xs, dtype=float))
        xs = np.asarray(xs, dtype=float)[order_index]
        mean = stats["mean"].to_numpy(float)[order_index]
        spread = _band(stats["std"].to_numpy(float)[order_index], stats["count"].to_numpy(float)[order_index])
        axis.fill_between(xs, mean - spread, mean + spread, color=palette[level], alpha=0.18, linewidth=0)
        axis.plot(xs, mean, marker="o", color=palette[level], label=label_fn(level))


def _heatmap(axis, pivot: pd.DataFrame, cmap: str, norm, fmt: str = ".3f") -> None:
    """Continuous colour map over the (categorical) grid: values at the grid points,
    Gouraud-interpolated between them; no cell lines and no numbers (João, 09/12).
    Rows run top to bottom as in a table; ``fmt`` is kept for call compatibility."""
    values = np.ma.masked_invalid(pivot.to_numpy(dtype=float))
    rows, columns = values.shape
    xs, ys = np.arange(columns, dtype=float), np.arange(rows, dtype=float)
    if columns > 1 and rows > 1:
        axis.pcolormesh(xs, ys, values, cmap=cmap, norm=norm, shading="gouraud")
    else:
        axis.pcolormesh(np.arange(columns + 1) - 0.5, np.arange(rows + 1) - 0.5, values,
                        cmap=cmap, norm=norm, shading="flat")
    axis.set_xticks(xs, [str(v) for v in pivot.columns])
    axis.set_yticks(ys, [str(v) for v in pivot.index])
    pad = 0.0 if columns > 1 else 0.5
    axis.set_xlim(-pad, columns - 1 + pad)
    pad = 0.0 if rows > 1 else 0.5
    axis.set_ylim(rows - 1 + pad, -pad)
    axis.grid(False)
    axis.tick_params(axis="y", rotation=0)


def _signed_norm(values: np.ndarray) -> TwoSlopeNorm:
    limit = max(float(np.nanmax(np.abs(values))), 1e-6)
    return TwoSlopeNorm(vmin=-limit, vcenter=0.0, vmax=limit)


def _negative_norm(values: np.ndarray) -> Normalize:
    low = min(float(np.nanmin(values)), -1e-6)
    return Normalize(vmin=low, vmax=0.0)


# --------------------------------------------------------------------------- Fig. 1
def fig_sigma_envelope(envelope: pd.DataFrame, separations: Iterable[float]) -> plt.Figure:
    chosen = _closest(envelope["source_separation_deg"], separations)
    sigma_values = sorted(envelope["sigma_deg"].unique())
    norm = Normalize(vmin=min(sigma_values), vmax=max(sigma_values))
    cmap = plt.get_cmap("viridis")
    fig, axes = plt.subplots(1, len(chosen), figsize=(3.7 * len(chosen) + 0.9, 3.3), sharey=True,
                             constrained_layout=True)
    axes = np.atleast_1d(axes)
    # y range from the data (+-G for a gain ceiling G): +-10.5 dB clipped the G = 20 dB curves.
    limit = float(np.ceil(np.nanmax(np.abs(envelope["delta_tir_db"])))) + 0.5
    for index, (axis, separation) in enumerate(zip(axes, chosen)):
        subset = envelope.loc[np.isclose(envelope["source_separation_deg"], separation)]
        for sigma, curve in subset.groupby("sigma_deg", sort=True):
            ordered = curve.sort_values("head_yaw_deg")
            axis.plot(ordered["head_yaw_deg"], ordered["delta_tir_db"], color=cmap(norm(float(sigma))),
                      linewidth=1.0, alpha=0.9)
        # Labels on the inner side of each source line when it sits at the +-90 deg edge.
        inner = separation / 2 >= 85.0
        for azimuth, color, name, ha, dx in ((-separation / 2, "#0072B2", "Target",
                                              "left" if inner else "right", 4 if inner else -4),
                                             (separation / 2, "#D55E00", "Interferer",
                                              "right" if inner else "left", -4 if inner else 4)):
            axis.axvline(azimuth, color=color, linewidth=1.0, linestyle="--")
            axis.annotate(name, xy=(azimuth, 1.0), xycoords=("data", "axes fraction"), xytext=(dx, -3),
                          textcoords="offset points", ha=ha, va="top", color=color, fontsize=8)
        axis.axhline(0.0, **ZERO_LINE)
        axis.set_title(f"({chr(97 + index)}) {separation:g} deg", loc="left")
        axis.set_xlim(-90.0, 90.0)
        axis.set_xticks([-90, -60, -30, 0, 30, 60, 90])
        axis.set_ylim(-limit, limit)
        axis.set_xlabel("Head orientation (deg)")
    axes[0].set_ylabel("ΔTIR vs. UNPROC (dB)")
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.tolist(), shrink=0.85, pad=0.02,
                 label="σ (deg)")
    fig.suptitle("Attention-width operating envelope across head orientation", fontsize=11)
    return fig


# --------------------------------------------------------------------------- Fig. 2
def _absolute_grid(frame: pd.DataFrame) -> pd.DataFrame:
    """Rows on the absolute sigma grid (widths present at every separation)."""
    frame = frame.assign(sigma_key=frame["sigma_deg"].round(6))
    per_separation = frame.groupby("source_separation_deg")["sigma_key"].apply(set)
    common = set.intersection(*per_separation) if len(per_separation) else set()
    return frame.loc[frame["sigma_key"].isin(common)]


def fig_sigma_policy_delay(sigma_pairs: pd.DataFrame, delays_ms: Iterable[float]) -> plt.Figure:
    """ΔMBSTOI vs. UNPROC over sigma x separation, one panel per estimate delay
    (circles: MBSTOI-best width; dashed: analytical width). The former width-policy
    panel (a) was dropped as redundant with the maps (João, 09/12)."""
    frame = _frozen_protocol(sigma_pairs)
    frame = frame.loc[np.isinf(frame["separator_sdr_db"])].copy()
    frame["delta"] = frame["angular_mean_mbstoi"] - frame["angular_mean_mbstoi_unprocessed"]
    frame = _absolute_grid(frame)
    delays = _closest(frame["estimate_delay_ms"], delays_ms)
    means = frame.groupby(["estimate_delay_ms", "sigma_key", "source_separation_deg"])["delta"].mean()
    separations = sorted(frame["source_separation_deg"].unique())
    values = means.loc[means.index.get_level_values(0).isin(delays)]
    norm = Normalize(vmin=float(values.min()), vmax=float(values.max()))
    fig, axes = plt.subplots(1, len(delays), figsize=(4.8 * len(delays) + 1.0, 5.4),
                             constrained_layout=True, squeeze=False)
    axes = axes[0]
    winners = {}
    sigma_range = (float(frame["sigma_key"].min()), float(frame["sigma_key"].max()))
    for column, delay in enumerate(delays):
        pivot = means.loc[delay].unstack("source_separation_deg").sort_index()
        sigmas, seps = pivot.index.to_numpy(float), pivot.columns.to_numpy(float)
        axis = axes[column]
        # Continuous map (values at the grid points, Gouraud-interpolated), no cell lines.
        axis.pcolormesh(seps, sigmas, np.ma.masked_invalid(pivot.to_numpy(float)), cmap="mako",
                        norm=norm, shading="gouraud")
        best = sigmas[np.nanargmax(pivot.to_numpy(), axis=0)]
        axis.plot(seps, best, "o", markersize=5, markerfacecolor="none", markeredgecolor="white",
                  markeredgewidth=1.3, zorder=5)
        axis.plot(seps, [analytical_optimal_sigma_deg(float(v)) for v in seps], "--", color="white",
                  linewidth=1.0, alpha=0.8, zorder=4)
        winners[delay] = [float(v) for v in best]
        axis.set_ylim(*sigma_range)
        axis.set_title(f"({chr(97 + column)}) τ = {_tau_tick(delay)} ms", loc="left")
        axis.set_xlabel(SEPARATION)
        axis.set_ylabel("σ (deg)" if column == 0 else "")
        axis.tick_params(axis="y", rotation=0)
        axis.grid(False)
    fig.colorbar(ScalarMappable(norm=norm, cmap="mako"), ax=axes.tolist(), shrink=0.85,
                 label="Angular-mean ΔMBSTOI vs. UNPROC (mean over dyads)")
    axes[0].annotate("circles: MBSTOI-best σ; dashed: analytical σ", (0.02, 0.98), xycoords="axes fraction",
                     va="top", fontsize=7.5, color="white")
    fig.suptitle("Attention width: controller optimum and predicted intelligibility under estimate delay "
                 f"(G = {FROZEN_GAIN_DB:g} dB)", fontsize=11)
    return fig


def fig_analytical_width_curves() -> plt.Figure:
    """Supplementary: closed-form ΔTIR against σ/Δ (former Fig. 3a).

    Styled as the paper figures (João, 09/12): viridis by separation as figs. 3-5,
    frameless legend outside the curves, labelled analytical optimum, suptitle.
    """
    ratios = np.linspace(0.05, 0.8, 500)
    separations = ("10–120", 140.0, 160.0, 180.0)
    palette = sns.color_palette("viridis", len(separations))
    fig, axis = plt.subplots(figsize=(7.6, 4.2), constrained_layout=True)
    axis.plot(ratios, analytical_angular_mean_delta_tir_db(ratios), color=palette[0], linewidth=2.2,
              label="10–120 deg")
    for color, separation in zip(palette[1:], separations[1:]):
        values = analytical_circular_angular_mean_delta_tir_db(ratios * separation, separation)
        optimum = analytical_optimal_sigma_deg(separation) / separation
        axis.plot(ratios, values, color=color, linewidth=1.8, label=f"{separation:g} deg")
        axis.scatter([optimum], [analytical_circular_angular_mean_delta_tir_db(optimum * separation, separation)],
                     color=color, s=36, zorder=5, edgecolor="white", linewidth=0.8)
    axis.axvline(ANALYTICAL_SIGMA_RATIO, **ZERO_LINE)
    axis.annotate(f"σ/Δ = {ANALYTICAL_SIGMA_RATIO:.2f} (analytical optimum, Δ ≤ 120 deg)",
                  xy=(ANALYTICAL_SIGMA_RATIO, 0.04), xycoords=("data", "axes fraction"),
                  xytext=(6, 0), textcoords="offset points", fontsize=8, color="0.3", va="bottom")
    axis.set_xlabel("Normalized width σ/Δ")
    axis.set_ylabel("Angular-mean ΔTIR vs. UNPROC (dB)")
    axis.set_xlim(0.05, 0.8)
    axis.legend(title=SEPARATION, fontsize=8, title_fontsize=8, frameon=False,
                loc="upper left", bbox_to_anchor=(1.01, 1.0))
    axis.set_title("(a) Closed-form angular-mean ΔTIR; dots: optimum per separation", loc="left",
                   fontsize=9.5)
    fig.suptitle("Analytical controller optimum (attention width)", fontsize=11)
    return fig


# --------------------------------------------------------------------------- Figs. 4 and 6
def _degree_of_freedom_figure(lines: pd.DataFrame, grid: pd.DataFrame, x: str, x_label: str,
                              highlighted: list[float], x_order: list[float], x_tick, title: str,
                              metric_name: str = "MBSTOI") -> plt.Figure:
    """(a) Δ vs. UNPROC at selected separations, (b) Δ vs. ORACLE0 over all separations."""
    positions = {value: index for index, value in enumerate(x_order)}
    palette = dict(zip(highlighted, sns.color_palette("viridis", len(highlighted))))
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.2), constrained_layout=True,
                             gridspec_kw={"width_ratios": [1.0, 1.25]})
    subset = lines.loc[lines["source_separation_deg"].isin(highlighted)]
    _line_with_band(axes[0], subset, x, "delta_vs_unprocessed", "source_separation_deg", highlighted,
                    palette, positions, lambda v: f"{v:g} deg")
    axes[0].axhline(0.0, **ZERO_LINE)
    axes[0].set_xticks(range(len(x_order)), [x_tick(v) for v in x_order])
    axes[0].set_xlabel(x_label)
    axes[0].set_ylabel(f"Δ{metric_name} vs. UNPROC")
    axes[0].set_title("(a) Benefit over the unprocessed scene", loc="left")
    axes[0].legend(title=SEPARATION, fontsize=8)
    pivot = grid.groupby(["source_separation_deg", x])["delta_vs_oracle0"].mean().unstack(x)
    pivot = pivot.reindex(columns=x_order)
    pivot.index = [f"{v:g}" for v in pivot.index]
    pivot.columns = [x_tick(v) for v in pivot.columns]
    norm = _negative_norm(pivot.to_numpy())
    _heatmap(axes[1], pivot, "rocket", norm)
    fig.colorbar(ScalarMappable(norm=norm, cmap="rocket"), ax=axes[1], shrink=0.85,
                 label=f"Δ{metric_name} vs. ORACLE0 (mean over dyads)")
    axes[1].set_xlabel(x_label)
    axes[1].set_ylabel(SEPARATION)
    axes[1].set_title("(b) Distance from ORACLE0", loc="left")
    fig.suptitle(f"{title}\n{_band_note()}", fontsize=11)
    return fig


def fig_separator_sdr(pairs: pd.DataFrame, highlighted: Iterable[float]) -> plt.Figure:
    frame = pairs.assign(delta_vs_unprocessed=pairs["mbstoi_gain_over_unprocessed"],
                         delta_vs_oracle0=-pairs["mbstoi_loss_vs_ideal_separator"])
    dyads = _dyad_average(frame, ["source_separation_deg", "separator_sdr_db"],
                          ["delta_vs_unprocessed", "delta_vs_oracle0"])
    chosen = _closest(dyads["source_separation_deg"], highlighted)
    order = _sdr_order(dyads["separator_sdr_db"])
    return _degree_of_freedom_figure(dyads, dyads, "separator_sdr_db", SDR, chosen, order,
                                     _sdr_label, "Separator leakage tolerance (τ = 0, ∞ dB = ORACLE0)")


# SDR grid (dB) of the separator-SDR stage (pilot_001) that Fig. 4 was first drawn
# with; the surface-based Fig. 4 keeps this x axis so campaigns stay comparable.
FIG4_SDR_GRID_DB = (0.0, 2.5, 5.0, 7.5, 10.0, 20.0, 30.0, 40.0, math.inf)


def fig_separator_sdr_from_surface(surface_pairs: pd.DataFrame, highlighted: Iterable[float],
                                   sdr_grid_db: Iterable[float] = FIG4_SDR_GRID_DB) -> plt.Figure:
    """Fig. 4 from the impairment surface: its tau = 0 column at the analytical sigma and
    the frozen gain G (the same cells as Fig. 5), restricted to the Fig. 4 SDR grid,
    instead of a separate separator-SDR stage."""
    frame = _surface_deltas(surface_pairs)
    grid = np.array([float(v) for v in sdr_grid_db])
    values = frame["separator_sdr_db"].to_numpy(float)
    on_grid = np.isin(values, grid[np.isinf(grid)]) | np.isclose(
        values[:, None], grid[np.isfinite(grid)][None, :]).any(axis=1)
    frame = frame.loc[(frame["estimate_delay_ms"] == 0.0) & on_grid]
    dyads = _dyad_average(frame, ["source_separation_deg", "separator_sdr_db"],
                          ["delta_vs_unprocessed", "delta_vs_oracle0"])
    chosen = _closest(dyads["source_separation_deg"], highlighted)
    order = _sdr_order(dyads["separator_sdr_db"])
    return _degree_of_freedom_figure(dyads, dyads, "separator_sdr_db", SDR, chosen, order, _sdr_label,
                                     "Separator leakage tolerance (τ = 0, ∞ dB = ORACLE0, analytical σ, "
                                     f"G = {FROZEN_GAIN_DB:g} dB)")


def _surface_has_sdr_grid(surface_pairs: pd.DataFrame) -> bool:
    at_zero = surface_pairs.loc[surface_pairs["estimate_delay_ms"] == 0.0, "separator_sdr_db"]
    return at_zero.nunique() > 1


def _has_sigma_star(frame: pd.DataFrame) -> bool:
    return "sigma_policy" in frame and (frame["sigma_policy"] == "sigma_star").any()


def _surface_deltas(surface_pairs: pd.DataFrame, policy: str = "analytical") -> pd.DataFrame:
    """Deltas at one width policy: the analytical sigma or sigma*(separation, tau)."""
    frame = _frozen_protocol(surface_pairs)
    policies = frame["sigma_policy"].fillna("grid") if "sigma_policy" in frame else pd.Series(
        "grid", index=frame.index)
    if policy == "sigma_star":
        frame = frame.loc[policies == "sigma_star"].copy()
    else:
        frame = frame.loc[(policies == "grid") & np.isclose(frame["sigma_multiplier"], 1.0)].copy()
    frame["delta_vs_unprocessed"] = frame["angular_mean_mbstoi"] - frame["angular_mean_mbstoi_unprocessed"]
    oracle0 = frame.loc[(frame["estimate_delay_ms"] == 0.0) & np.isinf(frame["separator_sdr_db"]),
                        ["pair_id", "source_separation_deg", "angular_mean_mbstoi"]].rename(
        columns={"angular_mean_mbstoi": "oracle0_mbstoi"})
    frame = frame.merge(oracle0, on=["pair_id", "source_separation_deg"], how="left", validate="many_to_one")
    frame["delta_vs_oracle0"] = frame["angular_mean_mbstoi"] - frame["oracle0_mbstoi"]
    return frame


def fig_estimate_delay(surface_pairs: pd.DataFrame, highlighted: Iterable[float]) -> plt.Figure:
    frame = _surface_deltas(surface_pairs)
    frame = frame.loc[np.isinf(frame["separator_sdr_db"])]
    chosen = _closest(frame["source_separation_deg"], highlighted)
    order = sorted(frame["estimate_delay_ms"].unique())
    return _degree_of_freedom_figure(frame, frame, "estimate_delay_ms", TAU, chosen, order,
                                     _tau_tick,
                                     "Source-estimate delay tolerance (ideal separation, τ = 0 = ORACLE0, "
                                     f"analytical σ, G = {FROZEN_GAIN_DB:g} dB)")


# --------------------------------------------------------------------------- Fig. 5
def _sigma_star_tick(delay: float, separation: float, selection: pd.DataFrame | None) -> str:
    if selection is None:
        return _tau_tick(delay)
    row = selection.loc[np.isclose(selection["source_separation_deg"], separation)
                        & np.isclose(selection["estimate_delay_ms"], delay)]
    if row.empty:
        return _tau_tick(delay)
    if bool(row["no_reinforcement"].iloc[0]):
        return f"{_tau_tick(delay)}\nnone"
    return f"{_tau_tick(delay)}\n{float(row['sigma_star_deg'].iloc[0]):g}°"


def fig_impairment_surface(surface_pairs: pd.DataFrame, highlighted: Iterable[float],
                           sigma_star: pd.DataFrame | None = None) -> plt.Figure:
    """Fig. 5 at sigma*(separation, tau) when the run carries that policy.

    ``sigma_star`` is the selection table (``sigma_star_selection.csv``); each
    tau column is labelled with its sigma*, or "none" when sigma* is the grid
    minimum (no meaningful reinforcement). If the selection dyads are the
    evaluation dyads, the title states it as a limitation.
    """
    star = _has_sigma_star(surface_pairs)
    frame = _surface_deltas(surface_pairs, "sigma_star" if star else "analytical")
    chosen = _closest(frame["source_separation_deg"], highlighted)
    delays = sorted(frame["estimate_delay_ms"].unique())
    sdrs = _sdr_order(frame["separator_sdr_db"])
    means = frame.groupby(["source_separation_deg", "separator_sdr_db", "estimate_delay_ms"])[
        ["delta_vs_unprocessed", "delta_vs_oracle0"]].mean()
    top_norm = _signed_norm(means["delta_vs_unprocessed"].to_numpy())
    bottom_norm = _negative_norm(means["delta_vs_oracle0"].to_numpy())
    # No shared x axis: with sigma* every separation has its own tick labels.
    fig, axes = plt.subplots(2, len(chosen), figsize=(3.7 * len(chosen) + 1.0, 6.8), squeeze=False,
                             sharey=True, constrained_layout=True)
    for column, separation in enumerate(chosen):
        part = means.loc[separation]
        for row, (metric, cmap, norm) in enumerate((("delta_vs_unprocessed", "vlag", top_norm),
                                                   ("delta_vs_oracle0", "rocket", bottom_norm))):
            pivot = part[metric].unstack("estimate_delay_ms").reindex(index=sdrs, columns=delays)
            pivot.index = [_sdr_label(v) for v in pivot.index]
            pivot.columns = [_sigma_star_tick(v, separation, sigma_star if star else None)
                             for v in pivot.columns]
            _heatmap(axes[row, column], pivot, cmap, norm)
            reference = "UNPROC" if row == 0 else "ORACLE0"
            axes[row, column].set_title(f"({chr(97 + row * len(chosen) + column)}) {separation:g} deg, "
                                        f"vs. {reference}", loc="left")
            axes[row, column].set_xlabel(TAU if row == 1 else "")
            axes[row, column].set_ylabel(SDR if column == 0 else "")
    fig.colorbar(ScalarMappable(norm=top_norm, cmap="vlag"), ax=axes[0].tolist(), shrink=0.85,
                 label="ΔMBSTOI vs. UNPROC")
    fig.colorbar(ScalarMappable(norm=bottom_norm, cmap="rocket"), ax=axes[1].tolist(), shrink=0.85,
                 label="ΔMBSTOI vs. ORACLE0")
    if star:
        policy = "σ*(separation, τ) from the Fig. 2 grid; tick: τ (ms) and σ*"
        if sigma_star is not None and "selection_pair_ids" in sigma_star:
            selected = set(";".join(sigma_star["selection_pair_ids"].astype(str)).split(";"))
            evaluated = set(frame["pair_id"].astype(str))
            policy += ("; LIMITATION: σ* selected and evaluated on the same dyads"
                       if selected & evaluated else "; σ* selected on validation, evaluated on test dyads")
    else:
        policy = "analytical σ"
    fig.suptitle(f"Joint source-estimate delay and leakage ({policy}, G = {FROZEN_GAIN_DB:g} dB, "
                 "mean over dyads)", fontsize=10)
    return fig


# --------------------------------------------------------------------------- Fig. 7 (HASPI)
HASPI_VARIANTS = (
    ("haspi_gain_over_unprocessed_mean", "raw: HASPI(y) − HASPI(u)"),
    ("haspi_levelmatched_gain_over_unprocessed_mean", "A: HASPI(k·y) − HASPI(u)"),
    ("haspi_gain_over_amplified_unprocessed_mean", "B: HASPI(y) − HASPI(u/k)"),
)


# Distance from ORACLE0 of each variant: the variant's own gain of the output minus the
# same gain of the ideal separator (raw: HASPI(y) - HASPI(y_ideal)).
HASPI_ORACLE_DISTANCE = {
    "haspi_gain_over_unprocessed_mean": ("haspi_gain_over_unprocessed_mean",
                                         "ideal_haspi_gain_over_unprocessed_mean"),
    "haspi_levelmatched_gain_over_unprocessed_mean": ("haspi_levelmatched_gain_over_unprocessed_mean",
                                                      "ideal_haspi_levelmatched_gain_over_unprocessed_mean"),
    "haspi_gain_over_amplified_unprocessed_mean": ("haspi_gain_over_amplified_unprocessed_mean",
                                                   "ideal_haspi_gain_over_amplified_unprocessed_mean"),
}


def fig_haspi_degree_of_freedom(pairs: pd.DataFrame, x: str, x_label: str, x_order: list[float],
                                x_tick, title: str) -> plt.Figure:
    """ΔHASPI against one separator degree of freedom, one curve per Bisgaard profile.

    Top row: ΔHASPI vs UNPROC for each computed level-control variant (raw; A, output
    scaled to the unprocessed pooled level; B, unprocessed scaled to the output level).
    Bottom row (João, 09/12): the same variant's distance from ORACLE0, i.e. its gain
    for the output minus its gain for the ideal separator (raw: HASPI(y) - HASPI(y_0)).
    Values averaged over the evaluated separations (the largest between-separation SD
    is reported).
    """
    # Variants not computed (e.g. A when haspi_requirements.level_variants omits it) are NaN.
    variants = [(column, label) for column, label in HASPI_VARIANTS
                if column in pairs and pairs[column].notna().any()]
    columns = [column for column, _ in variants]
    if "ideal_haspi_gain_over_unprocessed_mean" not in pairs:
        pairs = pairs.assign(ideal_haspi_gain_over_unprocessed_mean=(
            pairs["haspi_gain_over_unprocessed_mean"] + pairs["haspi_loss_vs_ideal_mean"]))
    oracle = {column: f"oracle__{column}" for column in columns}
    frame = pairs.assign(**{oracle[c]: pairs[HASPI_ORACLE_DISTANCE[c][0]] - pairs[HASPI_ORACLE_DISTANCE[c][1]]
                            for c in columns})
    extra = ["output_level_gain_db"] if "output_level_gain_db" in frame else []
    shown = [*columns, *oracle.values()]
    metrics = [*shown, *extra]
    dyads = _dyad_average(frame, ["audiogram", "source_separation_deg", x], metrics)
    between = dyads.groupby(["audiogram", x, "source_separation_deg"])[shown].mean(
    ).groupby(["audiogram", x]).std()
    over_separation = dyads.groupby(["dyad", "audiogram", x], as_index=False)[metrics].mean()
    profiles = _audiogram_order(over_separation)
    palette = dict(zip(profiles, sns.color_palette("colorblind", len(profiles))))
    positions = {value: index for index, value in enumerate(x_order)}
    count = len(variants)
    fig, axes = plt.subplots(2, count, figsize=(4.6 * count + 0.6, 7.6), constrained_layout=True,
                             sharex=True, squeeze=False)
    for index, (column, label) in enumerate(variants):
        for row, (value, prefix, short) in enumerate(((column, "vs. UNPROC", label),
                                                      (oracle[column], "vs. ORACLE0", label.split(":")[0]))):
            axis = axes[row, index]
            _line_with_band(axis, over_separation, x, value, "audiogram", profiles, palette, positions)
            axis.axhline(0.0, **ZERO_LINE)
            axis.set_xticks(range(len(x_order)), [x_tick(v) for v in x_order])
            letter = chr(97 + row * count + index)
            axis.set_title(f"({letter}) {short}" if row == 0 else f"({letter}) {short}: distance from ORACLE0",
                           loc="left", fontsize=9.5)
            if index > 0:
                axis.sharey(axes[row, 0])
            if row == 1:
                axis.set_xlabel(x_label)
    axes[0, 0].set_ylabel("ΔHASPI vs. UNPROC")
    axes[1, 0].set_ylabel("ΔHASPI vs. ORACLE0")
    axes[0, 0].legend(title=HASPI_PROFILE_NOTE, fontsize=7.5, title_fontsize=7.5, ncol=2)
    worst = float(np.nanmax(between.to_numpy()))
    level = ""
    if extra:
        gains = over_separation["output_level_gain_db"]
        level = f"\noutput level change −20log10 k: {gains.min():+.1f} to {gains.max():+.1f} dB"
    fig.suptitle(f"{title} | G = {FROZEN_GAIN_DB:g} dB | mean over angular separations "
                 f"(max SD across separations {worst:.3f}){level}\n{_band_note()}", fontsize=10)
    return fig


# --------------------------------------------------------------------------- Figs. 8 and 9
def fig_control_delay(pairs: pd.DataFrame, value: pd.Series, metric_name: str,
                      extra_keys: list[str] | None = None, note: str = "",
                      cmap: str = "vlag") -> plt.Figure:
    frame = pairs.assign(delta=value)
    keys = ["source_separation_deg", "angular_velocity_deg_s", "control_delay_ms", *(extra_keys or [])]
    dyads = _dyad_average(frame, keys, ["delta"])
    if extra_keys:
        dyads = dyads.groupby(["dyad", *keys[:3]], as_index=False)["delta"].mean()
    velocities = sorted(dyads["angular_velocity_deg_s"].unique())
    means = dyads.groupby(["angular_velocity_deg_s", "source_separation_deg", "control_delay_ms"])["delta"].mean()
    if cmap == "vlag":
        norm = _signed_norm(means.to_numpy())
    else:  # sequential map shared with the ORACLE0 heatmaps (Fig. 4b)
        norm = Normalize(vmin=min(float(means.min()), -1e-6), vmax=max(float(means.max()), 0.0))
    fig, axes = plt.subplots(1, len(velocities), figsize=(3.6 * len(velocities) + 0.8, 4.2), sharey=True,
                             constrained_layout=True)
    axes = np.atleast_1d(axes)
    for index, (axis, velocity) in enumerate(zip(axes, velocities)):
        pivot = means.loc[velocity].unstack("control_delay_ms")
        pivot.index = [f"{v:g}" for v in pivot.index]
        pivot.columns = [f"{v:g}" for v in pivot.columns]
        _heatmap(axis, pivot, cmap, norm, fmt=".4f" if cmap != "vlag" else ".3f")
        axis.set_title(f"({chr(97 + index)}) {velocity:g} deg/s", loc="left")
        axis.set_xlabel("Control delay (ms)")
        axis.set_ylabel(SEPARATION if index == 0 else "")
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.tolist(), shrink=0.82,
                 label=f"Δ{metric_name} vs. instantaneous control")
    fig.suptitle(f"Head-tracking (control-path) delay tolerance{note}", fontsize=11)
    return fig


# --------------------------------------------------------------------------- Gain ceiling
def _haspi_gain_rows(haspi_gain: pd.DataFrame, value: str) -> pd.DataFrame:
    """Dyad x profile x leakage x tau means of one HASPI column at the frozen G."""
    frame = _frozen_protocol(haspi_gain)
    per_separation = _dyad_average(frame, ["audiogram", "separator_sdr_db", "estimate_delay_ms",
                                           "source_separation_deg"], [value])
    return per_separation.groupby(["dyad", "audiogram", "separator_sdr_db", "estimate_delay_ms"],
                                  as_index=False)[value].mean()


def _haspi_gain_panels(axes, haspi_gain: pd.DataFrame, sdrs: list[float], delays: list[float],
                       series: list[tuple[str, str, str]], first_letter: int) -> None:
    """One panel per leakage SDR, ΔHASPI vs tau, one colour per profile, one style per variant."""
    profiles = _audiogram_order(haspi_gain)
    palette = dict(zip(profiles, sns.color_palette("colorblind", len(profiles))))
    data = {column: _haspi_gain_rows(haspi_gain, column) for column, _, _ in series}
    for index, (axis, sdr) in enumerate(zip(axes, sdrs)):
        for column, style, variant in series:
            part = data[column]
            part = part.loc[np.isclose(part["separator_sdr_db"], sdr) |
                            (np.isinf(part["separator_sdr_db"]) & math.isinf(sdr))]
            for profile in profiles:
                stats = part.loc[part["audiogram"] == profile].groupby("estimate_delay_ms")[column].agg(
                    ["mean", "std", "count"]).sort_index()
                xs, mean = stats.index.to_numpy(float), stats["mean"].to_numpy(float)
                spread = _band(stats["std"].to_numpy(float), stats["count"].to_numpy(float))
                axis.fill_between(xs, mean - spread, mean + spread, color=palette[profile], alpha=0.08,
                                  linewidth=0)
                axis.plot(xs, mean, style, marker="o", markersize=3, linewidth=1.5, color=palette[profile],
                          label=f"{profile}, {variant}")
        axis.axhline(0.0, **ZERO_LINE)
        axis.set_xticks(delays, [_tau_tick(v) for v in delays])
        if len(delays) > 1 and np.min(np.diff(delays)) < 0.06 * (max(delays) - min(delays)):
            axis.tick_params(axis="x", labelrotation=90)  # dense sample-defined τ grid
        axis.set_xlabel(TAU)
        axis.set_title(f"({chr(97 + first_letter + index)}) HASPI, leakage SDR {_sdr_label(sdr)} dB",
                       loc="left")
    axes[0].set_ylabel("ΔHASPI")
    axes[0].legend(fontsize=6.5, ncol=2, loc="lower left", title=HASPI_PROFILE_NOTE, title_fontsize=6.5)


def fig_haspi_gain_ceiling_levelmatched(haspi_gain: pd.DataFrame) -> plt.Figure:
    """Supplementary to Fig. 8: level-matched variant A per profile at the frozen G."""
    sdrs = _sdr_order(haspi_gain["separator_sdr_db"])
    delays = sorted(haspi_gain["estimate_delay_ms"].unique())
    fig, axes = plt.subplots(1, len(sdrs), figsize=(4.1 * len(sdrs) + 0.4, 4.0), sharey=True,
                             constrained_layout=True, squeeze=False)
    _haspi_gain_panels(axes[0], haspi_gain, sdrs, delays,
                       [("haspi_levelmatched_gain_over_unprocessed_mean", "-", "A")], 0)
    fig.suptitle(f"HASPI level-matched (A: HASPI(k·y) − HASPI(u)) against τ, G = {FROZEN_GAIN_DB:g} dB, "
                 f"head toward the target\n{_band_note()}", fontsize=10)
    return fig


def fig_gain_ceiling(gain_pairs: pd.DataFrame, haspi_gain: pd.DataFrame | None = None) -> plt.Figure:
    """ΔMBSTOI vs. UNPROC against τ, one line per gain ceiling G, one panel per leakage SDR.

    The reinforcement-only scene (direct path removed, closed fit) is drawn dashed.
    Separations are averaged; the band is ±1 SEM (or SD, see UNCERTAINTY) across dyads and the title reports
    the largest SD across separations of the dyad-mean cell.
    """
    frame = gain_pairs.loc[np.isclose(gain_pairs["sigma_multiplier"], 1.0)].copy()
    frame["delta_vs_unprocessed"] = frame["angular_mean_mbstoi"] - frame["angular_mean_mbstoi_unprocessed"]
    direct = frame["direct_path"].astype(str).str.lower().isin(["true", "1", "1.0"])
    frame["ceiling"] = np.where(direct, frame["maximum_gain_db"].map(lambda v: f"{float(v):g}"), "only")
    keys = ["ceiling", "separator_sdr_db", "estimate_delay_ms"]
    per_separation = _dyad_average(frame, [*keys, "source_separation_deg"], ["delta_vs_unprocessed"])
    between = float(per_separation.groupby([*keys, "source_separation_deg"])["delta_vs_unprocessed"].mean()
                    .groupby(level=[0, 1, 2]).std().max())
    dyads = per_separation.groupby(["dyad", *keys], as_index=False)["delta_vs_unprocessed"].mean()
    gains = sorted({c for c in dyads["ceiling"] if c != "only"}, key=float)
    order = gains + (["only"] if "only" in set(dyads["ceiling"]) else [])
    palette = dict(zip(gains, sns.color_palette("viridis", len(gains))))
    palette["only"] = "0.25"
    sdrs = _sdr_order(dyads["separator_sdr_db"])
    delays = sorted(dyads["estimate_delay_ms"].unique())
    rows = 2 if haspi_gain is not None else 1
    fig, axes = plt.subplots(rows, len(sdrs), figsize=(4.1 * len(sdrs) + 0.4, 4.0 * rows), sharey="row",
                             constrained_layout=True, squeeze=False)
    for index, (axis, sdr) in enumerate(zip(axes[0], sdrs)):
        part = dyads.loc[np.isclose(dyads["separator_sdr_db"], sdr) |
                         (np.isinf(dyads["separator_sdr_db"]) & math.isinf(sdr))]
        for level in order:
            stats = part.loc[part["ceiling"] == level].groupby("estimate_delay_ms")["delta_vs_unprocessed"].agg(
                ["mean", "std", "count"]).sort_index()
            xs, mean = stats.index.to_numpy(float), stats["mean"].to_numpy(float)
            spread = _band(stats["std"].to_numpy(float), stats["count"].to_numpy(float))
            frozen = level != "only" and np.isclose(float(level), FROZEN_GAIN_DB)
            label = ("reinforcement only (closed fit)" if level == "only"
                     else f"G = {level} dB" + (" (frozen)" if frozen else ""))
            axis.fill_between(xs, mean - spread, mean + spread, color=palette[level], alpha=0.15, linewidth=0)
            axis.plot(xs, mean, "--" if level == "only" else "-", marker="o", markersize=3.5,
                      linewidth=2.4 if frozen else 1.6, color=palette[level], label=label)
        axis.axhline(0.0, **ZERO_LINE)
        axis.set_xticks(delays, [_tau_tick(v) for v in delays])
        if len(delays) > 1 and np.min(np.diff(delays)) < 0.06 * (max(delays) - min(delays)):
            axis.tick_params(axis="x", labelrotation=90)  # dense sample-defined τ grid
        axis.set_xlabel(TAU)
        axis.set_title(f"({chr(97 + index)}) Leakage SDR {_sdr_label(sdr)} dB", loc="left")
    axes[0][0].set_ylabel("ΔMBSTOI vs. UNPROC")
    axes[0][0].legend(fontsize=7.5, loc="lower left")
    if haspi_gain is not None:
        haspi_sdrs = [v for v in sdrs if any(np.isclose(haspi_gain["separator_sdr_db"], v)
                                             | (np.isinf(haspi_gain["separator_sdr_db"]) & math.isinf(v)))]
        _haspi_gain_panels(axes[1][:len(haspi_sdrs)], haspi_gain, haspi_sdrs, delays,
                           [("haspi_gain_over_unprocessed_mean", "-", "raw vs. UNPROC"),
                            ("haspi_gain_over_amplified_unprocessed_mean", "--", "B vs. u/k")], len(sdrs))
    spread_note = f"; max SD across separations {between:.3f}" if np.isfinite(between) else ""
    haspi_note = (f"; HASPI row: G = {FROZEN_GAIN_DB:g} dB, head toward the target, mean over "
                  + ", ".join(f"{v:g}" for v in sorted(haspi_gain['source_separation_deg'].unique())) + " deg"
                  if haspi_gain is not None else "")
    fig.suptitle(f"Gain ceiling G against the source-estimate delay budget (mean over separations{spread_note})"
                 f"{haspi_note}\n{_band_note()}", fontsize=10)
    return fig


# --------------------------------------------------------------------------- driver
def _read(path: Path) -> pd.DataFrame | None:
    return pd.read_csv(path) if path.is_file() else None


def build_paper_figures(run_dir: Path, destination: Path, *, sigma_run: Path | None = None,
                        surface_run: Path | None = None, delay_run: Path | None = None,
                        haspi_run: Path | None = None, gain_run: Path | None = None,
                        hrir: str | None = "KEMAR:ears", separations: tuple[float, ...] = (10.0, 90.0, 180.0),
                        fig2_delays_ms: tuple[float, ...] = (0.0, 5.0, 10.0),
                        formats: tuple[str, ...] = ("png", "pdf"),
                        frozen_gain_db: float = FROZEN_GAIN_DB,
                        fig4_source: str = "surface", with_haspi_tau: bool = False,
                        uncertainty: str = UNCERTAINTY) -> list[Path]:
    """Build the manuscript and supplementary figures from existing metric tables.

    ``run_dir`` holds the campaign stages (envelope, separator SDR, control
    path, HASPI); ``sigma_run``, ``surface_run`` and ``delay_run`` are
    sigma-robustness engine runs (absolute width grid x tau, tau x leakage at
    selected separations, tau at every separation); ``haspi_run`` holds the HASPI
    estimate-delay stage when it was run separately (defaults to ``run_dir``);
    ``gain_run`` is the gain-ceiling sweep (G x tau x leakage). ``fig4_source``:
    "surface" (default) draws Fig. 4 from the tau = 0 column of ``surface_run``
    and falls back to ``run_dir``'s separator-SDR stage when that is missing;
    "separator_sdr" always uses the separator-SDR stage.
    """
    if fig4_source not in {"surface", "separator_sdr"}:
        raise ValueError(f"fig4_source must be 'surface' or 'separator_sdr', not {fig4_source!r}")
    if uncertainty not in {"sem", "sd"}:
        raise ValueError(f"uncertainty must be 'sem' or 'sd', not {uncertainty!r}")
    global FROZEN_GAIN_DB, UNCERTAINTY
    previous_gain, FROZEN_GAIN_DB = FROZEN_GAIN_DB, float(frozen_gain_db)
    previous_band, UNCERTAINTY = UNCERTAINTY, uncertainty
    _BAND_N.clear()
    try:
        return _build_paper_figures(run_dir, destination, sigma_run=sigma_run, surface_run=surface_run,
                                    delay_run=delay_run, haspi_run=haspi_run, gain_run=gain_run, hrir=hrir,
                                    separations=separations, fig2_delays_ms=fig2_delays_ms, formats=formats,
                                    fig4_source=fig4_source, with_haspi_tau=with_haspi_tau)
    finally:
        FROZEN_GAIN_DB = previous_gain
        UNCERTAINTY = previous_band


def _build_paper_figures(run_dir: Path, destination: Path, *, sigma_run: Path | None,
                         surface_run: Path | None, delay_run: Path | None, haspi_run: Path | None,
                         gain_run: Path | None, hrir: str | None, separations: tuple[float, ...],
                         fig2_delays_ms: tuple[float, ...], formats: tuple[str, ...],
                         fig4_source: str = "surface", with_haspi_tau: bool = False) -> list[Path]:
    _style()
    destination.mkdir(parents=True, exist_ok=True)
    supplementary = destination / "supplementary"
    supplementary.mkdir(exist_ok=True)
    metrics = run_dir / "metrics"
    outputs: list[Path] = []

    envelope = _read(metrics / "sigma_physical_envelope.csv")
    if envelope is not None:
        outputs += _save(fig_sigma_envelope(envelope, separations), destination / "fig01_sigma_envelope", formats)
    outputs += _save(fig_analytical_width_curves(), supplementary / "figS_analytical_width_curves", formats)

    if sigma_run is not None:
        pairs = _read(sigma_run / "metrics" / "sigma_robustness_pair_scores.csv")
        if pairs is not None:
            outputs += _save(fig_sigma_policy_delay(_primary(pairs, hrir), fig2_delays_ms),
                             destination / "fig02_sigma_policy_delay", formats)

    surface = None
    if surface_run is not None:
        surface = _read(surface_run / "metrics" / "sigma_robustness_pair_scores.csv")
        if surface is not None:
            surface = _primary(surface, hrir)

    # Fig. 4: by default the tau = 0 column of the impairment surface (frozen G);
    # fig4_source="separator_sdr", or a surface without an SDR grid, reads the
    # separate separator-SDR stage of run_dir (e.g. pilot_001) as before.
    sdr_pairs = _read(metrics / "separator_sdr_pair_scores.csv")
    if fig4_source == "surface" and surface is not None and _surface_has_sdr_grid(surface):
        outputs += _save(fig_separator_sdr_from_surface(surface, separations),
                         destination / "fig03_separator_sdr", formats)
    elif sdr_pairs is not None:
        outputs += _save(fig_separator_sdr(_primary(sdr_pairs, hrir), separations),
                         destination / "fig03_separator_sdr", formats)

    if surface_run is not None and surface is not None:
        selection = _read(surface_run / "metrics" / "sigma_star_selection.csv")
        outputs += _save(fig_impairment_surface(surface, separations, selection),
                         destination / "fig04_impairment_surface", formats)
    delay_source = delay_run or surface_run
    if delay_source is not None:
        delays = _read(delay_source / "metrics" / "sigma_robustness_pair_scores.csv")
        if delays is not None:
            outputs += _save(fig_estimate_delay(_primary(delays, hrir), separations),
                             destination / "fig05_estimate_delay", formats)

    if gain_run is not None:
        gain = _read(gain_run / "metrics" / "sigma_robustness_pair_scores.csv")
        # HASPI only where tau = 0 (DECISOES_2026-12-09, sec. 5): Fig. 8 is MBSTOI only;
        # with_haspi_tau=True restores the HASPI row (and Fig. 7b) for older campaigns.
        haspi_gain = (_read((haspi_run or run_dir) / "metrics" / "haspi_gain_sweep_pair_scores.csv")
                      if with_haspi_tau else None)
        if haspi_gain is not None:
            haspi_gain = _primary(haspi_gain, hrir)
        if gain is not None and "maximum_gain_db" in gain:
            outputs += _save(fig_gain_ceiling(_primary(gain, hrir), haspi_gain),
                             destination / "fig07_gain_ceiling", formats)
        if haspi_gain is not None and "haspi_levelmatched_gain_over_unprocessed_mean" in haspi_gain:
            outputs += _save(fig_haspi_gain_ceiling_levelmatched(haspi_gain),
                             supplementary / "figS_haspi_gain_ceiling_levelmatched", formats)

    haspi_separator = _read(metrics / "haspi_separator_pair_scores.csv")
    if haspi_separator is not None:
        haspi_separator = _primary(haspi_separator, hrir)
        outputs += _save(fig_haspi_degree_of_freedom(
            haspi_separator, "separator_sdr_db", SDR, _sdr_order(haspi_separator["separator_sdr_db"]),
            _sdr_label, f"Leakage tolerance, HASPI, τ = 0 ({HASPI_PROFILE_NOTE})"),
            destination / "fig06_haspi_separator_sdr", formats)
    haspi_delay = (_read((haspi_run or run_dir) / "metrics" / "haspi_estimate_delay_pair_scores.csv")
                   if with_haspi_tau else None)
    if haspi_delay is not None:
        haspi_delay = _primary(haspi_delay, hrir)
        outputs += _save(fig_haspi_degree_of_freedom(
            haspi_delay, "estimate_delay_ms", TAU, sorted(haspi_delay["estimate_delay_ms"].unique()),
            lambda v: f"{v:g}", f"Source-estimate delay tolerance, HASPI, ideal separation ({HASPI_PROFILE_NOTE})"),
            supplementary / "figS_haspi_estimate_delay", formats)

    haspi_control = _read(metrics / "haspi_control_pair_scores.csv")
    if haspi_control is not None:
        haspi_control = _primary(haspi_control, hrir)
        spread = haspi_control.groupby(["audiogram", "angular_velocity_deg_s", "source_separation_deg",
                                        "control_delay_ms"])["haspi_loss_vs_ideal_mean"].mean()
        between = float(spread.groupby(level=[1, 2, 3]).std().max())
        outputs += _save(fig_control_delay(
            haspi_control, -haspi_control["haspi_loss_vs_ideal_mean"], "HASPI", ["audiogram"],
            f" | HASPI, mean over Bisgaard profiles (max SD across profiles {between:.3f})", cmap="rocket"),
            supplementary / "figS_haspi_control_delay", formats)
    control = _read(metrics / "control_path_pair_scores.csv")
    if control is not None:
        control = _primary(control, hrir)
        outputs += _save(fig_control_delay(control, -control["mbstoi_loss_vs_ideal_control"], "MBSTOI",
                                           note=" | MBSTOI"),
                         supplementary / "figS_control_path_mbstoi", formats)
    return outputs
