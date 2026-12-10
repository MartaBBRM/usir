import runpy
from pathlib import Path

import pytest

_RANGEFINDER = Path(__file__).parents[1] / "examples" / "simulated_rangefinder.py"


@pytest.mark.xfail(strict=True, raises=FileNotFoundError)
def test_the_simulated_rangefinder_finds_every_distance_with_honest_noise() -> None:
    drive = runpy.run_path(str(_RANGEFINDER))["drive"]
    assert drive((3, 5, 7), true_noise=0.15, stated_noise=0.2, tries=200) == {
        "found": 200,
        "refused": 0,
        "a bit over": 0,
        "jumped": 0,
    }


@pytest.mark.xfail(strict=True, raises=FileNotFoundError)
def test_the_simulated_rangefinder_counts_jumps_when_the_real_noise_is_far_too_big() -> None:
    drive = runpy.run_path(str(_RANGEFINDER))["drive"]
    assert drive((3, 5, 7), true_noise=1.0, stated_noise=0.2, tries=200) == {
        "found": 7,
        "refused": 103,
        "a bit over": 7,
        "jumped": 83,
    }


@pytest.mark.xfail(strict=True, raises=FileNotFoundError)
def test_the_simulated_rangefinder_prints_a_summary(capsys: pytest.CaptureFixture[str]) -> None:
    runpy.run_path(str(_RANGEFINDER), run_name="__main__")
    summary = capsys.readouterr().out.splitlines()[-5:]
    assert summary == [
        "Out of 1000 tries:",
        "  found within the promise:    1000",
        "  refused honestly:            0",
        "  a bit over the promise:      0",
        "  jumped to another distance:  0",
    ]
