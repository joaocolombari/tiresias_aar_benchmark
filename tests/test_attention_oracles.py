import numpy as np

from aar_benchmark.attention import gaussian_attention_gain
from aar_benchmark.oracles import delay_signal, oracle_estimates, reinforce_scene


def test_attention_reaches_configured_maximum_at_source() -> None:
    attention, gain_db, gain = gaussian_attention_gain(30.0, 30.0, 30.0, 10.0)

    assert attention == 1.0
    assert gain_db == 10.0
    assert np.isclose(gain, 10.0 ** 0.5)


def test_reinforcement_is_neutral_at_unity_gain() -> None:
    source_a = np.arange(12, dtype=float).reshape(6, 2)
    source_b = np.flipud(source_a)
    direct = source_a + source_b

    output = reinforce_scene(direct, source_a, source_b, 1.0, 1.0)

    np.testing.assert_allclose(output, direct)


def test_oracle_delay_and_leakage_are_explicit() -> None:
    source_a = np.zeros((6, 2))
    source_b = np.zeros((6, 2))
    source_a[0] = 1.0
    source_b[1] = 2.0

    estimate_a, estimate_b = oracle_estimates(source_a, source_b, 2, 20.0)

    np.testing.assert_allclose(estimate_a, delay_signal(source_a + 0.1 * source_b, 2))
    np.testing.assert_allclose(estimate_b, delay_signal(source_b + 0.1 * source_a, 2))
