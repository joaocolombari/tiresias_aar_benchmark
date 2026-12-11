from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from .models import (
    AttentionConfig,
    AudioConfig,
    BenchmarkConfig,
    HrirConfiguration,
    HaspiRequirementsConfig,
    NetworkCheckpoint,
    NetworksConfig,
    OracleCondition,
    SpatialConfig,
    SpatialEnvelopeConfig,
    SigmaIntelligibilityConfig,
    SigmaRobustnessConfig,
    SystemRequirementsConfig,
)


class ConfigError(ValueError):
    pass


def _mapping(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{name} must be a mapping")
    return value


def _positive(value: Any, name: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ConfigError(f"{name} must be finite and positive")
    return number


# Engine blocks sharing the sigma-robustness implementation; all but the first
# write into a subdirectory of the run named after the block.
ROBUSTNESS_STUDIES = ("sigma_robustness", "impairment_surface", "delay_surface", "gain_sweep")


# Delay grids may be given in samples at audio.sample_rate_hz (no rounding):
# block key in samples -> key in ms that the parsers read.
DELAY_SAMPLE_KEYS = {"estimate_delays_samples": "estimate_delays_ms", "delay_samples": "delay_ms"}


def _delays_in_samples_to_ms(raw: Any) -> Any:
    """Rewrite every *_samples delay grid of the YAML into its ms key (exact sample counts)."""
    if not isinstance(raw, dict):
        return raw
    rate = float((raw.get("audio") or {}).get("sample_rate_hz", 0) or 0)
    for name, block in raw.items():
        if not isinstance(block, dict):
            continue
        for samples_key, ms_key in DELAY_SAMPLE_KEYS.items():
            if samples_key not in block:
                continue
            if ms_key in block:
                raise ConfigError(f"{name}: give {samples_key} or {ms_key}, not both")
            if rate <= 0:
                raise ConfigError(f"{name}.{samples_key} needs audio.sample_rate_hz")
            values = block.pop(samples_key)
            if not isinstance(values, list) or any(int(v) != v or v < 0 for v in values):
                raise ConfigError(f"{name}.{samples_key} must be a list of non-negative integers")
            block[ms_key] = [int(v) * 1000.0 / rate for v in values]
    return raw


def load_config(path: str | Path) -> BenchmarkConfig:
    config = _load_config(path)
    raw = _delays_in_samples_to_ms(yaml.safe_load(Path(path).resolve().read_text(encoding="utf-8")) or {})
    blocks = {}
    for name in ROBUSTNESS_STUDIES:
        blocks[name] = _parse_sigma_robustness(
            _mapping(raw.get(name, {}), name),
            config.system_requirements,
            config.spatial_envelope.source_separations_deg,
            config.audio.segment_duration_s,
        )
    blocks["networks"] = _parse_networks(_mapping(raw.get("networks", {}), "networks"),
                                         Path(path).resolve().parent)
    return replace(config, **blocks)


PRECISIONS = ("fp32", "fp16", "int8")


def _parse_networks(raw: dict[str, Any], base: Path) -> NetworksConfig:
    if not raw or not raw.get("enabled", False):
        return NetworksConfig()
    resolve = lambda value: (base / Path(str(value))).resolve()  # noqa: E731
    repository = resolve(raw.get("repository", ""))
    checkpoints = []
    for row in raw.get("checkpoints", []):
        row = _mapping(row, "networks.checkpoints[]")
        if not {"name", "path", "sha256"} <= set(row):
            raise ConfigError("networks.checkpoints entries need name, path and sha256")
        checkpoints.append(NetworkCheckpoint(str(row["name"]), repository / str(row["path"]),
                                             str(row["sha256"]).lower()))
    if not checkpoints:
        raise ConfigError("networks.enabled requires at least one checkpoint")
    floats = lambda key, default: tuple(float(v) for v in raw.get(key, default))  # noqa: E731
    settings = NetworksConfig(
        enabled=True, repository=repository, expected_commit=str(raw.get("expected_commit", "")),
        checkpoints=tuple(checkpoints),
        speech_styles=tuple(str(v) for v in raw.get("speech_styles", ["regular"])),
        pairs_per_style=int(raw.get("pairs_per_style", 6)),
        evaluation_duration_s=float(raw.get("evaluation_duration_s", 4.0)),
        source_separations_deg=floats("source_separations_deg", [20, 60, 120]),
        interferer_sides=tuple(int(v) for v in raw.get("interferer_sides", [-1, 1])),
        target_offsets_deg=floats("target_offsets_deg", [0]),
        haspi_separations_deg=floats("haspi_separations_deg", []),
        precisions=tuple(str(v) for v in raw.get("precisions", list(PRECISIONS))),
        interferer_stream=str(raw.get("interferer_stream", "residual")),
        timing_repeats=int(raw.get("timing_repeats", 5)),
        workers=int(raw.get("workers", 0)),
    )
    if settings.precisions[:1] != ("fp32",) or not set(settings.precisions) <= set(PRECISIONS):
        raise ConfigError(f"networks.precisions must start with fp32 and use {PRECISIONS}")
    if settings.interferer_stream not in {"residual", "none"}:
        raise ConfigError("networks.interferer_stream must be residual or none")
    if 0.0 not in settings.target_offsets_deg:
        raise ConfigError("networks.target_offsets_deg must include 0")
    if not set(settings.haspi_separations_deg) <= set(settings.source_separations_deg):
        raise ConfigError("networks.haspi_separations_deg must be a subset of source_separations_deg")
    return settings


def _load_config(path: str | Path) -> BenchmarkConfig:
    config_path = Path(path).resolve()
    raw = _delays_in_samples_to_ms(yaml.safe_load(config_path.read_text(encoding="utf-8")))
    root = _mapping(raw, "configuration")
    paths = _mapping(root.get("paths"), "paths")
    audio = _mapping(root.get("audio"), "audio")
    speech = _mapping(root.get("speech"), "speech")
    spatial = _mapping(root.get("spatial"), "spatial")
    attention = _mapping(root.get("attention"), "attention")
    oracles = _mapping(root.get("oracles"), "oracles")
    envelope = _mapping(root.get("spatial_envelope"), "spatial_envelope")
    intelligibility = _mapping(
        root.get("sigma_intelligibility", {}), "sigma_intelligibility"
    )
    requirements = _mapping(
        root.get("system_requirements", {}), "system_requirements"
    )
    haspi = _mapping(root.get("haspi_requirements", {}), "haspi_requirements")

    direction = str(spatial.get("positive_azimuth_direction", "")).lower()
    if direction not in {"left", "right"}:
        raise ConfigError("spatial.positive_azimuth_direction must be left or right")

    receivers = tuple(int(x) for x in spatial.get("receiver_indices", []))
    if len(receivers) != 2 or min(receivers) < 0 or receivers[0] == receivers[1]:
        raise ConfigError("spatial.receiver_indices must contain two distinct indices")

    geometries = tuple(tuple(float(v) for v in pair) for pair in spatial.get("geometries_deg", []))
    if not geometries or any(len(pair) != 2 or pair[0] == pair[1] for pair in geometries):
        raise ConfigError("spatial.geometries_deg must contain distinct source-angle pairs")

    speaker_counts = {str(k): int(v) for k, v in _mapping(speech.get("speakers"), "speech.speakers").items()}
    scene_counts = {str(k): int(v) for k, v in _mapping(speech.get("scenes"), "speech.scenes").items()}
    expected_splits = {"train", "validation", "test"}
    if set(speaker_counts) != expected_splits or set(scene_counts) != expected_splits:
        raise ConfigError("speech speakers and scenes must define train, validation and test")
    if any(v < 2 for v in speaker_counts.values()) or any(v < 1 for v in scene_counts.values()):
        raise ConfigError("each split needs at least two speakers and one scene")

    conditions: list[OracleCondition] = []
    names: set[str] = set()
    delay_grid = oracles.get("delay_ms")
    leakage_grid = oracles.get("leakage_sdr_db")
    if delay_grid is not None or leakage_grid is not None:
        if not isinstance(delay_grid, list) or not isinstance(leakage_grid, list):
            raise ConfigError("oracles.delay_ms and oracles.leakage_sdr_db must both be lists")
        delays = sorted({float(value) for value in delay_grid})
        leakages = sorted({float(value) for value in leakage_grid}, reverse=True)
        if not delays or any(value < 0 or not math.isfinite(value) for value in delays):
            raise ConfigError("oracles.delay_ms contains an invalid value")
        if not leakages or any(not (math.isinf(value) or value >= 0) for value in leakages):
            raise ConfigError("oracles.leakage_sdr_db contains an invalid value")
        conditions.append(OracleCondition("UNPROC", 0.0, math.inf))
        names.add("UNPROC")
        for delay_ms in delays:
            for leakage_db in leakages:
                leakage_name = "INF" if math.isinf(leakage_db) else f"{leakage_db:g}"
                name = "ORACLE0" if delay_ms == 0 and math.isinf(leakage_db) else (
                    f"ORACLE-T{delay_ms:g}-L{leakage_name}"
                )
                if name not in names:
                    conditions.append(OracleCondition(name, delay_ms, leakage_db))
                    names.add(name)
    else:
        for item in oracles.get("conditions", []):
            row = _mapping(item, "oracle condition")
            name = str(row.get("name", "")).strip().upper()
            if not name or name in names:
                raise ConfigError("oracle condition names must be non-empty and unique")
            delay_ms = float(row.get("delay_ms", 0.0))
            leakage_db = float(row.get("leakage_db", math.inf))
            if delay_ms < 0 or not math.isfinite(delay_ms):
                raise ConfigError(f"invalid delay for {name}")
            if not (math.isinf(leakage_db) or leakage_db >= 0):
                raise ConfigError(f"invalid leakage for {name}")
            conditions.append(OracleCondition(name, delay_ms, leakage_db))
            names.add(name)
    if "UNPROC" not in names or "ORACLE0" not in names:
        raise ConfigError("oracles.conditions must include UNPROC and ORACLE0")

    head_yaw_mode = str(attention.get("head_yaw_mode", "fixed")).lower()
    if head_yaw_mode not in {"fixed", "source_a"}:
        raise ConfigError("attention.head_yaw_mode must be fixed or source_a")

    base = config_path.parent
    resolve = lambda value: (base / Path(str(value))).resolve() if not Path(str(value)).is_absolute() else Path(str(value))
    hrir_configurations: list[HrirConfiguration] = []
    for item in envelope.get("hrir_configurations", []):
        row = _mapping(item, "spatial_envelope.hrir_configuration")
        receiver_indices = tuple(int(value) for value in row.get("receiver_indices", []))
        if len(receiver_indices) != 2 or receiver_indices[0] == receiver_indices[1] or min(receiver_indices) < 0:
            raise ConfigError("each envelope receiver_indices must contain two distinct indices")
        hats = str(row.get("hats", "")).strip()
        microphone = str(row.get("microphone", "")).strip()
        if not hats or not microphone:
            raise ConfigError("each HRIR configuration needs hats and microphone names")
        groups = tuple(row.get("comparison_groups", ["cross_hats_intra"]))
        if not groups or set(groups) - {"cross_hats_intra", "hbk_microphone"}:
            raise ConfigError("comparison_groups must use cross_hats_intra and/or hbk_microphone")
        if "cross_hats_intra" in groups and "bte" in microphone.lower():
            raise ConfigError("BTE cannot enter cross_hats_intra; use hbk_microphone")
        hrir_configurations.append(
            HrirConfiguration(
                hats=hats,
                microphone=microphone,
                sofa_path=resolve(row.get("sofa_path")),
                receiver_indices=receiver_indices,
                comparison_groups=groups,
            )
        )
    if not hrir_configurations:
        raise ConfigError("spatial_envelope.hrir_configurations cannot be empty")
    if len({h.label for h in hrir_configurations}) != len(hrir_configurations):
        raise ConfigError("HRIR labels must be unique.")

    centers = tuple(float(value) for value in envelope.get("scene_centers_deg", []))
    separations = tuple(float(value) for value in envelope.get("source_separations_deg", []))
    sigmas = tuple(float(value) for value in envelope.get("sigma_values_deg", []))
    azimuth_range = tuple(float(value) for value in envelope.get("source_azimuth_range_deg", []))
    if not centers or not separations or any(value <= 0 for value in separations):
        raise ConfigError("spatial envelope needs centers and positive separations")
    if not sigmas or any(value <= 0 for value in sigmas):
        raise ConfigError("spatial envelope sigma values must be positive")
    if len(azimuth_range) != 2 or azimuth_range[0] >= azimuth_range[1]:
        raise ConfigError("spatial envelope azimuth range must be [minimum, maximum]")

    intelligibility_enabled = bool(intelligibility.get("enabled", False))
    speech_styles = tuple(
        str(value).strip().lower()
        for value in intelligibility.get(
            "speech_styles",
            ["regular", "loud", "whisper", "slow", "fast", "lowpitch", "highpitch"],
        )
    )
    pairs_per_style = int(intelligibility.get("pairs_per_style", 3))
    head_angle_step_deg = float(intelligibility.get("head_angle_step_deg", 4.0))
    interferer_sides = tuple(
        int(value) for value in intelligibility.get("interferer_sides", [-1, 1])
    )
    candidate_mode = str(
        intelligibility.get("candidate_mode", "coarse_to_fine")
    ).strip().lower()
    coarse_sigma_step_deg = float(intelligibility.get("coarse_sigma_step_deg", 4.0))
    refinement_radius_deg = float(intelligibility.get("refinement_radius_deg", 4.0))
    geometric_top_k = int(intelligibility.get("geometric_top_k", 3))
    fixed_sigma_values = tuple(
        float(value) for value in intelligibility.get("fixed_sigma_values_deg", [])
    )
    evaluation_duration_s = float(
        intelligibility.get("evaluation_duration_s", audio.get("segment_duration_s"))
    )
    grid_coarseness = int(intelligibility.get("mbstoi_grid_coarseness", 10))
    equivalence_margin = float(
        intelligibility.get("practical_equivalence_margin", 0.01)
    )
    bootstrap_samples = int(intelligibility.get("bootstrap_samples", 5000))
    bootstrap_seed = int(intelligibility.get("bootstrap_seed", root.get("seed")))
    convergence_enabled = bool(intelligibility.get("convergence_enabled", True))
    convergence_separation_deg = float(
        intelligibility.get("convergence_separation_deg", 60.0)
    )
    convergence_pair_count = int(intelligibility.get("convergence_pair_count", 3))
    convergence_head_step = float(
        intelligibility.get("convergence_head_angle_step_deg", 2.0)
    )
    convergence_tolerance = float(
        intelligibility.get("convergence_mbstoi_tolerance", 0.005)
    )
    workers = int(intelligibility.get("workers", 0))
    if not speech_styles or any(not value for value in speech_styles):
        raise ConfigError("sigma_intelligibility.speech_styles cannot be empty")
    if pairs_per_style < 1 or head_angle_step_deg <= 0:
        raise ConfigError("sigma intelligibility pairs and head-angle step must be positive")
    if set(interferer_sides) - {-1, 1} or not interferer_sides:
        raise ConfigError("sigma_intelligibility.interferer_sides may contain only -1 and 1")
    if candidate_mode not in {"all", "geometric_top_k", "coarse_to_fine"}:
        raise ConfigError(
            "sigma_intelligibility.candidate_mode must be all, geometric_top_k "
            "or coarse_to_fine"
        )
    if coarse_sigma_step_deg <= 0 or refinement_radius_deg < 0:
        raise ConfigError("coarse sigma step must be positive and refinement radius non-negative")
    if geometric_top_k < 1:
        raise ConfigError("sigma_intelligibility.geometric_top_k must be positive")
    if any(value not in sigmas for value in fixed_sigma_values):
        raise ConfigError("fixed sigma values must also appear in spatial_envelope.sigma_values_deg")
    if not 0 < evaluation_duration_s <= float(audio.get("segment_duration_s")):
        raise ConfigError("sigma intelligibility duration must be positive and no longer than the audio segment")
    if grid_coarseness < 1 or equivalence_margin < 0:
        raise ConfigError("invalid MBSTOI grid coarseness or practical-equivalence margin")
    if bootstrap_samples < 100 or workers < 0:
        raise ConfigError("bootstrap_samples must be at least 100 and workers cannot be negative")
    if convergence_separation_deg not in separations:
        raise ConfigError("convergence separation must appear in source_separations_deg")
    if (
        convergence_pair_count < 1
        or convergence_pair_count > pairs_per_style
        or convergence_head_step <= 0
        or convergence_tolerance < 0
    ):
        raise ConfigError("invalid sigma-intelligibility convergence settings")

    requirements_enabled = bool(requirements.get("enabled", False))
    requirement_styles = tuple(
        str(value).strip().lower()
        for value in requirements.get("speech_styles", ["regular"])
    )
    requirement_pairs = int(requirements.get("pairs_per_style", 1))
    requirement_pair_selection_mode = str(
        requirements.get("pair_selection_mode", "reuse_sigma_validation")
    ).strip().lower()
    requirement_duration = float(
        requirements.get("evaluation_duration_s", audio.get("segment_duration_s"))
    )
    requirement_separations = tuple(
        float(value)
        for value in requirements.get("source_separations_deg", separations)
    )
    requirement_sigma_policy = str(
        requirements.get("sigma_policy", "analytical_circular")
    ).strip().lower()
    sigma_ratio = float(requirements.get("sigma_to_separation_ratio", 0.4))
    requirement_sides = tuple(
        int(value) for value in requirements.get("interferer_sides", [-1, 1])
    )
    control_delays = tuple(
        sorted({float(value) for value in requirements.get("control_delays_ms", [0, 20, 40, 80, 120, 160, 200])})
    )
    angular_velocities = tuple(
        sorted({float(value) for value in requirements.get("angular_velocities_deg_s", [30, 60, 120])})
    )
    separator_sdr_candidate_mode = str(
        requirements.get("separator_sdr_candidate_mode", "coarse_to_fine")
    ).strip().lower()
    requirement_leakages = tuple(
        sorted(
            {float(value) for value in requirements.get("leakage_sdr_db", [math.inf, 40, 30, 20, 15, 10, 5, 0])},
            key=lambda value: (not math.isinf(value), -value),
        )
    )
    coarse_requirement_leakages = tuple(
        sorted(
            {
                float(value)
                for value in requirements.get(
                    "coarse_leakage_sdr_db", [math.inf, 40, 30, 20, 10, 0]
                )
            },
            key=lambda value: (not math.isinf(value), -value),
        )
    )
    dynamic_hrir_step = float(requirements.get("dynamic_hrir_step_deg", 2.0))
    requirement_bootstrap_samples = int(
        requirements.get("bootstrap_samples", bootstrap_samples)
    )
    requirement_bootstrap_seed = int(
        requirements.get("bootstrap_seed", bootstrap_seed)
    )
    requirement_workers = int(requirements.get("workers", 0))
    if not requirement_styles or any(not value for value in requirement_styles):
        raise ConfigError("system_requirements.speech_styles cannot be empty")
    if requirement_pairs < 1:
        raise ConfigError("system_requirements.pairs_per_style must be positive")
    if requirement_pair_selection_mode not in {
        "reuse_sigma_validation",
        "speaker_disjoint",
    }:
        raise ConfigError(
            "system_requirements.pair_selection_mode must be reuse_sigma_validation or speaker_disjoint"
        )
    if requirements_enabled and intelligibility_enabled:
        if requirement_styles != speech_styles:
            raise ConfigError(
                "sigma_intelligibility and system_requirements must use the same "
                "speech-style repetitions"
            )
    if not 0 < requirement_duration <= float(audio.get("segment_duration_s")):
        raise ConfigError("system-requirements duration must fit within the audio segment")
    if not requirement_separations or any(value <= 0 for value in requirement_separations):
        raise ConfigError("system-requirements separations must be positive")
    if any(value not in separations for value in requirement_separations):
        raise ConfigError("system-requirements separations must appear in spatial_envelope")
    if sigma_ratio <= 0 or dynamic_hrir_step <= 0:
        raise ConfigError("system-requirements sigma ratio and HRIR step must be positive")
    if requirement_sigma_policy != "analytical_circular":
        raise ConfigError(
            "The operational sigma policy is analytical_circular; alternative widths belong in validation."
        )
    if set(requirement_sides) - {-1, 1} or not requirement_sides:
        raise ConfigError("system_requirements.interferer_sides may contain only -1 and 1")
    if not control_delays or any(value < 0 or not math.isfinite(value) for value in control_delays):
        raise ConfigError("system-requirements control delays must be finite and non-negative")
    if 0.0 not in control_delays:
        raise ConfigError("system-requirements control delays must include zero")
    if not angular_velocities or any(value <= 0 or not math.isfinite(value) for value in angular_velocities):
        raise ConfigError("system-requirements angular velocities must be finite and positive")
    if not requirement_leakages or any(
        not (math.isinf(value) or value >= 0) for value in requirement_leakages
    ):
        raise ConfigError("system-requirements leakage SDR values are invalid")
    if not any(math.isinf(value) for value in requirement_leakages):
        raise ConfigError("system-requirements leakage SDR must include infinity")
    if separator_sdr_candidate_mode not in {"all", "coarse_to_fine"}:
        raise ConfigError(
            "system_requirements.separator_sdr_candidate_mode must be all or coarse_to_fine"
        )
    if not coarse_requirement_leakages or any(
        value not in requirement_leakages for value in coarse_requirement_leakages
    ):
        raise ConfigError(
            "system_requirements.coarse_leakage_sdr_db must be a non-empty subset of leakage_sdr_db"
        )
    if requirement_bootstrap_samples < 100:
        raise ConfigError("system-requirements bootstrap_samples must be at least 100")
    if requirement_workers < 0:
        raise ConfigError("system-requirements workers cannot be negative")

    haspi_enabled = bool(haspi.get("enabled", False))
    haspi_profiles = tuple(
        str(value).strip().upper()
        for value in haspi.get("profiles", ["NH", "N1", "N3", "N5", "S1", "S2"])
    )
    if not haspi_profiles or any(not value for value in haspi_profiles):
        raise ConfigError("haspi_requirements.profiles cannot be empty")
    haspi_level_variants = tuple(str(v) for v in haspi.get("level_variants", ["raw", "A", "B"]))
    if "raw" not in haspi_level_variants or set(haspi_level_variants) - {"raw", "A", "B"} or len(
            set(haspi_level_variants)) != len(haspi_level_variants):
        raise ConfigError("haspi_requirements.level_variants: unique values of raw, A, B including raw")
    if len(set(haspi_profiles)) != len(haspi_profiles):
        raise ConfigError("haspi_requirements.profiles must be unique")
    presentation_level = float(haspi.get("presentation_level_db_spl", 65.0))
    if not math.isfinite(presentation_level):
        raise ConfigError("haspi_requirements.presentation_level_db_spl must be finite")
    haspi_bootstrap_samples = int(
        haspi.get("bootstrap_samples", requirement_bootstrap_samples)
    )
    haspi_bootstrap_seed = int(
        haspi.get("bootstrap_seed", requirement_bootstrap_seed + 1)
    )
    haspi_workers = int(haspi.get("workers", 0))
    haspi_estimate_delays = tuple(sorted({float(v) for v in haspi.get("estimate_delays_ms", [])}))
    if haspi_estimate_delays and (0.0 not in haspi_estimate_delays or any(
            v < 0 or not math.isfinite(v) for v in haspi_estimate_delays)):
        raise ConfigError("haspi_requirements.estimate_delays_ms must be finite, non-negative and include 0")
    haspi_gain_sweep_gains = tuple(sorted({float(v) for v in haspi.get("gain_sweep_gains_db", [])}))
    if any(not (math.isfinite(v) and v > 0) for v in haspi_gain_sweep_gains):
        raise ConfigError("haspi_requirements.gain_sweep_gains_db must be finite and positive")
    if haspi_bootstrap_samples < 100:
        raise ConfigError("haspi_requirements.bootstrap_samples must be at least 100")
    if haspi_workers < 0:
        raise ConfigError("haspi_requirements.workers cannot be negative")
    audiogram_csv = resolve(
        haspi.get(
            "audiogram_csv",
            "../src/aar_benchmark/resources/bisgaard_2010_audiograms.csv",
        )
    )
    haspi_separations = tuple(
        float(value)
        for value in haspi.get(
            "source_separations_deg", [30, 60, 90, 120, 180]
        )
    )
    haspi_control_delays = tuple(
        float(value)
        for value in haspi.get("control_delays_ms", [0, 20, 40])
    )
    haspi_velocities = tuple(
        float(value)
        for value in haspi.get("angular_velocities_deg_s", [30, 60, 120])
    )
    haspi_sdr = tuple(
        sorted(
            {
                float(value)
                for value in haspi.get(
                    "separator_sdr_db", [math.inf, 20, 10, 5, 0]
                )
            },
            key=lambda value: (not math.isinf(value), -value),
        )
    )
    if haspi_enabled and (not haspi_separations or any(
        value not in requirement_separations for value in haspi_separations
    )):
        raise ConfigError(
            "haspi_requirements.source_separations_deg must be a non-empty "
            "subset of system_requirements"
        )
    if haspi_enabled and (not haspi_control_delays or any(
        value not in control_delays for value in haspi_control_delays
    )):
        raise ConfigError(
            "haspi_requirements.control_delays_ms must be a non-empty subset "
            "of system_requirements"
        )
    if haspi_enabled and (not haspi_velocities or any(
        value not in angular_velocities for value in haspi_velocities
    )):
        raise ConfigError(
            "haspi_requirements.angular_velocities_deg_s must be a non-empty "
            "subset of system_requirements"
        )
    if haspi_enabled and (not haspi_sdr or any(
        value not in requirement_leakages for value in haspi_sdr
    )):
        raise ConfigError(
            "haspi_requirements.separator_sdr_db must be a non-empty subset "
            "of system_requirements"
        )
    return BenchmarkConfig(
        experiment_id=str(root.get("experiment_id", "")).strip(),
        seed=int(root.get("seed")),
        ears_root=resolve(paths.get("ears_root")),
        mmhr_sofa=resolve(paths.get("mmhr_sofa")),
        output_root=resolve(paths.get("output_root", "outputs")),
        audio=AudioConfig(
            sample_rate_hz=int(_positive(audio.get("sample_rate_hz"), "audio.sample_rate_hz")),
            segment_duration_s=_positive(audio.get("segment_duration_s"), "audio.segment_duration_s"),
            source_rms_dbfs=float(audio.get("source_rms_dbfs")),
        ),
        speaker_counts=speaker_counts,
        segments_per_speaker=int(_positive(speech.get("segments_per_speaker"), "speech.segments_per_speaker")),
        scene_counts=scene_counts,
        spatial=SpatialConfig(receivers, float(spatial.get("elevation_deg", 0.0)), direction, geometries),
        attention=AttentionConfig(
            head_yaw_mode=head_yaw_mode,
            head_yaw_deg=float(attention.get("head_yaw_deg", 0.0)),
            sigma_deg=_positive(attention.get("sigma_deg"), "attention.sigma_deg"),
            maximum_gain_db=float(attention.get("maximum_gain_db")),
        ),
        oracle_conditions=tuple(conditions),
        spatial_envelope=SpatialEnvelopeConfig(
            hrir_configurations=tuple(hrir_configurations),
            scene_centers_deg=centers,
            source_separations_deg=separations,
            source_azimuth_range_deg=(azimuth_range[0], azimuth_range[1]),
            sigma_values_deg=sigmas,
        ),
        frozen_manifest=resolve(speech["frozen_manifest"]) if speech.get("frozen_manifest") else None,
        sigma_intelligibility=SigmaIntelligibilityConfig(
            enabled=intelligibility_enabled,
            speech_styles=speech_styles,
            pairs_per_style=pairs_per_style,
            head_angle_step_deg=head_angle_step_deg,
            interferer_sides=interferer_sides,
            candidate_mode=candidate_mode,
            coarse_sigma_step_deg=coarse_sigma_step_deg,
            refinement_radius_deg=refinement_radius_deg,
            geometric_top_k=geometric_top_k,
            fixed_sigma_values_deg=fixed_sigma_values,
            evaluation_duration_s=evaluation_duration_s,
            mbstoi_grid_coarseness=grid_coarseness,
            practical_equivalence_margin=equivalence_margin,
            bootstrap_samples=bootstrap_samples,
            bootstrap_seed=bootstrap_seed,
            convergence_enabled=convergence_enabled,
            convergence_separation_deg=convergence_separation_deg,
            convergence_pair_count=convergence_pair_count,
            convergence_head_angle_step_deg=convergence_head_step,
            convergence_mbstoi_tolerance=convergence_tolerance,
            workers=workers,
        ),
        system_requirements=SystemRequirementsConfig(
            enabled=requirements_enabled,
            speech_styles=requirement_styles,
            pairs_per_style=requirement_pairs,
            pair_selection_mode=requirement_pair_selection_mode,
            evaluation_duration_s=requirement_duration,
            source_separations_deg=requirement_separations,
            sigma_policy=requirement_sigma_policy,
            sigma_to_separation_ratio=sigma_ratio,
            interferer_sides=requirement_sides,
            control_delays_ms=control_delays,
            angular_velocities_deg_s=angular_velocities,
            separator_sdr_candidate_mode=separator_sdr_candidate_mode,
            coarse_leakage_sdr_db=coarse_requirement_leakages,
            leakage_sdr_db=requirement_leakages,
            dynamic_hrir_step_deg=dynamic_hrir_step,
            bootstrap_samples=requirement_bootstrap_samples,
            bootstrap_seed=requirement_bootstrap_seed,
            workers=requirement_workers,
            complete_cycles=bool(requirements.get("complete_cycles", False)),
        ),
        haspi_requirements=HaspiRequirementsConfig(
            enabled=haspi_enabled,
            audiogram_csv=audiogram_csv,
            profiles=haspi_profiles,
            presentation_level_db_spl=presentation_level,
            source_separations_deg=haspi_separations,
            control_delays_ms=haspi_control_delays,
            angular_velocities_deg_s=haspi_velocities,
            separator_sdr_db=haspi_sdr,
            bootstrap_samples=haspi_bootstrap_samples,
            bootstrap_seed=haspi_bootstrap_seed,
            workers=haspi_workers,
            estimate_delays_ms=haspi_estimate_delays,
            gain_sweep_gains_db=haspi_gain_sweep_gains,
            level_variants=haspi_level_variants,
        ),
    )


def _parse_sigma_robustness(
    raw: dict[str, Any],
    requirements: SystemRequirementsConfig,
    separations: tuple[float, ...],
    duration_limit: float,
) -> SigmaRobustnessConfig:
    """Joint estimate-delay x leakage study of the analytical sigma policy."""
    def floats(key: str, default: tuple[float, ...]) -> tuple[float, ...]:
        return tuple(float(v) for v in raw.get(key, list(default)))

    defaults = SigmaRobustnessConfig()
    settings = SigmaRobustnessConfig(
        enabled=bool(raw.get("enabled", False)),
        speech_styles=tuple(str(v).strip().lower() for v in raw.get(
            "speech_styles", list(requirements.speech_styles))),
        pairs_per_style=int(raw.get("pairs_per_style", requirements.pairs_per_style)),
        pair_selection_mode=str(raw.get(
            "pair_selection_mode", requirements.pair_selection_mode)).strip().lower(),
        evaluation_duration_s=float(raw.get(
            "evaluation_duration_s", min(defaults.evaluation_duration_s, duration_limit))),
        source_separations_deg=floats("source_separations_deg", defaults.source_separations_deg),
        head_angle_step_deg=float(raw.get("head_angle_step_deg", defaults.head_angle_step_deg)),
        head_angle_mode=str(raw.get("head_angle_mode", defaults.head_angle_mode)).strip().lower(),
        interferer_sides=tuple(int(v) for v in raw.get("interferer_sides", [-1, 1])),
        estimate_delays_ms=tuple(sorted(set(floats("estimate_delays_ms", defaults.estimate_delays_ms)))),
        leakage_sdr_db=tuple(sorted(set(floats("leakage_sdr_db", defaults.leakage_sdr_db)),
                                    key=lambda v: (not math.isinf(v), -v))),
        sigma_multipliers=tuple(sorted(set(floats("sigma_multipliers", defaults.sigma_multipliers)))),
        maximum_gains_db=tuple(sorted(set(floats("maximum_gains_db", defaults.maximum_gains_db)))),
        sigma_values_deg=tuple(sorted(set(floats("sigma_values_deg", defaults.sigma_values_deg)))),
        include_reinforcement_only=bool(raw.get("include_reinforcement_only", False)),
        practical_margin=float(raw.get("practical_margin", defaults.practical_margin)),
        bootstrap_samples=int(raw.get("bootstrap_samples", requirements.bootstrap_samples)),
        bootstrap_seed=int(raw.get("bootstrap_seed", defaults.bootstrap_seed)),
        workers=int(raw.get("workers", 0)),
    )
    if not settings.enabled:
        return settings
    if settings.pairs_per_style < 1 or not settings.speech_styles:
        raise ConfigError("sigma_robustness needs speech styles and at least one dyad")
    if settings.pair_selection_mode not in {"reuse_sigma_validation", "speaker_disjoint"}:
        raise ConfigError("sigma_robustness.pair_selection_mode is invalid")
    if not 0 < settings.evaluation_duration_s <= duration_limit:
        raise ConfigError("sigma_robustness duration must fit within the audio segment")
    if not settings.source_separations_deg or any(v not in separations for v in settings.source_separations_deg):
        raise ConfigError("sigma_robustness separations must appear in spatial_envelope")
    if settings.head_angle_step_deg <= 0:
        raise ConfigError("sigma_robustness.head_angle_step_deg must be positive")
    if settings.head_angle_mode not in {"integrate", "target"}:
        raise ConfigError("sigma_robustness.head_angle_mode must be 'integrate' or 'target'")
    if set(settings.interferer_sides) - {-1, 1} or not settings.interferer_sides:
        raise ConfigError("sigma_robustness.interferer_sides may contain only -1 and 1")
    if 0.0 not in settings.estimate_delays_ms or any(
            v < 0 or not math.isfinite(v) for v in settings.estimate_delays_ms):
        raise ConfigError("sigma_robustness.estimate_delays_ms must be finite, non-negative and include 0")
    if not any(math.isinf(v) for v in settings.leakage_sdr_db) or any(
            not (math.isinf(v) or v >= 0) for v in settings.leakage_sdr_db):
        raise ConfigError("sigma_robustness.leakage_sdr_db must include .inf and be non-negative")
    if 1.0 not in settings.sigma_multipliers or any(v <= 0 for v in settings.sigma_multipliers):
        raise ConfigError("sigma_robustness.sigma_multipliers must be positive and include 1.0")
    # A single multiplier (1.0) evaluates only the analytical policy, e.g. for a
    # gain-ceiling study; the width ranking is then trivial.
    if any(not (math.isfinite(v) and v > 0) for v in settings.sigma_values_deg):
        raise ConfigError("sigma_robustness.sigma_values_deg must be finite and positive")
    if any(not (math.isfinite(v) and v > 0) for v in settings.maximum_gains_db):
        raise ConfigError("sigma_robustness.maximum_gains_db must be finite and positive "
                          "(G = 0 dB is UNPROC and is always evaluated)")
    for legacy in ("reinforcement_scales", "reference_alignments"):
        if legacy in raw:
            raise ConfigError(f"sigma_robustness.{legacy} was removed; sweep maximum_gains_db and "
                              "use the direct-path MBSTOI reference")
    if settings.practical_margin <= 0 or settings.bootstrap_samples < 100:
        raise ConfigError("sigma_robustness margin and bootstrap samples must be positive")
    return settings


def validate_paths(config: BenchmarkConfig) -> list[str]:
    errors: list[str] = []
    if not config.experiment_id:
        errors.append("experiment_id is empty")
    if not config.ears_root.is_dir():
        errors.append(f"EARS directory not found: {config.ears_root}")
    else:
        eligible_speakers = 0
        for speaker in config.ears_root.iterdir():
            if not speaker.is_dir() or speaker.name.startswith("."):
                continue
            audio_count = sum(
                1
                for path in speaker.rglob("*")
                if path.is_file() and path.suffix.lower() in {".wav", ".flac"}
            )
            if audio_count >= config.segments_per_speaker:
                eligible_speakers += 1
        required_speakers = sum(config.speaker_counts.values())
        if eligible_speakers < required_speakers:
            errors.append(
                f"EARS has {eligible_speakers} eligible speakers; {required_speakers} required"
            )
    if not config.mmhr_sofa.is_file():
        errors.append(f"MMHR-HRIR SOFA file not found: {config.mmhr_sofa}")
    if (
        config.haspi_requirements.enabled
        and not config.haspi_requirements.audiogram_csv.is_file()
    ):
        errors.append(
            "Bisgaard audiogram table not found: "
            f"{config.haspi_requirements.audiogram_csv}"
        )
    for hrir in config.spatial_envelope.hrir_configurations:
        if not hrir.sofa_path.is_file():
            errors.append(f"MMHR-HRIR SOFA file not found: {hrir.sofa_path}")
    return list(dict.fromkeys(errors))
