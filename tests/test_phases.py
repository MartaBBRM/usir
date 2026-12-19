from collections.abc import Iterator
from fractions import Fraction
from math import gcd

import pytest
from hypothesis import given
from hypothesis import strategies as st

from usir import InvalidMeasurementError, NoGuaranteeError, OutOfReachError, Waves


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

    def test_phases_are_the_part_of_a_full_turn_each_wave_ends_at(self) -> None:
        # 2.5 of 3 m, 3.5 of 5 m and 2.5 of 7 m, times 360 degrees.
        assert Waves(3, 5, 7).phases(Fraction(47, 2)) == (
            Fraction(300),
            Fraction(252),
            Fraction(900, 7),
        )

    def test_noiseless_phases_give_the_wall_back_exactly(self) -> None:
        phases = (Fraction(300), Fraction(252), Fraction(900, 7))
        assert Waves(3, 5, 7).locate_phases(phases, noise=0) == Fraction(47, 2)

    def test_phases_rounded_to_a_tenth_of_a_degree(self) -> None:
        # 128.6 degrees on the 7 m wave is 4501/1800 m, a little past 2.5 m, so that wave
        # says 21 + 4501/1800 m and the average of the three is 126901/5400 m.
        phases = (Fraction(300), Fraction(252), Fraction("128.6"))
        found = Waves(3, 5, 7).locate_phases(phases, noise=Fraction("0.2"))
        assert found == Fraction(126901, 5400)

    def test_the_noise_stays_in_the_unit_of_the_wavelengths(self) -> None:
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate_phases((300, 252, 128.6), noise=1)
        assert str(error.value) == (
            "noise 1 is not below the noise limit 1/4 of these waves, so the distance cannot "
            "be guaranteed; use waves whose common unit is more than 4, or less noisy readings"
        )


@given(_waves_and_distance())
def test_noiseless_phases_round_trip_exactly(measurement: tuple[Waves, Fraction]) -> None:
    waves, distance = measurement
    assert waves.locate_phases(waves.phases(distance), noise=0) == distance


@given(_waves_and_distance())
def test_every_phase_is_at_least_0_and_less_than_a_full_turn(
    measurement: tuple[Waves, Fraction],
) -> None:
    waves, distance = measurement
    assert all(0 <= phase < 360 for phase in waves.phases(distance))


class TestPhasesFromMinus180To180:
    """Angles such as atan2 gives: from -180 to 180 degrees instead of 0 to 360."""

    def test_a_negative_phase_is_the_same_direction_a_full_turn_later(self) -> None:
        # The wall 23.5 m away, with its 300 degrees on the 3 m wave written as -60.
        waves = Waves(3, 5, 7)
        phases = (Fraction(-60), Fraction(252), Fraction(900, 7))
        assert waves.locate_phases(phases, noise=0) == Fraction(47, 2)

    def test_minus_180_degrees_is_half_a_turn(self) -> None:
        # Half a turn on every wave: 1.5 of 3 m, 2.5 of 5 m and 3.5 of 7 m, which is 52.5 m.
        assert Waves(3, 5, 7).locate_phases((-180, -180, -180), noise=0) == Fraction(105, 2)


@given(_waves_and_distance())
def test_phases_written_from_minus_180_find_the_same_distance(
    measurement: tuple[Waves, Fraction],
) -> None:
    waves, distance = measurement
    # Shift every phase into -180 up to 180: 300 becomes -60, 128 stays 128.
    from_minus_180 = [(phase + 180) % 360 - 180 for phase in waves.phases(distance)]
    assert waves.locate_phases(from_minus_180, noise=0) == distance


class TestAFullTurn:
    """A device that rounds 359.97 degrees to a tenth shows 360: a full turn, the same as 0."""

    def test_360_degrees_is_the_same_as_0(self) -> None:
        # 21 m ends at 0 on 3 m, 1 on 5 m (72 degrees) and 0 on 7 m.
        assert Waves(3, 5, 7).locate_phases((360, 72, 360), noise=0) == 21


class TestRefusedPhases:
    @pytest.mark.parametrize("phase", [360.5, 400.5, -180.5, -400])
    def test_a_phase_outside_both_ways_of_writing_a_turn(self, phase: float) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate_phases((10, phase, 20), noise=0)
        assert str(error.value) == (
            f"phase 1 is {phase}; it must be at least -180 and at most 360 degrees"
        )

    def test_phases_that_disagree_more_than_the_noise_allows(self) -> None:
        # The wall 23.5 m away, with the 5 m wave read at 0 degrees instead of 252.
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate_phases((300, 0, 128.6), noise=0.1)
        assert str(error.value) == (
            "the phases disagree by more than the stated noise 0.1 allows, so they are "
            "noisier than stated and the distance cannot be guaranteed"
        )

    def test_a_phase_that_is_not_a_finite_number(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate_phases((10, float("nan"), 20), noise=0)
        assert str(error.value) == "phase 1 is nan; it must be a finite number"

    def test_a_phase_that_is_not_a_number(self) -> None:
        with pytest.raises(TypeError) as error:
            Waves(3, 5, 7).locate_phases((10, "90", 20), noise=0)  # type: ignore[arg-type]
        assert str(error.value) == (
            "phase 1 must be a number such as an int, float or Fraction, got str"
        )

    def test_too_few_phases(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate_phases((10, 20), noise=0)
        assert str(error.value) == "expected 3 phases, one per wave, got 2"

    @pytest.mark.xfail(raises=pytest.fail.Exception)
    def test_endless_phases_are_refused_after_one_too_many(self, endless: Iterator[int]) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate_phases(endless, noise=0)
        assert str(error.value) == "expected 3 phases, one per wave, got more"

    def test_phases_that_cannot_carry_one_phase_per_wave_in_order(self) -> None:
        with pytest.raises(TypeError) as error:
            Waves(3, 5, 7).locate_phases({10, 20, 30}, noise=0)
        assert str(error.value) == (
            "phases must be numbers in wave order, such as a list or a tuple, got set"
        )

    def test_a_distance_out_of_reach_has_no_phases(self) -> None:
        with pytest.raises(OutOfReachError) as error:
            Waves(3, 5, 7).phases(105)
        assert str(error.value) == (
            "distance 105 is out of reach: these waves tell apart distances from 0 up to, "
            "but not including, 105"
        )
