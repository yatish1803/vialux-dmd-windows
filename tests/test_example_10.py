import importlib.util
from pathlib import Path

import pytest

EXAMPLE_PATH = Path(__file__).resolve().parents[1] / "examples" / "10_repl.py"
SPEC = importlib.util.spec_from_file_location("dmd_repl_example", EXAMPLE_PATH)
assert SPEC is not None and SPEC.loader is not None
EXAMPLE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXAMPLE)


@pytest.mark.parametrize(
    ("frequency_hz", "expected_frame_time_us"),
    [(2, 250_000), (0.5, 1_000_000)],
)
def test_blink_frequency_uses_half_cycle_frame_time(frequency_hz, expected_frame_time_us):
    assert EXAMPLE.frame_time_us_for_frequency(frequency_hz) == expected_frame_time_us


@pytest.mark.parametrize(
    "frequency_hz",
    [0, -1, float("inf"), float("nan"), 500_001, 1e-100],
)
def test_blink_frequency_must_be_positive_finite_and_representable(frequency_hz):
    with pytest.raises(ValueError):
        EXAMPLE.frame_time_us_for_frequency(frequency_hz)
