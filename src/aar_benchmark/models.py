from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class AudioConfig:
    sample_rate_hz: int
    segment_duration_s: float
    source_rms_dbfs: float


@dataclass(frozen=True)
class SpatialConfig:
    receiver_indices: tuple[int, int]
    elevation_deg: float
    positive_azimuth_direction: str
    geometries_deg: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class AttentionConfig:
    head_yaw_mode: str
    head_yaw_deg: float
    sigma_deg: float
    maximum_gain_db: float


@dataclass(frozen=True)
class OracleCondition:
    name: str
    delay_ms: float
    leakage_db: float


@dataclass(frozen=True)
class HrirConfiguration:
    hats: str
    microphone: str
    sofa_path: Path
    receiver_indices: tuple[int, int]
    comparison_groups: tuple[str, ...] = ("cross_hats_intra",)

    @property
    def label(self) -> str:
        return f"{self.hats}:{self.microphone}"


@dataclass(frozen=True)
class SpatialEnvelopeConfig:
    hrir_configurations: tuple[HrirConfiguration, ...]
    scene_centers_deg: tuple[float, ...]
    source_separations_deg: tuple[float, ...]
    source_azimuth_range_deg: tuple[float, float]
    sigma_values_deg: tuple[float, ...]


@dataclass(frozen=True)
class SigmaIntelligibilityConfig:
    enabled: bool
    speech_styles: tuple[str, ...]
    pairs_per_style: int
    head_angle_step_deg: float
    interferer_sides: tuple[int, ...]
    candidate_mode: str
    coarse_sigma_step_deg: float
    refinement_radius_deg: float
    geometric_top_k: int
    fixed_sigma_values_deg: tuple[float, ...]
    evaluation_duration_s: float
    mbstoi_grid_coarseness: int
    practical_equivalence_margin: float
    bootstrap_samples: int
    bootstrap_seed: int
    convergence_enabled: bool
    convergence_separation_deg: float
    convergence_pair_count: int
    convergence_head_angle_step_deg: float
    convergence_mbstoi_tolerance: float
    workers: int


@dataclass(frozen=True)
class SystemRequirementsConfig:
    enabled: bool
    speech_styles: tuple[str, ...]
    pairs_per_style: int
    pair_selection_mode: str
    evaluation_duration_s: float
    source_separations_deg: tuple[float, ...]
    sigma_policy: str
    sigma_to_separation_ratio: float
    interferer_sides: tuple[int, ...]
    control_delays_ms: tuple[float, ...]
    angular_velocities_deg_s: tuple[float, ...]
    separator_sdr_candidate_mode: str
    coarse_leakage_sdr_db: tuple[float, ...]
    leakage_sdr_db: tuple[float, ...]
    dynamic_hrir_step_deg: float
    bootstrap_samples: int
    bootstrap_seed: int
    workers: int
    complete_cycles: bool = False


@dataclass(frozen=True)
class HaspiRequirementsConfig:
    enabled: bool
    audiogram_csv: Path
    profiles: tuple[str, ...]
    presentation_level_db_spl: float
    source_separations_deg: tuple[float, ...]
    control_delays_ms: tuple[float, ...]
    angular_velocities_deg_s: tuple[float, ...]
    separator_sdr_db: tuple[float, ...]
    bootstrap_samples: int
    bootstrap_seed: int
    workers: int
    # Source-estimate delays tau (ms) for the HASPI estimate-delay stage (ideal
    # separation, frozen gain). Empty disables that stage.
    estimate_delays_ms: tuple[float, ...] = ()
    # Gain ceilings G (dB) for the HASPI gain-sweep stage (tau x leakage grid of
    # the gain_sweep block, head toward the target). Empty: the frozen
    # attention.maximum_gain_db only.
    gain_sweep_gains_db: tuple[float, ...] = ()
    # HASPI level-control variants computed per signal: raw = HASPI(target, y),
    # A = level-matched output HASPI(target, k y), B = HASPI(target, u / k).
    # Leaving out A (João, 09/12) saves a third of the calls; A columns are NaN.
    level_variants: tuple[str, ...] = ("raw", "A", "B")


@dataclass(frozen=True)
class SigmaRobustnessConfig:
    enabled: bool = False
    speech_styles: tuple[str, ...] = ("regular",)
    pairs_per_style: int = 1
    pair_selection_mode: str = "reuse_sigma_validation"
    evaluation_duration_s: float = 4.0
    source_separations_deg: tuple[float, ...] = (30.0, 60.0, 120.0, 180.0)
    head_angle_step_deg: float = 10.0
    # "integrate": angular mean over head yaw in [-separation/2, +separation/2];
    # "target": head static on the target (yaw 0), no angular mean.
    head_angle_mode: str = "integrate"
    interferer_sides: tuple[int, ...] = (-1, 1)
    estimate_delays_ms: tuple[float, ...] = (0.0, 5.0, 10.0, 20.0, 40.0)
    leakage_sdr_db: tuple[float, ...] = (float("inf"), 20.0, 10.0)
    sigma_multipliers: tuple[float, ...] = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
    # Optional absolute widths (deg) evaluated in addition to the multipliers,
    # e.g. a full sigma x separation map; stored with multiplier = sigma / analytical.
    sigma_values_deg: tuple[float, ...] = ()
    # Gain ceilings G (dB) to sweep; empty uses attention.maximum_gain_db.
    maximum_gains_db: tuple[float, ...] = ()
    # Also evaluate the reinforcement-only oracle (no direct path) at the
    # frozen attention.maximum_gain_db.
    include_reinforcement_only: bool = False
    # Optional per-cell width sigma*(separation, tau) as (separation_deg,
    # estimate_delay_ms, sigma_deg) triples, selected on another run (e.g. the
    # Fig. 2 sigma grid). Evaluated in addition to the multiplier candidates and
    # tagged sigma_policy = "sigma_star".
    sigma_star_deg: tuple[tuple[float, float, float], ...] = ()
    practical_margin: float = 0.01
    bootstrap_samples: int = 5000
    bootstrap_seed: int = 20261210
    workers: int = 0


@dataclass(frozen=True)
class NetworkCheckpoint:
    name: str
    path: Path
    sha256: str


@dataclass(frozen=True)
class NetworksConfig:
    """Real causal separators (Brian's diagnostic-013 nets) inside the attention law.

    Every network sees the binaural mixture with the head on the target and returns
    the binaural target image in the look direction (0 deg). The interferer stream
    of the attention law is ``x - s_hat_A`` (residual) or absent (none).
    """
    enabled: bool = False
    repository: Path = Path("")
    expected_commit: str = ""
    checkpoints: tuple[NetworkCheckpoint, ...] = ()
    speech_styles: tuple[str, ...] = ("regular",)
    pairs_per_style: int = 6
    evaluation_duration_s: float = 4.0
    source_separations_deg: tuple[float, ...] = (20.0, 60.0, 120.0)
    interferer_sides: tuple[int, ...] = (-1, 1)
    # Look-direction error: the target sits delta deg off the head (towards the
    # interferer) while the network still extracts 0 deg. fp32 and MBSTOI only.
    target_offsets_deg: tuple[float, ...] = (0.0,)
    haspi_separations_deg: tuple[float, ...] = ()
    precisions: tuple[str, ...] = ("fp32", "fp16", "int8")
    interferer_stream: str = "residual"
    timing_repeats: int = 5
    workers: int = 0


@dataclass(frozen=True)
class BenchmarkConfig:
    experiment_id: str
    seed: int
    ears_root: Path
    mmhr_sofa: Path
    output_root: Path
    audio: AudioConfig
    speaker_counts: dict[str, int]
    segments_per_speaker: int
    scene_counts: dict[str, int]
    spatial: SpatialConfig
    attention: AttentionConfig
    oracle_conditions: tuple[OracleCondition, ...]
    spatial_envelope: SpatialEnvelopeConfig
    frozen_manifest: Path | None = None
    sigma_intelligibility: SigmaIntelligibilityConfig = field(
        default_factory=lambda: SigmaIntelligibilityConfig(
            enabled=False,
            speech_styles=(
                "regular",
                "loud",
                "whisper",
                "slow",
                "fast",
                "lowpitch",
                "highpitch",
            ),
            pairs_per_style=3,
            head_angle_step_deg=4.0,
            interferer_sides=(-1, 1),
            candidate_mode="coarse_to_fine",
            coarse_sigma_step_deg=4.0,
            refinement_radius_deg=4.0,
            geometric_top_k=3,
            fixed_sigma_values_deg=(),
            evaluation_duration_s=2.0,
            mbstoi_grid_coarseness=10,
            practical_equivalence_margin=0.01,
            bootstrap_samples=5000,
            bootstrap_seed=20261203,
            convergence_enabled=True,
            convergence_separation_deg=60.0,
            convergence_pair_count=3,
            convergence_head_angle_step_deg=2.0,
            convergence_mbstoi_tolerance=0.005,
            workers=0,
        )
    )
    system_requirements: SystemRequirementsConfig = field(
        default_factory=lambda: SystemRequirementsConfig(
            enabled=False,
            speech_styles=("regular",),
            pairs_per_style=1,
            pair_selection_mode="reuse_sigma_validation",
            evaluation_duration_s=4.0,
            source_separations_deg=tuple(float(value) for value in range(10, 181, 10)),
            sigma_policy="analytical_circular",
            sigma_to_separation_ratio=0.4,
            interferer_sides=(-1, 1),
            control_delays_ms=(0.0, 20.0, 40.0, 80.0, 120.0, 160.0, 200.0),
            angular_velocities_deg_s=(30.0, 60.0, 120.0),
            separator_sdr_candidate_mode="coarse_to_fine",
            coarse_leakage_sdr_db=(float("inf"), 40.0, 30.0, 20.0, 10.0, 0.0),
            leakage_sdr_db=(float("inf"), 40.0, 30.0, 20.0, 15.0, 10.0, 5.0, 0.0),
            dynamic_hrir_step_deg=2.0,
            bootstrap_samples=5000,
            bootstrap_seed=20261204,
            workers=0,
        )
    )
    sigma_robustness: SigmaRobustnessConfig = field(default_factory=SigmaRobustnessConfig)
    # Same engine as sigma_robustness at the analytical sigma only: the joint
    # estimate-delay x leakage surface (<run>/impairment_surface) and the
    # gain-ceiling sweep (<run>/gain_sweep).
    impairment_surface: SigmaRobustnessConfig = field(default_factory=SigmaRobustnessConfig)
    delay_surface: SigmaRobustnessConfig = field(default_factory=SigmaRobustnessConfig)
    gain_sweep: SigmaRobustnessConfig = field(default_factory=SigmaRobustnessConfig)
    networks: NetworksConfig = field(default_factory=NetworksConfig)
    haspi_requirements: HaspiRequirementsConfig = field(
        default_factory=lambda: HaspiRequirementsConfig(
            enabled=False,
            audiogram_csv=Path(""),
            profiles=("NH", "N1", "N3", "N5", "S1", "S2"),
            presentation_level_db_spl=65.0,
            source_separations_deg=(30.0, 60.0, 90.0, 120.0, 180.0),
            control_delays_ms=(0.0, 20.0, 40.0),
            angular_velocities_deg_s=(30.0, 60.0, 120.0),
            separator_sdr_db=(float("inf"), 20.0, 10.0, 5.0, 0.0),
            bootstrap_samples=5000,
            bootstrap_seed=20261205,
            workers=0,
        )
    )


@dataclass(frozen=True)
class SpeechItem:
    item_id: str
    speaker_id: str
    split: str
    path: Path
    # Optional fixed source window (frames at the file's own rate), e.g. the 6 s
    # excerpt of Brian's scene manifest (start_frame_48k, frames_48k). When set, the
    # excerpt is cut first, resampled, and the evaluated segment starts at its first
    # sample (no seeded offset); None keeps the seeded offset over the whole file.
    window_start_frame: int | None = None
    window_frames: int | None = None


@dataclass(frozen=True)
class SceneRecord:
    scene_id: str
    split: str
    source_a: SpeechItem
    source_b: SpeechItem
    source_a_azimuth_deg: float
    source_b_azimuth_deg: float
