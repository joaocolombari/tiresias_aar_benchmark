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


@dataclass(frozen=True)
class SpeechItem:
    item_id: str
    speaker_id: str
    split: str
    path: Path


@dataclass(frozen=True)
class SceneRecord:
    scene_id: str
    split: str
    source_a: SpeechItem
    source_b: SpeechItem
    source_a_azimuth_deg: float
    source_b_azimuth_deg: float
