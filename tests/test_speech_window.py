"""Fixed source window per speech item (option B: Brian's 6 s excerpt)."""
from dataclasses import replace

import numpy as np
import pytest
import soundfile as sf
from scipy.signal import resample_poly

from aar_benchmark.datasets import load_speech_segment
from aar_benchmark.models import SpeechItem

from test_system_requirements import _fixture


def test_window_cuts_resamples_and_starts_at_its_first_sample(tmp_path):
    config, _, _ = _fixture(tmp_path)
    rate = config.audio.sample_rate_hz
    config = replace(config, audio=replace(config.audio, segment_duration_s=1.0))
    rng = np.random.default_rng(5)
    signal = rng.normal(size=10 * 48000) * 0.1
    path = tmp_path / "speech48k.wav"
    sf.write(path, signal, 48000, subtype="DOUBLE")
    start, frames = 123457, 2 * 48000
    item = SpeechItem("x", "s", "validation", path, start, frames)
    segment = load_speech_segment(item, config)
    divisor = np.gcd(48000, rate)
    expected = resample_poly(signal[start:start + frames], rate // divisor, 48000 // divisor)[:rate]
    expected = expected - expected.mean()
    assert np.corrcoef(segment, expected)[0, 1] == pytest.approx(1.0, abs=1e-12)
    # without a window the seeded offset over the whole file is used (different audio)
    plain = load_speech_segment(SpeechItem("x", "s", "validation", path), config)
    assert abs(np.corrcoef(plain, expected)[0, 1]) < 0.5
    too_long = replace(config, audio=replace(config.audio, segment_duration_s=3.0))
    with pytest.raises(ValueError, match="shorter than the segment"):
        load_speech_segment(item, too_long)
