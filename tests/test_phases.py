from fractions import Fraction
from math import gcd

import pytest
from hypothesis import given
from hypothesis import strategies as st

from usir import InvalidMeasurementError, NoGuaranteeError, OutOfReachError, Waves

_MISSING = pytest.mark.xfail(strict=True, raises=NotImplementedError)


def _share_no_factor(counts: list[int]) -> bool:
    return all(gcd(a, b) == 1 for i, a in enumerate(counts) for b in counts[i + 1 :])


@st.composite
def _waves_and_distance(draw: st.DrawFn) -> tuple[Waves, Fraction]:
    unit = draw(st.integers(min_value=1, max_value=1000))
    counts = draw(
        st.lists(
            st.integers(min_value=1, max_value=40), min_size=2, max_size=4, unique=True
        ).filter(_share_no_factor)
    )
    waves = Waves(*(unit * count for count in counts))
    distance = draw(
        st.fractions(min_value=0, max_value=waves.reach, max_denominator=1000).filter(
            lambda value: value < waves.reach
        )
    )
    return waves, distance


class TestTheWallInDegrees:
    """The wall 23.5 metres away, seen as phases on waves of 3, 5 and 7 metres."""

    @_MISSING
    def test_phases_are_the_part_of_a_full_turn_each_wave_ends_at(self) -> None:
        # 2.5 of 3 m, 3.5 of 5 m and 2.5 of 7 m, times 360 degrees.
        assert Waves(3, 5, 7).phases(Fraction(47, 2)) == (
            Fraction(300),
            Fraction(252),
            Fraction(900, 7),
        )

    @_MISSING
    def test_noiseless_phases_give_the_wall_back_exactly(self) -> None:
        phases = (Fraction(300), Fraction(252), Fraction(900, 7))
        assert Waves(3, 5, 7).locate_phases(phases, noise=0) == Fraction(47, 2)

    @_MISSING
    def test_phases_rounded_to_a_tenth_of_a_degree(self) -> None:
        # 128.6 degrees on the 7 m wave is 4501/1800 m, a little past 2.5 m, so that wave
        # says 21 + 4501/1800 m and the average of the three is 126901/5400 m.
        phases = (Fraction(300), Fraction(252), Fraction("128.6"))
        found = Waves(3, 5, 7).locate_phases(phases, noise=Fraction("0.2"))
        assert found == Fraction(126901, 5400)

    @_MISSING
    def test_the_noise_stays_in_the_unit_of_the_wavelengths(self) -> None:
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate_phases((300, 252, 128.6), noise=1)
        assert str(error.value) == (
            "noise 1 is not below the noise limit 1/4 of these waves, so the distance cannot "
            "be guaranteed; use waves with a larger common unit or less noisy readings"
        )


@_MISSING
@given(_waves_and_distance())
def test_noiseless_phases_round_trip_exactly(measurement: tuple[Waves, Fraction]) -> None:
    waves, distance = measurement
    assert waves.locate_phases(waves.phases(distance), noise=0) == distance


@_MISSING
@given(_waves_and_distance())
def test_every_phase_is_at_least_0_and_less_than_a_full_turn(
    measurement: tuple[Waves, Fraction],
) -> None:
    waves, distance = measurement
    assert all(0 <= phase < 360 for phase in waves.phases(distance))


class TestRefusedPhases:
    @_MISSING
    @pytest.mark.parametrize("phase", [360, 400.5, -0.1])
    def test_a_phase_outside_a_full_turn(self, phase: float) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate_phases((10, phase, 20), noise=0)
        assert str(error.value) == (
            f"phase 1 is {phase}; it must be at least 0 and less than 360 degrees"
        )

    @_MISSING
    def test_a_phase_that_is_not_a_finite_number(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate_phases((10, float("nan"), 20), noise=0)
        assert str(error.value) == "phase 1 is nan; it must be a finite number"

    @_MISSING
    def test_a_phase_that_is_not_a_number(self) -> None:
        with pytest.raises(TypeError) as error:
            Waves(3, 5, 7).locate_phases((10, "90", 20), noise=0)  # type: ignore[arg-type]
        assert str(error.value) == (
            "phase 1 must be a number such as an int, float or Fraction, got str"
        )

    @_MISSING
    def test_too_few_phases(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate_phases((10, 20), noise=0)
        assert str(error.value) == "expected 3 phases, one per wave, got 2"

    @_MISSING
    def test_phases_that_cannot_carry_one_phase_per_wave_in_order(self) -> None:
        with pytest.raises(TypeError) as error:
            Waves(3, 5, 7).locate_phases({10, 20, 30}, noise=0)
        assert str(error.value) == (
            "phases must be numbers in wave order, such as a list or a tuple, got set"
        )

    @_MISSING
    def test_a_distance_out_of_reach_has_no_phases(self) -> None:
        with pytest.raises(OutOfReachError):
            Waves(3, 5, 7).phases(105)
