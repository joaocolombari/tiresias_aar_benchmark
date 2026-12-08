from __future__ import annotations

import math
import os
import tempfile
from pathlib import Path
from typing import Iterable

_matplotlib_cache = Path(tempfile.gettempdir()) / "tiresias-aar-matplotlib"
_matplotlib_cache.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(_matplotlib_cache))

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from matplotlib.ticker import ScalarFormatter
import numpy as np
import pandas as pd
import seaborn as sns
import re

from .pipeline import build_oracle_report, build_report
from .sigma_experiment import (
    ANALYTICAL_SIGMA_RATIO,
    analytical_angular_mean_delta_tir_db,
    analytical_circular_angular_mean_delta_tir_db,
    analytical_optimal_sigma_deg,
)


FIGURE_DPI = 200
SYSTEM_METRIC_LABELS = {
    "output_tir_improvement_db": "TIR improvement (dB)",
    "tir_loss_vs_oracle_db": "TIR loss vs. ORACLE0 (dB)",
    "mbstoi_loss_vs_oracle": "MBSTOI loss vs. ORACLE0",
}


def _style() -> None:
    sns.set_theme(context="paper", style="whitegrid", palette="colorblind")
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "legend.fontsize": 8,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "figure.dpi": FIGURE_DPI,
            "savefig.dpi": FIGURE_DPI,
            "savefig.bbox": "tight",
            "svg.fonttype": "none",
        }
    )


def _leakage_label(value: float) -> str:
    if math.isinf(float(value)):
        return "ideal (∞ dB)"
    return f"{float(value):g} dB"


def _leakage_sort_key(value: float) -> tuple[int, float]:
    numeric = float(value)
    return (0, 0.0) if math.isinf(numeric) else (1, -numeric)


def _save(fig: plt.Figure, base: Path, formats: Iterable[str], overwrite: bool) -> list[Path]:
    outputs: list[Path] = []
    for extension in formats:
        path = base.with_suffix(f".{extension}")
        if path.exists() and not overwrite:
            raise FileExistsError(f"figure already exists: {path}")
        fig.savefig(path)
        outputs.append(path)
    plt.close(fig)
    return outputs


def _oracle_frame(run_dir: Path) -> pd.DataFrame:
    path = run_dir / "metrics" / "oracle_system_metrics.csv"
    if not path.is_file():
        raise FileNotFoundError(f"missing oracle system metrics: {path}")
    frame = pd.read_csv(path)
    required = {"output_mbstoi", "oracle_mbstoi", "mbstoi_loss_vs_oracle"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(
            "oracle metrics predate the MBSTOI tolerance analysis; rerun "
            f"oracles-evaluate (missing: {', '.join(sorted(missing))})"
        )
    frame = frame.loc[frame["condition"] != "UNPROC"].copy()
    frame["tir_loss_vs_oracle_db"] = -frame["delta_tir_vs_oracle_db"]
    frame["gain_error_rms_db"] = np.sqrt(
        (frame["gain_error_a_db"] ** 2 + frame["gain_error_b_db"] ** 2) / 2.0
    )
    frame.loc[frame["tir_loss_vs_oracle_db"].abs() < 1e-10, "tir_loss_vs_oracle_db"] = 0.0
    frame.loc[frame["gain_error_rms_db"].abs() < 1e-10, "gain_error_rms_db"] = 0.0
    frame.loc[
        frame["mbstoi_loss_vs_oracle"].abs() < 1e-10,
        "mbstoi_loss_vs_oracle",
    ] = 0.0
    frame["leakage_setting"] = frame["leakage_db"].map(_leakage_label)
    leakage_order = [
        _leakage_label(value)
        for value in sorted(frame["leakage_db"].unique(), key=_leakage_sort_key)
    ]
    frame["leakage_setting"] = pd.Categorical(
        frame["leakage_setting"], categories=leakage_order, ordered=True
    )
    return frame


def _plot_oracle_curves(frame: pd.DataFrame) -> plt.Figure:
    representative = frame.loc[
        np.isinf(frame["leakage_db"])
        | frame["leakage_db"].isin([20.0, 10.0, 5.0, 0.0])
    ].copy()
    representative["leakage_setting"] = representative[
        "leakage_setting"
    ].cat.remove_unused_categories()
    fig, axis = plt.subplots(figsize=(6.8, 4.3))
    sns.lineplot(
        data=representative,
        x="delay_ms",
        y="mbstoi_loss_vs_oracle",
        hue="leakage_setting",
        style="leakage_setting",
        markers=True,
        dashes=False,
        estimator="mean",
        errorbar=("ci", 95),
        err_style="band",
        err_kws={"alpha": 0.12},
        ax=axis,
    )
    axis.axhline(0.0, color="0.35", linewidth=0.8, linestyle="--")
    axis.set_title("Predicted binaural-intelligibility loss", loc="left")
    axis.set_xlabel("Source-estimate delay (ms)")
    axis.set_ylabel("MBSTOI loss vs. ORACLE0")
    axis.set_xlim(0.0, 50.0)
    axis.set_xticks([0, 10, 20, 30, 40, 50])
    handles, labels = axis.get_legend_handles_labels()
    legend = axis.get_legend()
    if legend is not None:
        legend.remove()
    fig.legend(
        handles,
        labels,
        title="Separator SDR",
        loc="upper center",
        bbox_to_anchor=(0.5, 0.99),
        ncol=len(labels),
        frameon=True,
    )
    fig.subplots_adjust(left=0.13, right=0.98, bottom=0.15, top=0.76)
    return fig


def _plot_oracle_heatmap(frame: pd.DataFrame) -> plt.Figure:
    grouped = (
        frame.groupby(["leakage_setting", "delay_ms"], observed=True)["mbstoi_loss_vs_oracle"]
        .mean()
        .reset_index()
    )
    pivot = grouped.pivot(
        index="leakage_setting",
        columns="delay_ms",
        values="mbstoi_loss_vs_oracle",
    )
    width = max(5.6, min(13.0, 1.05 * len(pivot.columns) + 2.6))
    height = max(2.8, min(8.0, 0.52 * len(pivot.index) + 1.8))
    fig, axis = plt.subplots(figsize=(width, height), constrained_layout=True)
    sns.heatmap(
        pivot,
        annot=True,
        fmt=".3f",
        cmap="rocket_r",
        linewidths=0.5,
        linecolor="white",
        cbar_kws={"label": "Mean MBSTOI loss vs. ORACLE0"},
        mask=pivot.isna(),
        ax=axis,
    )
    axis.set_title("Delay and leakage intelligibility tolerance", loc="left")
    axis.set_xlabel("Source-estimate delay (ms)")
    axis.set_ylabel("Leakage setting")
    axis.grid(False)
    return fig


def _separator_frames(run_dir: Path) -> pd.DataFrame | None:
    paths = sorted((run_dir / "metrics").glob("separator_*.csv"))
    paths = [
        path
        for path in paths
        if path.name != "separator_comparison.csv"
        and not path.name.startswith("separator_sdr_")
    ]
    frames = [pd.read_csv(path) for path in paths]
    required = {
        "separator",
        "delta_tir_vs_oracle_db",
        "separator_si_sdr_a_db",
        "separator_si_sdr_b_db",
    }
    frames = [frame for frame in frames if required.issubset(frame.columns)]
    if not frames:
        return None
    return pd.concat(frames, ignore_index=True)


def _spatial_frame(run_dir: Path) -> pd.DataFrame:
    path = run_dir / "metrics" / "spatial_envelope_metrics.csv"
    if not path.is_file():
        raise FileNotFoundError(f"missing spatial envelope metrics: {path}")
    return pd.read_csv(path)


def _sigma_frame(run_dir: Path) -> pd.DataFrame:
    path = run_dir / "metrics" / "sigma_physical_envelope.csv"
    if not path.is_file():
        raise FileNotFoundError(f"missing sigma operating-envelope metrics: {path}")
    return pd.read_csv(path)


def _sigma_policy_frame(run_dir: Path) -> pd.DataFrame:
    path = run_dir / "metrics" / "sigma_policy_by_separation.csv"
    if not path.is_file():
        raise FileNotFoundError(f"missing sigma policy metrics: {path}")
    return pd.read_csv(path)


def _sigma_intelligibility_frames(
    run_dir: Path,
) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    pairs_path = run_dir / "metrics" / "sigma_intelligibility_pair_scores.csv"
    ranking_path = run_dir / "metrics" / "sigma_intelligibility_ranking.csv"
    if not pairs_path.is_file() or not ranking_path.is_file():
        return None
    return pd.read_csv(pairs_path), pd.read_csv(ranking_path)


def _plot_spatial_sigma_envelope(frame: pd.DataFrame) -> plt.Figure:
    separations = sorted(frame["source_separation_deg"].unique())
    sigma_values = sorted(frame["sigma_deg"].unique())
    sigma_norm = Normalize(vmin=min(sigma_values), vmax=max(sigma_values))
    sigma_cmap = plt.get_cmap("viridis")
    columns = min(4, len(separations))
    rows = int(math.ceil(len(separations) / columns))
    fig, axes = plt.subplots(
        rows,
        columns,
        figsize=(3.65 * columns, 3.05 * rows),
        squeeze=False,
        sharey=True,
        constrained_layout=True,
    )
    for axis, separation in zip(axes.flat, separations, strict=False):
        subset = frame.loc[frame["source_separation_deg"] == separation].copy()
        for sigma_deg, curve in subset.groupby("sigma_deg", sort=True):
            ordered = curve.sort_values("head_yaw_deg")
            axis.plot(
                ordered["head_yaw_deg"],
                ordered["delta_tir_db"],
                color=sigma_cmap(sigma_norm(float(sigma_deg))),
                linewidth=1.0,
                alpha=0.9,
            )
        target_azimuth = -float(separation) / 2.0
        interferer_azimuth = float(separation) / 2.0
        axis.axhline(0.0, color="0.35", linewidth=0.8, linestyle="--")
        axis.axvline(target_azimuth, color="#0072B2", linewidth=1.0, linestyle="--")
        axis.axvline(interferer_azimuth, color="#D55E00", linewidth=1.0, linestyle="--")
        axis.annotate(
            "Target",
            xy=(target_azimuth, 1.0),
            xycoords=("data", "axes fraction"),
            xytext=(-4, -3),
            textcoords="offset points",
            ha="right",
            va="top",
            color="#0072B2",
            fontsize=8,
        )
        axis.annotate(
            "Interferer",
            xy=(interferer_azimuth, 1.0),
            xycoords=("data", "axes fraction"),
            xytext=(4, -3),
            textcoords="offset points",
            ha="left",
            va="top",
            color="#D55E00",
            fontsize=8,
        )
        axis.set_title(f"Separation {separation:g}°", loc="left")
        axis.set_xlim(-90.0, 90.0)
        axis.set_xticks([-90, -60, -30, 0, 30, 60, 90])
        axis.set_ylim(-10.5, 10.5)
        axis.set_xlabel("Head orientation (deg)")
        axis.set_ylabel("Controller ΔTIR (dB)")
    for axis in axes.flat[len(separations) :]:
        axis.set_visible(False)
    colorbar = fig.colorbar(
        ScalarMappable(norm=sigma_norm, cmap=sigma_cmap),
        ax=[axis for axis in axes.flat if axis.get_visible()],
        shrink=0.84,
        pad=0.02,
    )
    colorbar.set_label("Sigma (deg)")
    fig.suptitle("Sigma operating envelope across head orientation", fontsize=11)
    return fig


def _plot_sigma_policy(frame: pd.DataFrame) -> plt.Figure:
    winners = frame.loc[frame["optimal"]].sort_values("source_separation_deg")
    pivot = frame.pivot(
        index="sigma_deg",
        columns="source_separation_deg",
        values="angular_mean_delta_tir_db",
    ).sort_index(ascending=False)
    fig, axes = plt.subplots(1, 2, figsize=(9.8, 5.4), constrained_layout=True)

    axes[0].plot(
        winners["source_separation_deg"],
        winners["sigma_deg"],
        color=sns.color_palette("colorblind")[0],
        marker="o",
        label="Selected sigma",
    )
    axes[0].plot(
        winners["source_separation_deg"],
        winners["source_separation_deg"] / 2.0,
        color="0.35",
        linestyle="--",
        label="Half the source separation",
    )
    axes[0].set_title("(a) Geometry-dependent sigma policy", loc="left")
    axes[0].set_xlabel("Source separation (deg)")
    axes[0].set_ylabel("Sigma (deg)")
    axes[0].legend()

    sns.heatmap(
        pivot,
        cmap="mako",
        linewidths=0.4,
        linecolor="white",
        cbar_kws={"label": "Angular-mean ΔTIR (dB)"},
        yticklabels=2,
        ax=axes[1],
    )
    for column_index, separation in enumerate(pivot.columns):
        winner_sigma = float(
            winners.loc[winners["source_separation_deg"] == separation, "sigma_deg"].iloc[0]
        )
        row_index = list(pivot.index).index(winner_sigma)
        axes[1].scatter(
            column_index + 0.5,
            row_index + 0.5,
            marker="o",
            s=30,
            facecolors="none",
            edgecolors="white",
            linewidths=1.2,
        )
    axes[1].set_title("(b) Normalized angular benefit", loc="left")
    axes[1].set_xlabel("Source separation (deg)")
    axes[1].set_ylabel("Sigma (deg)")
    return fig


def _plot_sigma_intelligibility(
    pair_scores: pd.DataFrame,
    ranking: pd.DataFrame,
) -> plt.Figure:
    winners = ranking.loc[ranking["intelligibility_rank"] == 1].copy()
    geometric = ranking.loc[ranking["geometric_policy"]].copy()
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 3.8), constrained_layout=True)

    ratios = np.linspace(0.05, 0.8, 500)
    palette = sns.color_palette("colorblind", 4)
    analytical_benefit = analytical_angular_mean_delta_tir_db(ratios)
    axes[0].plot(
        ratios,
        analytical_benefit,
        color=palette[0],
        linewidth=2.2,
        label=r"$10^\circ$--$120^\circ$",
    )
    for color, separation in zip(palette[1:], (140.0, 160.0, 180.0), strict=True):
        values = analytical_circular_angular_mean_delta_tir_db(
            ratios * separation, separation
        )
        optimum_ratio = analytical_optimal_sigma_deg(separation) / separation
        axes[0].plot(
            ratios,
            values,
            color=color,
            linewidth=1.8,
            label=rf"$\Delta={separation:g}^\circ$",
        )
        axes[0].scatter(
            [optimum_ratio],
            [analytical_circular_angular_mean_delta_tir_db(optimum_ratio * separation, separation)],
            color=color,
            s=30,
            zorder=5,
        )
    axes[0].axvline(
        ANALYTICAL_SIGMA_RATIO,
        color="0.35",
        linestyle="--",
        linewidth=1.0,
    )
    axes[0].set_title("(a) Analytical controller optimum", loc="left")
    axes[0].set_xlabel(r"Normalized width $\sigma/\Delta$")
    axes[0].set_ylabel(r"Angular-mean $\Delta$TIR (dB)")
    axes[0].set_xlim(0.05, 0.8)
    axes[0].legend(title="Source separation", loc="best")

    role_rows: list[pd.DataFrame] = []
    for separation in sorted(ranking["source_separation_deg"].unique()):
        tested = pair_scores.loc[
            np.isclose(pair_scores["source_separation_deg"], separation)
        ]
        role_sigmas = {
            "Analytical policy": float(
                geometric.loc[
                    np.isclose(geometric["source_separation_deg"], separation), "sigma_deg"
                ].iloc[0]
            ),
            "MBSTOI-best": float(
                winners.loc[
                    np.isclose(winners["source_separation_deg"], separation), "sigma_deg"
                ].iloc[0]
            ),
        }
        for role, sigma in role_sigmas.items():
            subset = tested.loc[np.isclose(tested["sigma_deg"], sigma)].copy()
            subset["policy"] = role
            role_rows.append(subset)
    comparison = pd.concat(role_rows, ignore_index=True)
    sns.lineplot(
        data=comparison,
        x="source_separation_deg",
        y="angular_mean_mbstoi_gain",
        hue="policy",
        style="policy",
        markers=True,
        dashes=False,
        estimator="mean",
        errorbar=("ci", 95),
        err_style="band",
        ax=axes[1],
    )
    means = (
        comparison.groupby(["policy", "source_separation_deg"], as_index=False)[
            "angular_mean_mbstoi_gain"
        ]
        .mean()
    )
    geometric_means = means.loc[means["policy"] == "Analytical policy"]
    mbstoi_means = means.loc[means["policy"] == "MBSTOI-best"]
    axes[1].scatter(
        geometric_means["source_separation_deg"],
        geometric_means["angular_mean_mbstoi_gain"],
        marker="o",
        s=72,
        facecolors="white",
        edgecolors=sns.color_palette("colorblind")[0],
        linewidths=2.0,
        zorder=6,
    )
    axes[1].scatter(
        mbstoi_means["source_separation_deg"],
        mbstoi_means["angular_mean_mbstoi_gain"],
        marker="x",
        s=54,
        color=sns.color_palette("colorblind")[1],
        linewidths=2.0,
        zorder=7,
    )
    axes[1].axhline(0.0, color="0.35", linewidth=0.8, linestyle="--")
    maximum_validated_separation = float(comparison["source_separation_deg"].max())
    validation_scope = (
        ""
        if np.isclose(maximum_validated_separation, 180.0)
        else f" (available to {maximum_validated_separation:g} deg)"
    )
    axes[1].set_title(
        f"(b) Predicted-intelligibility benefit{validation_scope}", loc="left"
    )
    axes[1].set_xlabel("Source separation (deg)")
    axes[1].set_ylabel("MBSTOI gain over unprocessed")
    legend = axes[1].get_legend()
    if legend is not None:
        legend.set_title("")
    return fig


def _plot_spatial_hats(frame: pd.DataFrame, policy: pd.DataFrame) -> plt.Figure:
    if "intelligibility_rank" in policy.columns:
        selected = policy.loc[
            policy["intelligibility_rank"] == 1,
            ["source_separation_deg", "sigma_deg"],
        ]
    else:
        selected = policy.loc[
            policy["optimal"], ["source_separation_deg", "sigma_deg"]
        ]
    selected = selected.rename(columns={"sigma_deg": "selected_sigma_deg"})
    subset = frame.merge(selected, on="source_separation_deg", how="inner")
    subset = subset.loc[
        np.isclose(subset["sigma_deg"], subset["selected_sigma_deg"])
    ]
    if subset.empty:
        raise ValueError("no spatial rows match the geometry-dependent sigma policy")
    separations = sorted(subset["source_separation_deg"].unique())
    columns = min(4, len(separations))
    rows = int(math.ceil(len(separations) / columns))
    fig, axes = plt.subplots(
        rows,
        columns,
        figsize=(3.75 * columns, 3.1 * rows),
        squeeze=False,
        sharey=True,
        constrained_layout=True,
    )
    legend_handles: list[object] = []
    legend_labels: list[str] = []
    for panel_index, (axis, separation) in enumerate(
        zip(axes.flat, separations, strict=False)
    ):
        panel = subset.loc[subset["source_separation_deg"] == separation]
        sns.lineplot(
            data=panel,
            x="scene_center_deg",
            y="output_tir_binaural_db",
            hue="hrir_configuration",
            marker="o",
            estimator="mean",
            errorbar=("ci", 95),
            legend="full",
            ax=axis,
        )
        axis.axhline(0.0, color="0.35", linewidth=0.8, linestyle="--")
        selected_sigma = float(panel["selected_sigma_deg"].iloc[0])
        axis.set_title(
            f"Separation {separation:g}° (sigma = {selected_sigma:g}°)",
            loc="left",
        )
        axis.set_xlabel("Scene center relative to head (deg)")
        axis.set_ylabel("Absolute output TIR (dB)")
        handles, labels = axis.get_legend_handles_labels()
        if panel_index == 0:
            legend_handles, legend_labels = handles, labels
        legend = axis.get_legend()
        if legend is not None:
            legend.remove()
    for axis in axes.flat[len(separations) :]:
        axis.set_visible(False)
    if legend_handles:
        fig.legend(
            legend_handles,
            legend_labels,
            title="HATS : microphones",
            loc="upper left",
            bbox_to_anchor=(1.005, 0.96),
        )
    fig.suptitle("HATS and microphone comparison under the selected sigma policy", fontsize=11)
    return fig


def _plot_separator_system(frame: pd.DataFrame) -> plt.Figure:
    frame = frame.copy()
    frame["tir_loss_vs_oracle_db"] = -frame["delta_tir_vs_oracle_db"]
    order = sorted(frame["separator"].unique())
    width = max(7.2, min(14.0, 1.25 * len(order) + 5.0))
    fig, axes = plt.subplots(1, 2, figsize=(width, 3.8), constrained_layout=True)
    for axis, metric, title in (
        (axes[0], "output_tir_improvement_db", "(a) System benefit"),
        (axes[1], "tir_loss_vs_oracle_db", "(b) Distance from ORACLE0"),
    ):
        sns.stripplot(
            data=frame,
            x="separator",
            y=metric,
            order=order,
            color="0.2",
            alpha=0.45,
            size=2.6,
            jitter=0.18,
            ax=axis,
        )
        sns.pointplot(
            data=frame,
            x="separator",
            y=metric,
            order=order,
            estimator="mean",
            errorbar=("ci", 95),
            capsize=0.15,
            markers="D",
            linestyles="none",
            color="black",
            ax=axis,
        )
        axis.axhline(0.0, color="0.35", linewidth=0.8, linestyle="--")
        axis.set_title(title, loc="left")
        axis.set_xlabel("")
        axis.set_ylabel(SYSTEM_METRIC_LABELS[metric])
        axis.tick_params(axis="x", rotation=25)
    return fig


def _plot_separator_diagnostics(frame: pd.DataFrame) -> plt.Figure:
    frame = frame.copy()
    frame["mean_si_sdr_db"] = (
        frame["separator_si_sdr_a_db"] + frame["separator_si_sdr_b_db"]
    ).div(2.0).clip(-80.0, 80.0)
    frame["mean_target_retention_error_db"] = (
        frame["separator_a_target_retention_db"].abs()
        + frame["separator_b_target_retention_db"].abs()
    ) / 2.0
    frame["mean_leakage_ratio_db"] = (
        frame["separator_a_leakage_ratio_db"] + frame["separator_b_leakage_ratio_db"]
    ).div(2.0).clip(-80.0, 80.0)
    frame.loc[
        frame["mean_target_retention_error_db"].abs() < 1e-8,
        "mean_target_retention_error_db",
    ] = 0.0
    frame.loc[frame["delay_ms"].abs() < 1e-10, "delay_ms"] = 0.0
    order = sorted(frame["separator"].unique())
    fig, axes = plt.subplots(2, 2, figsize=(9.6, 6.5), constrained_layout=True)
    panels = [
        ("mean_si_sdr_db", "(a) Aligned source-image SI-SDR", "SI-SDR (dB; capped at 80)"),
        (
            "mean_target_retention_error_db",
            "(b) Target retention error",
            "Absolute retention error (dB)",
        ),
        (
            "mean_leakage_ratio_db",
            "(c) Cross-source rejection",
            "Leakage ratio (dB; capped at 80)",
        ),
        ("delay_ms", "(d) Declared algorithmic delay", "Delay (ms)"),
    ]
    for axis, (metric, title, ylabel) in zip(axes.flat, panels, strict=True):
        sns.pointplot(
            data=frame,
            x="separator",
            y=metric,
            order=order,
            errorbar=("ci", 95),
            capsize=0.15,
            markers="o",
            linestyles="none",
            ax=axis,
        )
        axis.set_title(title, loc="left")
        axis.set_xlabel("")
        axis.set_ylabel(ylabel)
        axis.tick_params(axis="x", rotation=25)
        axis.yaxis.set_major_formatter(ScalarFormatter(useOffset=False))
    return fig


def _configuration_slug(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")


def _requirement_frames(run_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    control_path = run_dir / "metrics" / "control_path_pair_scores.csv"
    leakage_path = run_dir / "metrics" / "separator_sdr_pair_scores.csv"
    if not control_path.is_file() and not leakage_path.is_file():
        return None
    if not control_path.is_file() or not leakage_path.is_file():
        raise FileNotFoundError(
            "system-requirements figures need both control and separator-SDR metrics"
        )
    return pd.read_csv(control_path), pd.read_csv(leakage_path)


def _haspi_frames(run_dir: Path) -> dict[str, pd.DataFrame]:
    metrics_dir = run_dir / "metrics"
    paths = {
        "control": metrics_dir / "haspi_control_pair_scores.csv",
        "separator": metrics_dir / "haspi_separator_pair_scores.csv",
    }
    return {
        kind: pd.read_csv(path)
        for kind, path in paths.items()
        if path.is_file()
    }


def _audiogram_order(frame: pd.DataFrame) -> list[str]:
    preferred = ["NH", "N1", "N2", "N3", "N4", "N5", "N6", "N7", "S1", "S2", "S3"]
    present = {str(value) for value in frame["audiogram"].dropna().unique()}
    return [value for value in preferred if value in present] + sorted(
        present - set(preferred)
    )


def _plot_haspi_separator_benefit(frame: pd.DataFrame, label: str) -> plt.Figure:
    subset = frame.loc[frame["hrir_configuration"] == label].copy()
    profiles = _audiogram_order(subset)
    if not profiles:
        raise ValueError(f"no HASPI audiograms found for {label}")
    sdr_values = sorted(subset["separator_sdr_db"].unique(), key=_leakage_sort_key)
    sdr_labels = [_leakage_label(value) for value in sdr_values]
    subset["separator_sdr_label"] = pd.Categorical(
        subset["separator_sdr_db"].map(_leakage_label),
        categories=sdr_labels,
        ordered=True,
    )
    palette = dict(
        zip(sdr_labels, sns.color_palette("viridis", len(sdr_labels)), strict=True)
    )
    columns = min(3, len(profiles))
    block_rows = math.ceil(len(profiles) / columns)
    metrics = (
        ("haspi_gain_over_unprocessed_mean", "Gain over UNPROC"),
        ("haspi_loss_vs_ideal_mean", "Loss vs. ORACLE0"),
    )
    fig, axes = plt.subplots(
        block_rows * len(metrics),
        columns,
        figsize=(4.0 * columns, 2.75 * block_rows * len(metrics) + 0.9),
        sharex=True,
        constrained_layout=False,
        squeeze=False,
    )
    legend_handles = None
    legend_labels = None
    separations = sorted(subset["source_separation_deg"].unique())
    for metric_index, (metric, metric_label) in enumerate(metrics):
        metric_axes: list[plt.Axes] = []
        for profile_index, profile in enumerate(profiles):
            row = metric_index * block_rows + profile_index // columns
            column = profile_index % columns
            axis = axes[row, column]
            metric_axes.append(axis)
            profile_frame = subset.loc[subset["audiogram"] == profile]
            sns.lineplot(
                data=profile_frame,
                x="source_separation_deg",
                y=metric,
                hue="separator_sdr_label",
                hue_order=sdr_labels,
                palette=palette,
                marker="o",
                estimator="mean",
                errorbar=("ci", 95),
                err_style="band",
                ax=axis,
            )
            axis.axhline(0.0, color="0.35", linewidth=0.8, linestyle="--")
            axis.set_title(profile, loc="left", fontweight="bold")
            axis.set_xlabel("Source separation (deg)")
            axis.set_ylabel(metric_label if column == 0 else "")
            axis.set_xticks(separations)
            if legend_handles is None:
                legend_handles, legend_labels = axis.get_legend_handles_labels()
            legend = axis.get_legend()
            if legend is not None:
                legend.remove()
        lower = min(axis.get_ylim()[0] for axis in metric_axes)
        upper = max(axis.get_ylim()[1] for axis in metric_axes)
        for axis in metric_axes:
            axis.set_ylim(lower, upper)
        for profile_index in range(len(profiles), block_rows * columns):
            row = metric_index * block_rows + profile_index // columns
            axes[row, profile_index % columns].set_visible(False)
    if legend_handles and legend_labels:
        fig.legend(
            legend_handles,
            legend_labels,
            title="Nominal leakage\nSDR",
            loc="center left",
            bbox_to_anchor=(0.885, 0.5),
            ncol=1,
            frameon=False,
        )
    fig.suptitle(
        f"Hearing-loss-aware separator outcomes | {label}",
        fontsize=11,
        fontweight="bold",
        y=0.985,
    )
    fig.tight_layout(rect=(0.0, 0.0, 0.87, 0.94))
    return fig


def _plot_haspi_control_delay(frame: pd.DataFrame, label: str) -> plt.Figure:
    subset = frame.loc[frame["hrir_configuration"] == label].copy()
    profiles = _audiogram_order(subset)
    velocities = sorted(subset["angular_velocity_deg_s"].unique())
    group_columns = [
        "pair_id",
        "audiogram",
        "angular_velocity_deg_s",
        "control_delay_ms",
    ]
    spatial_mean = subset.groupby(group_columns, as_index=False)[
        "haspi_loss_vs_ideal_mean"
    ].mean()
    palette = dict(
        zip(profiles, sns.color_palette("colorblind", len(profiles)), strict=True)
    )
    fig, axes = plt.subplots(
        1,
        len(velocities),
        figsize=(3.8 * len(velocities) + 0.8, 4.25),
        sharex=True,
        sharey=True,
        constrained_layout=False,
        squeeze=False,
    )
    legend_handles = None
    legend_labels = None
    delays = sorted(spatial_mean["control_delay_ms"].unique())
    for axis, velocity in zip(axes.flat, velocities, strict=True):
        velocity_frame = spatial_mean.loc[
            np.isclose(spatial_mean["angular_velocity_deg_s"], velocity)
        ]
        sns.lineplot(
            data=velocity_frame,
            x="control_delay_ms",
            y="haspi_loss_vs_ideal_mean",
            hue="audiogram",
            hue_order=profiles,
            palette=palette,
            marker="o",
            estimator="mean",
            errorbar=("ci", 95),
            err_style="band",
            ax=axis,
        )
        axis.axhline(0.0, color="0.35", linewidth=0.8, linestyle="--")
        axis.set_title(f"{velocity:g} deg/s", loc="left", fontweight="bold")
        axis.set_xlabel("Control delay (ms)")
        axis.set_ylabel("Spatial-mean HASPI loss vs. ORACLE0")
        axis.set_xticks(delays)
        if legend_handles is None:
            legend_handles, legend_labels = axis.get_legend_handles_labels()
        legend = axis.get_legend()
        if legend is not None:
            legend.remove()
    if legend_handles and legend_labels:
        fig.legend(
            legend_handles,
            legend_labels,
            title="Audiogram",
            loc="center left",
            bbox_to_anchor=(0.885, 0.5),
            ncol=1,
            frameon=False,
        )
    fig.suptitle(
        f"Hearing-loss-aware control-delay sensitivity | {label}",
        fontsize=11,
        fontweight="bold",
        y=0.985,
    )
    fig.tight_layout(rect=(0.0, 0.0, 0.87, 0.91))
    return fig


def _plot_control_path_mbstoi(frame: pd.DataFrame, label: str) -> plt.Figure:
    subset = frame.loc[frame["hrir_configuration"] == label].copy()
    velocities = sorted(subset["angular_velocity_deg_s"].unique())
    max_abs = max(
        float(np.abs(subset["mbstoi_loss_vs_ideal_control"]).max()), 1e-6
    )
    fig, axes = plt.subplots(
        1,
        len(velocities),
        figsize=(3.6 * len(velocities) + 0.8, 4.2),
        sharey=True,
        constrained_layout=True,
    )
    axes_array = np.atleast_1d(axes)
    color_axis = None
    for axis, velocity in zip(axes_array, velocities, strict=True):
        grouped = (
            subset.loc[np.isclose(subset["angular_velocity_deg_s"], velocity)]
            .groupby(["source_separation_deg", "control_delay_ms"], as_index=False)[
                "mbstoi_loss_vs_ideal_control"
            ]
            .mean()
        )
        pivot = grouped.pivot(
            index="source_separation_deg",
            columns="control_delay_ms",
            values="mbstoi_loss_vs_ideal_control",
        )
        sns.heatmap(
            pivot,
            annot=True,
            fmt=".3f",
            cmap="vlag",
            center=0.0,
            vmin=-max_abs,
            vmax=max_abs,
            linewidths=0.4,
            linecolor="white",
            cbar=False,
            ax=axis,
        )
        axis.set_title(f"{velocity:g} deg/s", loc="left")
        axis.set_xlabel("Control delay (ms)")
        axis.set_ylabel("Source separation (deg)")
        axis.grid(False)
        color_axis = axis
    if color_axis is not None:
        scalar = ScalarMappable(norm=Normalize(-max_abs, max_abs), cmap="vlag")
        fig.colorbar(
            scalar,
            ax=axes_array.tolist(),
            label="Mean MBSTOI difference (instantaneous - delayed)",
            shrink=0.82,
        )
    fig.suptitle(f"Control-path delay tolerance | {label}", fontsize=11)
    return fig


def _plot_separator_sdr_mbstoi(frame: pd.DataFrame, label: str) -> plt.Figure:
    subset = frame.loc[frame["hrir_configuration"] == label].copy()
    sdr_values = sorted(
        subset["separator_sdr_db"].unique(),
        key=lambda value: (not np.isinf(value), -float(value)),
    )
    labels = ["ideal" if np.isinf(value) else f"{value:g}" for value in sdr_values]
    subset["separator_sdr_label"] = pd.Categorical(
        subset["separator_sdr_db"].map(
            lambda value: "ideal" if np.isinf(value) else f"{value:g}"
        ),
        categories=labels,
        ordered=True,
    )
    separation_order = sorted(subset["source_separation_deg"].unique())
    subset["source_separation_label"] = pd.Categorical(
        subset["source_separation_deg"].map(lambda value: f"{value:g}"),
        categories=[f"{value:g}" for value in separation_order],
        ordered=True,
    )
    grouped = (
        subset.groupby(
            ["source_separation_deg", "separator_sdr_label"],
            observed=True,
            as_index=False,
        )["mbstoi_loss_vs_ideal_separator"]
        .mean()
    )
    pivot = grouped.pivot(
        index="source_separation_deg",
        columns="separator_sdr_label",
        values="mbstoi_loss_vs_ideal_separator",
    )
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.5), constrained_layout=True)
    sns.heatmap(
        pivot,
        annot=True,
        fmt=".3f",
        cmap="rocket_r",
        linewidths=0.4,
        linecolor="white",
        cbar_kws={"label": "Mean MBSTOI loss vs. ideal separator"},
        ax=axes[0],
    )
    axes[0].set_title("(a) Distance from ideal separation", loc="left")
    axes[0].set_xlabel("Nominal leakage SDR (dB)")
    axes[0].set_ylabel("Source separation (deg)")
    axes[0].grid(False)
    sns.lineplot(
        data=subset,
        x="separator_sdr_label",
        y="mbstoi_gain_over_unprocessed",
        hue="source_separation_label",
        marker="o",
        estimator="mean",
        errorbar=("ci", 95),
        err_style="band",
        ax=axes[1],
        palette="viridis",
    )
    axes[1].axhline(0.0, color="0.35", linewidth=0.8, linestyle="--")
    axes[1].set_title("(b) Benefit over unprocessed scene", loc="left")
    axes[1].set_xlabel("Nominal leakage SDR (dB)")
    axes[1].set_ylabel("MBSTOI gain over unprocessed")
    axes[1].tick_params(axis="x", rotation=45)
    axes[1].legend(title="Separation (deg)", ncol=2)
    fig.suptitle(f"Separator leakage tolerance | {label}", fontsize=11)
    return fig


def generate_figures(
    run_dir: Path,
    formats: tuple[str, ...] = ("png", "pdf"),
    overwrite: bool = False,
) -> list[Path]:
    normalized_formats = tuple(dict.fromkeys(item.lower() for item in formats))
    unsupported = sorted(set(normalized_formats) - {"png", "pdf", "svg"})
    if not normalized_formats or unsupported:
        raise ValueError(f"unsupported figure formats: {unsupported}")
    if not run_dir.is_dir():
        raise FileNotFoundError(f"run directory not found: {run_dir}")

    _style()
    figures_dir = run_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)
    build_oracle_report(run_dir)
    spatial = _spatial_frame(run_dir)
    sigma = _sigma_frame(run_dir)
    sigma_policy = _sigma_policy_frame(run_dir)
    sigma_intelligibility = _sigma_intelligibility_frames(run_dir)
    oracle = _oracle_frame(run_dir)
    outputs = _save(
        _plot_spatial_sigma_envelope(sigma),
        figures_dir / "spatial_sigma_envelope",
        normalized_formats,
        overwrite,
    )
    outputs.extend(
        _save(
            _plot_sigma_policy(sigma_policy),
            figures_dir / "sigma_policy_by_separation",
            normalized_formats,
            overwrite,
        )
    )
    if sigma_intelligibility is not None:
        pairs, ranking = sigma_intelligibility
        for label in sorted(ranking["hrir_configuration"].unique()):
            suffix = "" if ranking["hrir_configuration"].nunique() == 1 else "_" + _configuration_slug(label)
            outputs.extend(_save(
                _plot_sigma_intelligibility(
                    pairs.loc[pairs["hrir_configuration"] == label],
                    ranking.loc[ranking["hrir_configuration"] == label]),
                figures_dir / f"sigma_intelligibility_validation{suffix}",
                normalized_formats, overwrite))
    if spatial["hrir_configuration"].nunique() >= 2:
        outputs.extend(
            _save(
                _plot_spatial_hats(
                    spatial,
                    sigma_policy,
                ),
                figures_dir / "spatial_hats_microphones",
                normalized_formats,
                overwrite,
            )
        )
    else:
        for suffix in ("png", "pdf", "svg"):
            (figures_dir / f"spatial_hats_microphones.{suffix}").unlink(
                missing_ok=True
            )
    for suffix in ("png", "pdf", "svg"):
        (figures_dir / f"spatial_leakage_envelope.{suffix}").unlink(missing_ok=True)
    outputs.extend(_save(
        _plot_oracle_curves(oracle),
        figures_dir / "oracle_tolerance_curves",
        normalized_formats,
        overwrite,
    ))
    outputs.extend(
        _save(
            _plot_oracle_heatmap(oracle),
            figures_dir / "oracle_tolerance_heatmap",
            normalized_formats,
            overwrite,
        )
    )

    separators = _separator_frames(run_dir)
    if separators is not None:
        build_report(run_dir)
        outputs.extend(
            _save(
                _plot_separator_system(separators),
                figures_dir / "separator_system_comparison",
                normalized_formats,
                overwrite,
            )
        )
        outputs.extend(
            _save(
                _plot_separator_diagnostics(separators),
                figures_dir / "separator_diagnostics",
                normalized_formats,
                overwrite,
            )
        )

    requirement_frames = _requirement_frames(run_dir)
    if requirement_frames is not None:
        control, leakage = requirement_frames
        configurations = sorted(
            set(control["hrir_configuration"]).intersection(
                leakage["hrir_configuration"]
            )
        )
        for label in configurations:
            slug = _configuration_slug(label)
            outputs.extend(
                _save(
                    _plot_control_path_mbstoi(control, label),
                    figures_dir / f"control_path_mbstoi_{slug}",
                    normalized_formats,
                    overwrite,
                )
            )
            outputs.extend(
                _save(
                    _plot_separator_sdr_mbstoi(leakage, label),
                    figures_dir / f"separator_sdr_mbstoi_{slug}",
                    normalized_formats,
                    overwrite,
                )
            )

    haspi_frames = _haspi_frames(run_dir)
    haspi_configurations = sorted(
        {
            str(value)
            for frame in haspi_frames.values()
            for value in frame["hrir_configuration"].dropna().unique()
        }
    )
    for label in haspi_configurations:
        slug = _configuration_slug(label)
        if "separator" in haspi_frames:
            outputs.extend(
                _save(
                    _plot_haspi_separator_benefit(haspi_frames["separator"], label),
                    figures_dir / f"haspi_separator_benefit_{slug}",
                    normalized_formats,
                    overwrite,
                )
            )
        if "control" in haspi_frames:
            outputs.extend(
                _save(
                    _plot_haspi_control_delay(haspi_frames["control"], label),
                    figures_dir / f"haspi_control_delay_{slug}",
                    normalized_formats,
                    overwrite,
                )
            )
    return outputs
