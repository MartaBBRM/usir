import dataclasses
from fractions import Fraction
from math import gcd, prod

import pytest
from hypothesis import given
from hypothesis import strategies as st

from usir import InvalidWavesError, Waves


class _Int(int):
    pass


class _LyingInt(int):
    """An int subclass that claims to be positive."""

    def __lt__(self, other: object) -> bool:
        return False


def _share_no_factor(counts: list[int]) -> bool:
    return all(gcd(a, b) == 1 for i, a in enumerate(counts) for b in counts[i + 1 :])


_units = st.integers(min_value=1, max_value=10**6)
_counts = st.lists(
    st.integers(min_value=1, max_value=60), min_size=2, max_size=4, unique=True
).filter(_share_no_factor)


class TestWhatTheWavesPromise:
    def test_three_five_and_seven_metres(self) -> None:
        waves = Waves(3, 5, 7)
        assert waves.unit == 1
        assert waves.reach == 105
        assert waves.noise_limit == Fraction(1, 4)

    def test_doubling_every_wavelength_doubles_unit_reach_and_noise_limit(self) -> None:
        waves = Waves(6, 10, 14)
        assert waves.unit == 2
        assert waves.reach == 210
        assert waves.noise_limit == Fraction(1, 2)

    def test_the_same_waves_in_centimetres_answer_in_centimetres(self) -> None:
        waves = Waves(300, 500, 700)
        assert waves.unit == 100
        assert waves.reach == 10500
        assert waves.noise_limit == 25

    def test_a_wavelength_may_be_the_unit_itself(self) -> None:
        waves = Waves(2, 6)
        assert waves.unit == 2
        assert waves.reach == 6
        assert waves.noise_limit == Fraction(1, 2)

    def test_keeps_the_wavelengths_in_the_order_given(self) -> None:
        assert Waves(7, 3, 5).lengths == (7, 3, 5)

    def test_the_order_does_not_change_the_promise(self) -> None:
        assert Waves(7, 3, 5).reach == 105


@given(unit=_units, counts=_counts)
def test_promise_follows_from_the_unit_and_the_counts(unit: int, counts: list[int]) -> None:
    waves = Waves(*(unit * count for count in counts))
    assert waves.unit == unit
    assert waves.reach == unit * prod(counts)
    assert waves.noise_limit == Fraction(unit, 4)


class TestValues:
    def test_repr_is_code_that_rebuilds_the_waves(self) -> None:
        assert repr(Waves(3, 5, 7)) == "Waves(3, 5, 7)"

    def test_equal_when_the_same_wavelengths_come_in_the_same_order(self) -> None:
        assert Waves(3, 5, 7) == Waves(3, 5, 7)
        assert hash(Waves(3, 5, 7)) == hash(Waves(3, 5, 7))
        assert Waves(3, 5, 7) != Waves(7, 5, 3)

    def test_cannot_be_changed(self) -> None:
        waves = Waves(3, 5, 7)
        with pytest.raises(dataclasses.FrozenInstanceError):
            waves.lengths = (3, 5)  # type: ignore[misc]

    def test_int_subclasses_are_kept_as_plain_ints(self) -> None:
        lengths = Waves(_Int(3), _Int(5)).lengths
        assert lengths == (3, 5)
        assert all(type(length) is int for length in lengths)


class TestRefusedWaves:
    def test_no_waves(self) -> None:
        with pytest.raises(InvalidWavesError) as error:
            Waves()
        assert str(error.value) == "it takes at least 2 waves to measure, got 0"

    def test_a_single_wave(self) -> None:
        with pytest.raises(InvalidWavesError) as error:
            Waves(3)
        assert str(error.value) == "it takes at least 2 waves to measure, got 1"

    def test_a_zero_wavelength(self) -> None:
        with pytest.raises(InvalidWavesError) as error:
            Waves(0, 5)
        assert str(error.value) == "a wavelength must be positive, got 0"

    def test_a_negative_wavelength(self) -> None:
        with pytest.raises(InvalidWavesError) as error:
            Waves(3, -5)
        assert str(error.value) == "a wavelength must be positive, got -5"

    def test_an_int_subclass_cannot_hide_that_it_is_not_positive(self) -> None:
        with pytest.raises(InvalidWavesError) as error:
            Waves(_LyingInt(0), 5)
        assert str(error.value) == "a wavelength must be positive, got 0"

    @pytest.mark.usefixtures("default_int_print_limit")
    def test_a_huge_negative_wavelength_is_reported_without_printing_it(self) -> None:
        with pytest.raises(InvalidWavesError) as error:
            Waves(3, -(10**5000))
        assert str(error.value) == (
            "a wavelength must be positive, got <number too large to print>"
        )

    def test_a_repeated_wavelength(self) -> None:
        with pytest.raises(InvalidWavesError) as error:
            Waves(3, 5, 3)
        assert str(error.value) == "wavelength 3 is given twice; a repeated wave adds no reach"

    def test_counts_of_the_unit_that_share_a_factor(self) -> None:
        with pytest.raises(InvalidWavesError) as error:
            Waves(4, 6, 9)
        assert str(error.value) == (
            "wavelengths 4 and 6 are 4 and 6 times the common unit 1, and those counts "
            "share the factor 2; pick wavelengths whose counts share no factor"
        )

    def test_shared_factors_are_judged_after_taking_out_the_unit(self) -> None:
        with pytest.raises(InvalidWavesError) as error:
            Waves(8, 12, 18)
        assert str(error.value) == (
            "wavelengths 8 and 12 are 4 and 6 times the common unit 2, and those counts "
            "share the factor 2; pick wavelengths whose counts share no factor"
        )

    @pytest.mark.parametrize(
        ("length", "type_name"),
        [
            (True, "bool"),
            (3.0, "float"),
            (Fraction(3), "Fraction"),
            ("3", "str"),
            (None, "NoneType"),
        ],
    )
    def test_a_wavelength_that_is_not_an_int(self, length: object, type_name: str) -> None:
        with pytest.raises(TypeError) as error:
            Waves(length, 5)  # type: ignore[arg-type]
        assert str(error.value) == (
            f"a wavelength must be an int, got {type_name}; "
            "measure in a unit fine enough to make it whole, such as millimetres"
        )
