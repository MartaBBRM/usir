import runpy
from pathlib import Path

import pytest

_RANGEFINDER = Path(__file__).parents[1] / "examples" / "simulated_rangefinder.py"


def test_the_simulated_rangefinder_finds_every_distance_with_honest_noise() -> None:
    drive = runpy.run_path(str(_RANGEFINDER))["drive"]
    assert drive((3, 5, 7), true_noise=0.15, stated_noise=0.2, tries=200) == {
        "found": 200,
        "refused": 0,
        "a bit over": 0,
        "jumped": 0,
    }


def test_the_simulated_rangefinder_counts_jumps_when_the_real_noise_is_far_too_big() -> None:
    drive = runpy.run_path(str(_RANGEFINDER))["drive"]
    assert drive((3, 5, 7), true_noise=1.0, stated_noise=0.2, tries=200) == {
        "found": 7,
        "refused": 103,
        "a bit over": 12,
        "jumped": 78,
    }


def test_the_simulated_rangefinder_sees_no_jump_while_the_real_noise_is_below_the_limit() -> None:
    # Waves ten times longer than 3, 5 and 7 m: the noise limit is 2.5 m, the real noise
    # stays below it at 2 m and only 1 m is stated, so answers may go a bit over, never jump.
    drive = runpy.run_path(str(_RANGEFINDER))["drive"]
    assert drive((30, 50, 70), true_noise=2, stated_noise=1, tries=200) == {
        "found": 78,
        "refused": 97,
        "a bit over": 25,
        "jumped": 0,
    }


def test_a_delay_every_wave_shares_moves_the_answer_without_a_jump() -> None:
    drive = runpy.run_path(str(_RANGEFINDER))["drive"]
    assert drive((3, 5, 7), true_noise=0.15, stated_noise=0.2, offset=0.5, tries=200) == {
        "found": 0,
        "refused": 0,
        "a bit over": 200,
        "jumped": 0,
    }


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
