from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from collections import OrderedDict
from pathlib import Path

import h5py
import numpy as np
from scipy.signal import fftconvolve, resample_poly
from .provenance import file_digest, fingerprint


def wrap_degrees(angle: float | np.ndarray) -> float | np.ndarray:
    return (np.asarray(angle) + 180.0) % 360.0 - 180.0


def unique_mirrored_sides(
    separation_deg: float,
    sides: tuple[int, ...],
) -> tuple[int, ...]:
    """Remove mirrored placements that are the same circular direction."""
    selected: list[int] = []
    azimuths: list[float] = []
    for side in sides:
        azimuth = float(wrap_degrees(side * separation_deg))
        if not any(np.isclose(azimuth, existing) for existing in azimuths):
            selected.append(side)
            azimuths.append(azimuth)
    return tuple(selected)


def _dataset(handle: h5py.File, *names: str) -> h5py.Dataset:
    for name in names:
        if name in handle:
            return handle[name]
    raise ValueError(f"SOFA dataset missing; expected one of {names}")


@dataclass(frozen=True)
class HrirSelection:
    requested_azimuth_deg: float
    selected_azimuth_deg: float
    selected_elevation_deg: float
    measurement_index: int
    impulse_responses: np.ndarray


class HrirDatabase:
    def __init__(self, path: Path, receiver_indices: tuple[int, int], output_rate: int):
        with h5py.File(path, "r") as handle:
            ir = np.asarray(_dataset(handle, "Data.IR", "Data/IR"), dtype=np.float64)
            positions = np.asarray(_dataset(handle, "SourcePosition"), dtype=np.float64)
            rate = float(np.asarray(_dataset(handle, "Data.SamplingRate", "Data/SamplingRate")).reshape(-1)[0])
        if ir.ndim != 3 or positions.ndim != 2 or positions.shape[1] < 2:
            raise ValueError("unsupported SOFA dimensions")
        if ir.shape[0] != positions.shape[0]:
            raise ValueError("SOFA measurement count differs between Data.IR and SourcePosition")
        if max(receiver_indices) >= ir.shape[1]:
            raise ValueError(f"receiver indices {receiver_indices} exceed SOFA receiver count {ir.shape[1]}")
        self.path = path
        self.source_positions = positions
        self.ir = ir[:, receiver_indices, :]
        self.source_rate = int(round(rate))
        self.output_rate = int(output_rate)
        if self.source_rate != self.output_rate:
            divisor = np.gcd(self.source_rate, self.output_rate)
            self.ir = resample_poly(
                self.ir,
                self.output_rate // divisor,
                self.source_rate // divisor,
                axis=-1,
            )

    @property
    def measurement_count(self) -> int:
        return int(self.ir.shape[0])

    def select(self, azimuth_deg: float, elevation_deg: float = 0.0) -> HrirSelection:
        azimuth_error = np.abs(wrap_degrees(self.source_positions[:, 0] - azimuth_deg))
        elevation_error = np.abs(self.source_positions[:, 1] - elevation_deg)
        index = int(np.argmin(np.hypot(azimuth_error, elevation_error)))
        return HrirSelection(
            requested_azimuth_deg=float(azimuth_deg),
            selected_azimuth_deg=float(self.source_positions[index, 0]),
            selected_elevation_deg=float(self.source_positions[index, 1]),
            measurement_index=index,
            impulse_responses=self.ir[index].copy(),
        )


@lru_cache(maxsize=4)
def _load_hrir(path: str, digest: str, receivers: tuple[int, int], rate: int) -> HrirDatabase:
    return HrirDatabase(Path(path), receivers, rate)


def load_hrir(path: Path, receiver_indices: tuple[int, int], output_rate: int) -> HrirDatabase:
    return _load_hrir(str(path.resolve()), file_digest(path), receiver_indices, output_rate)


_RENDER_CACHE: OrderedDict[str, np.ndarray] = OrderedDict()
_RENDER_CACHE_BYTES = 64 * 1024 * 1024


def render_binaural(source: np.ndarray, hrir: np.ndarray) -> np.ndarray:
    if source.ndim != 1 or hrir.ndim != 2 or hrir.shape[0] != 2:
        raise ValueError("source must be mono and hrir must have shape (2, taps)")
    key = fingerprint((source, hrir))
    if key in _RENDER_CACHE:
        _RENDER_CACHE.move_to_end(key)
        return _RENDER_CACHE[key].copy()
    result = np.stack([fftconvolve(source, hrir[ear], mode="full") for ear in range(2)], axis=1)
    if result.nbytes <= _RENDER_CACHE_BYTES:
        while _RENDER_CACHE and sum(v.nbytes for v in _RENDER_CACHE.values()) + result.nbytes > _RENDER_CACHE_BYTES:
            _RENDER_CACHE.popitem(last=False)
        _RENDER_CACHE[key] = result.copy()
    return result
