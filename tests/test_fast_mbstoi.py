import numpy as np
import pytest

clarity = pytest.importorskip("clarity.evaluator.mbstoi")


@pytest.mark.parametrize("coarseness", [10, 4])
def test_fast_mbstoi_matches_clarity(coarseness):
    from aar_benchmark.fast_mbstoi import mbstoi as fast
    rng = np.random.default_rng(7)
    rate = 44100
    count = int(1.5 * rate)
    time = np.arange(count) / rate
    for index in range(3):
        envelope = (1 + np.sin(2 * np.pi * (3 + index) * time)) * (time > 0.2 * index)
        clean = rng.normal(size=(2, count)) * envelope
        noisy = clean * np.array([[1.0], [0.6]]) + (0.2 + 0.6 * index) * rng.normal(size=(2, count))
        noisy[1] = np.roll(noisy[1], 5 * index)
        expected = clarity.mbstoi(clean[0], clean[1], noisy[0], noisy[1], rate, gridcoarseness=coarseness)
        assert fast(clean[0], clean[1], noisy[0], noisy[1], rate, gridcoarseness=coarseness) == pytest.approx(
            expected, abs=1e-12)



def test_fast_haspi_envelope_filter_matches_clarity():
    import importlib
    ebm = importlib.reload(pytest.importorskip("clarity.evaluator.haspi.ebm"))  # undo any install()
    from aar_benchmark.fast_haspi import env_filter
    rng = np.random.default_rng(3)
    reference, processed = rng.normal(size=(2, 20000, 32)) * 20 + 40
    for got, want in zip(env_filter(reference, processed, 32, 125, 24000),
                         ebm.env_filter(reference, processed, 32, 125, 24000)):
        assert np.allclose(got, want, rtol=0, atol=1e-9)
