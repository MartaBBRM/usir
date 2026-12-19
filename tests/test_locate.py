import threading
import warnings
from collections.abc import Iterator
from decimal import Context, Decimal, Inexact, localcontext
from fractions import Fraction
from math import gcd

import pytest
from hypothesis import given
from hypothesis import strategies as st

from usir import (
    InvalidMeasurementError,
    NoGuaranteeError,
    OutOfReachError,
    Waves,
)


def _share_no_factor(counts: list[int]) -> bool:
    return all(gcd(a, b) == 1 for i, a in enumerate(counts) for b in counts[i + 1 :])


def _around_the_circle(first: Fraction, second: Fraction, reach: int) -> Fraction:
    """How far apart two distances are when the reach wraps around to 0."""
    apart = abs(first - second) % reach
    return min(apart, reach - apart)


@st.composite
def _measurements(draw: st.DrawFn) -> tuple[Waves, Fraction, list[Fraction]]:
    """Waves, a true distance in their reach, and an error below the limit for each end."""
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
    limit = waves.noise_limit
    errors = draw(
        st.lists(
            st.fractions(min_value=-limit, max_value=limit, max_denominator=1000).filter(
                lambda value: abs(value) < limit
            ),
            min_size=len(counts),
            max_size=len(counts),
        )
    )
    return waves, distance, errors


class TestTheStoryWithTapeMeasures:
    """Tapes of 3, 5 and 7 metres laid from the door to a wall 23.5 metres away."""

    def test_noiseless_ends(self) -> None:
        assert Waves(3, 5, 7).ends(Fraction(47, 2)) == (
            Fraction(5, 2),
            Fraction(7, 2),
            Fraction(5, 2),
        )

    def test_noiseless_ends_give_the_wall_back_exactly(self) -> None:
        ends = (Fraction(5, 2), Fraction(7, 2), Fraction(5, 2))
        assert Waves(3, 5, 7).locate(ends, noise=0) == Fraction(47, 2)

    def test_ends_each_off_by_a_tenth_average_out_to_23_47(self) -> None:
        ends = (Fraction("2.6"), Fraction("3.4"), Fraction("2.4"))
        # (21 + 2.6 + 20 + 3.4 + 21 + 2.4) / 3 = 70.4 / 3
        assert Waves(3, 5, 7).locate(ends, noise=Fraction("0.1")) == Fraction(352, 15)

    def test_floats_are_taken_at_their_exact_value(self) -> None:
        assert Waves(3, 5, 7).locate((2.5, 3.5, 2.5), noise=0.0) == Fraction(47, 2)

    def test_the_unlucky_ends_are_refused_rather_than_read_as_two_metres(self) -> None:
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate((2, 2.4, 2), noise=0.6)
        assert str(error.value) == (
            "noise 0.6 is not below the noise limit 1/4 of these waves, so the distance "
            "cannot be guaranteed; use waves whose common unit is more than 2.4, or less "
            "noisy readings"
        )

    def test_waves_with_the_suggested_common_unit_survive_that_noise(self) -> None:
        # 4, 6 and 10 metres share a unit of 2, more than 1.2. The wall 23.5 m away ends at
        # 3.5, 5.5 and 3.5; read 0.3 m long, 0.3 m short and right, it is still found.
        ends = (Fraction("3.8"), Fraction("5.2"), Fraction("3.5"))
        assert Waves(4, 6, 10).locate(ends, noise=Fraction("0.3")) == Fraction(47, 2)


class _Whole:
    """A whole number that is not an int, as NumPy integers are."""

    def __init__(self, value: int) -> None:
        self.value = value

    def __index__(self) -> int:
        return self.value

    def __str__(self) -> str:
        return str(self.value)


class _NotWhole:
    """Offers __index__ but refuses it, as a NumPy array holding one float does."""

    def __index__(self) -> int:
        raise TypeError


class _LyingInt(int):
    """An int whose multiplication always gives 0."""

    def __mul__(self, other: object) -> int:
        return 0


class _LyingFloat(float):
    """A float whose multiplication always gives 0."""

    def __mul__(self, other: object) -> float:
        return 0.0


class _LyingFraction(Fraction):
    """A Fraction whose multiplication always gives 0."""

    def __mul__(self, other: object) -> Fraction:  # type: ignore[override]
        return Fraction(0)


class _Scalar:
    """A number of its own kind that multiplies and prints itself, as NumPy floats do."""

    def __init__(self, value: float) -> None:
        self.value = value

    def as_integer_ratio(self) -> tuple[int, int]:
        return self.value.as_integer_ratio()

    def __mul__(self, factor: int) -> "_Scalar":
        return _Scalar(self.value * factor)

    def __str__(self) -> str:
        return str(self.value)


class _Ratio:
    """A number that can only say which fraction it is: it cannot multiply."""

    def __init__(self, numerator: int, denominator: int) -> None:
        self.ratio = (numerator, denominator)

    def as_integer_ratio(self) -> tuple[int, int]:
        return self.ratio

    def __str__(self) -> str:
        return f"{self.ratio[0]}/{self.ratio[1]}"


class _Infinity:
    """What a NumPy float gives when multiplying it overflows."""

    def as_integer_ratio(self) -> tuple[int, int]:
        raise OverflowError

    def __str__(self) -> str:
        return "inf"


class _Overflowing:
    """A number of its own kind that overflows when multiplied, warning as NumPy does."""

    def as_integer_ratio(self) -> tuple[int, int]:
        return (60000, 1)

    def __mul__(self, factor: int) -> _Infinity:
        warnings.warn("overflow encountered in scalar multiply", RuntimeWarning, stacklevel=2)
        return _Infinity()

    def __str__(self) -> str:
        return "60000.0"


class _Opaque:
    """A number of its own kind whose product cannot say which fraction it is."""

    def as_integer_ratio(self) -> tuple[int, int]:
        return (3, 10)

    def __mul__(self, factor: int) -> object:
        return object()

    def __str__(self) -> str:
        return "0.3"


class _Meeting:
    """A number whose multiplication waits for another thread, to overlap two refusals."""

    def __init__(self, entered: threading.Event, wait_for: threading.Event) -> None:
        self.entered = entered
        self.wait_for = wait_for

    def as_integer_ratio(self) -> tuple[int, int]:
        return (1, 1)

    def __mul__(self, factor: int) -> _Infinity:
        self.entered.set()
        self.wait_for.wait(timeout=5)
        return _Infinity()

    def __str__(self) -> str:
        return "1.0"


class _Refusing:
    """A number whose as_integer_ratio() raises TypeError instead of giving a ratio."""

    def as_integer_ratio(self) -> tuple[int, int]:
        raise TypeError

    def __str__(self) -> str:
        return "refusing"


class _Broken:
    """A number whose as_integer_ratio() does not give a fraction."""

    def __init__(self, ratio: object) -> None:
        self.ratio = ratio

    def as_integer_ratio(self) -> tuple[int, int]:
        return self.ratio  # type: ignore[return-value]

    def __str__(self) -> str:
        return "broken"


class TestTheAdviceWhenRefusing:
    """The margin is a quarter of the common unit, so noise n needs a unit above 4 x n."""

    @pytest.mark.parametrize(
        ("noise", "shown", "unit"),
        [
            (Decimal("0.3"), "0.3", "1.2"),
            (Fraction(3, 10), "3/10", "6/5"),
            (1, "1", "4"),
            (_Whole(1), "1", "4"),
            (_Scalar(0.3), "0.3", "1.2"),
            (_Ratio(3, 10), "3/10", "6/5"),
            (_LyingInt(1), "1", "4"),
            (_LyingFloat(0.3), "0.3", "1.2"),
            (_LyingFraction(3, 10), "3/10", "6/5"),
        ],
    )
    def test_the_refusal_names_the_common_unit_the_noise_needs(
        self, noise: object, shown: str, unit: str
    ) -> None:
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=noise)  # type: ignore[arg-type]
        assert str(error.value) == (
            f"noise {shown} is not below the noise limit 1/4 of these waves, so the distance "
            f"cannot be guaranteed; use waves whose common unit is more than {unit}, or less "
            "noisy readings"
        )

    @pytest.mark.parametrize(
        "context",
        [Context(prec=2), Context(prec=2, traps=[Inexact])],
    )
    def test_the_advice_for_a_decimal_does_not_depend_on_the_decimal_context(
        self, context: Context
    ) -> None:
        with localcontext(context), pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=Decimal("0.3333333"))
        assert str(error.value) == (
            "noise 0.3333333 is not below the noise limit 1/4 of these waves, so the "
            "distance cannot be guaranteed; use waves whose common unit is more than "
            "1.3333332, or less noisy readings"
        )

    @pytest.mark.parametrize(
        ("noise", "shown", "unit"),
        [
            (
                1.7e308,
                "1.7e+308",
                "6799999999999999755323183154639926973333…93299179421358358528 (309 characters)",
            ),
            (_Overflowing(), "60000.0", "240000"),
            (_Opaque(), "0.3", "6/5"),
        ],
        ids=["float", "own-kind", "opaque-product"],
    )
    def test_advice_the_kind_of_the_noise_cannot_show_is_given_exactly(
        self, noise: object, shown: str, unit: str
    ) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(NoGuaranteeError) as error:
                Waves(3, 5, 7).locate((1, 2, 3), noise=noise)  # type: ignore[arg-type]
        assert str(error.value) == (
            f"noise {shown} is not below the noise limit 1/4 of these waves, so the distance "
            f"cannot be guaranteed; use waves whose common unit is more than {unit}, or less "
            "noisy readings"
        )

    def test_an_overflow_warning_of_the_noise_is_left_to_the_caller(self) -> None:
        with pytest.warns(RuntimeWarning), pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=_Overflowing())
        assert str(error.value) == (
            "noise 60000.0 is not below the noise limit 1/4 of these waves, so the distance "
            "cannot be guaranteed; use waves whose common unit is more than 240000, or less "
            "noisy readings"
        )

    def test_two_refusals_at_once_leave_the_warning_filters_as_they_were(self) -> None:
        # The first multiplication starts, the second starts, the first ends, the second ends.
        first_in, second_in, first_done = threading.Event(), threading.Event(), threading.Event()

        def refuse(noise: _Meeting, done: threading.Event | None = None) -> None:
            with pytest.raises(NoGuaranteeError):
                Waves(3, 5, 7).locate((1, 2, 3), noise=noise)
            if done is not None:
                done.set()

        with warnings.catch_warnings():
            before = list(warnings.filters)
            first = threading.Thread(
                target=refuse, args=(_Meeting(first_in, second_in), first_done)
            )
            second = threading.Thread(target=refuse, args=(_Meeting(second_in, first_done),))
            first.start()
            first_in.wait(timeout=5)
            second.start()
            first.join(timeout=5)
            second.join(timeout=5)
            assert warnings.filters == before


class TestOtherNumbers:
    def test_a_number_that_refuses_to_be_whole_is_not_an_end(self) -> None:
        with pytest.raises(TypeError) as error:
            Waves(3, 5, 7).locate((1, _NotWhole(), 2), noise=0)
        assert str(error.value) == (
            "end 1 must be a number such as an int, float or Fraction, got _NotWhole"
        )

    def test_decimals_are_taken_at_their_exact_value(self) -> None:
        ends = (Decimal("2.6"), Decimal("3.4"), Decimal("2.4"))
        assert Waves(3, 5, 7).locate(ends, noise=Decimal("0.2")) == Fraction(352, 15)

    def test_whole_numbers_that_are_not_ints(self) -> None:
        waves = Waves(_Whole(3), _Whole(5), _Whole(7))
        assert waves.lengths == (3, 5, 7)
        assert waves.locate((_Whole(2), _Whole(3), _Whole(2)), noise=0) == 23
        assert waves.ends(_Whole(23)) == (Fraction(2), Fraction(3), Fraction(2))

    def test_a_number_whose_ratio_raises_a_type_error(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, _Refusing(), 2), noise=0)
        assert str(error.value) == (
            "end 1 is refusing; its as_integer_ratio() raised TypeError, so it does not say "
            "which fraction it is"
        )

    @pytest.mark.usefixtures("int_print_limit")
    @pytest.mark.parametrize(
        ("ends", "noise", "named"),
        [
            ((1, 2, 3), Decimal("1e4300"), "noise is 1E+4300"),
            ((1, Decimal("1e-4300"), 2), 0, "end 1 is 1E-4300"),
        ],
        ids=["huge", "tiny"],
    )
    def test_a_decimal_too_long_to_take_exactly(
        self, ends: tuple[int | Decimal, ...], noise: int | Decimal, named: str
    ) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate(ends, noise=noise)
        assert str(error.value) == (
            f"{named}; taken exactly it would have more than 4300 digits, Python's limit on "
            "long numbers"
        )

    @pytest.mark.usefixtures("int_print_limit")
    @pytest.mark.parametrize(
        ("noise", "shown"),
        [
            (Decimal("1" * 4301), f"{'1' * 40}…{'1' * 20} (4301 characters)"),
            (Decimal("1" * 4301 + "E-1"), f"{'1' * 40}…{'1' * 18}.1 (4302 characters)"),
        ],
        ids=["whole", "fraction"],
    )
    def test_every_digit_of_a_long_decimal_counts(self, noise: Decimal, shown: str) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=noise)
        assert str(error.value) == (
            f"noise is {shown}; taken exactly it would have more than 4300 digits, Python's "
            "limit on long numbers"
        )

    @pytest.mark.usefixtures("int_print_limit")
    @pytest.mark.parametrize(
        ("noise", "shown", "unit"),
        [
            (
                Decimal("1" * 4300),
                f"{'1' * 40}…{'1' * 20} (4300 characters)",
                f"{'4' * 40}…{'4' * 20} (4300 characters)",
            ),
            (
                Decimal("1" * 4300 + "E-1"),
                f"{'1' * 40}…{'1' * 18}.1 (4301 characters)",
                f"{'4' * 40}…{'4' * 18}.4 (4301 characters)",
            ),
        ],
        ids=["whole", "fraction"],
    )
    def test_a_long_decimal_of_4300_digits_is_read(
        self, noise: Decimal, shown: str, unit: str
    ) -> None:
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=noise)
        assert str(error.value) == (
            f"noise {shown} is not below the noise limit 1/4 of these waves, so the distance "
            f"cannot be guaranteed; use waves whose common unit is more than {unit}, or less "
            "noisy readings"
        )

    @pytest.mark.usefixtures("int_print_limit", "deadline")
    def test_a_huge_exponent_is_refused_at_once(self) -> None:
        # Taken exactly, this would be a number of a hundred million digits: minutes of work.
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=Decimal("1e100000000"))
        assert str(error.value) == (
            "noise is 1E+100000000; taken exactly it would have more than 4300 digits, "
            "Python's limit on long numbers"
        )

    @pytest.mark.usefixtures("int_print_limit")
    @pytest.mark.parametrize(
        "written",
        [
            "1E-4299",
            "1.000E-4299",
            "1000E-4302",
        ],
    )
    def test_a_decimal_just_within_the_limit_is_taken_exactly(self, written: str) -> None:
        # The same value, a denominator of 4300 digits, however it is written.
        tiny = Decimal(written)
        assert Waves(3, 5, 7).locate((tiny, 0, 0), noise=Fraction(1, 10)) == Fraction(
            1, 3 * 10**4299
        )

    @pytest.mark.usefixtures("int_print_limit")
    def test_a_huge_decimal_just_within_the_limit_is_read(self) -> None:
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=Decimal("1e4299"))  # 4300 digits
        assert str(error.value) == (
            "noise 1E+4299 is not below the noise limit 1/4 of these waves, so the distance "
            "cannot be guaranteed; use waves whose common unit is more than 4E+4299, or less "
            "noisy readings"
        )

    @pytest.mark.usefixtures("int_print_limit")
    def test_zero_is_short_whatever_its_exponent(self) -> None:
        assert Waves(3, 5, 7).locate((Decimal("0e5000"), 0, 0), noise=0) == 0

    @pytest.mark.parametrize("int_print_limit", [5000, 0], indirect=True)
    @pytest.mark.usefixtures("int_print_limit")
    def test_the_limit_is_the_one_python_has_now(self) -> None:
        ends = (Decimal("1e-4500"), 0, 0)
        assert Waves(3, 5, 7).locate(ends, noise=Fraction(1, 10)) == Fraction(1, 3 * 10**4500)

    @pytest.mark.parametrize("end", [Decimal("NaN"), Decimal("sNaN"), Decimal("-Infinity")])
    def test_a_decimal_end_that_is_not_a_finite_number(self, end: Decimal) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, end, 2), noise=0)
        assert str(error.value) == f"end 1 is {end}; it must be a finite number"

    @pytest.mark.parametrize(
        ("ratio", "shown"),
        [
            ((1, 0), "(1, 0)"),
            ((1.5, 2), "(1.5, 2)"),
            ((Fraction(1, 2), 1), "(Fraction(1, 2), 1)"),
            ((1, 2, 3), "(1, 2, 3)"),
            (None, "None"),
        ],
    )
    def test_a_number_whose_ratio_is_not_a_fraction(self, ratio: object, shown: str) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, _Broken(ratio), 2), noise=0)
        assert str(error.value) == (
            f"end 1 is broken; its as_integer_ratio() gave {shown}, which is not a fraction"
        )

    def test_a_long_ratio_is_cut_short_in_the_message(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, _Broken("9" * 1_000_000), 2), noise=0)
        assert str(error.value) == (
            f"end 1 is broken; its as_integer_ratio() gave {'9' * 40}…{'9' * 20} (1000000 "
            "characters), which is not a fraction"
        )

    def test_a_long_value_full_of_slashes_is_cut_short(self) -> None:
        # Only the first slash splits a value, so a fraction keeps its slash and the rest of
        # a long value is shortened as one part.
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, _Broken("/" * 1_000_000), 2), noise=0)
        assert str(error.value) == (
            f"end 1 is broken; its as_integer_ratio() gave /{'/' * 40}…{'/' * 20} (999999 "
            "characters), which is not a fraction"
        )


class TestOtherWaves:
    def test_the_order_of_the_waves_does_not_matter(self) -> None:
        ends = (Fraction(5, 2), Fraction(5, 2), Fraction(7, 2))
        assert Waves(7, 3, 5).locate(ends, noise=0) == Fraction(47, 2)

    def test_a_wave_of_a_single_unit(self) -> None:
        assert Waves(2, 6).locate((1, 5), noise=0) == 5

    def test_a_larger_common_unit_survives_more_noise(self) -> None:
        # 23.5 m ends at 5.5 on 6 m and 3.5 on 10 m; both are read 0.4 m off.
        ends = (Fraction("5.9"), Fraction("3.1"))
        assert Waves(6, 10).locate(ends, noise=Fraction("0.4")) == Fraction(47, 2)

    def test_just_above_zero_the_answer_wraps_to_just_below_the_reach(self) -> None:
        # True distance 0.02 m, every end read 0.05 m short, which wraps each one.
        ends = (Fraction("2.97"), Fraction("4.97"), Fraction("6.97"))
        assert Waves(3, 5, 7).locate(ends, noise=Fraction("0.05")) == Fraction("104.97")

    def test_noise_just_below_the_limit_is_accepted(self) -> None:
        assert Waves(3, 5, 7).locate((0, 0, 0), noise=Fraction(1, 4) - Fraction(1, 10**9)) == 0


# The guarantee, checked on random waves, distances and errors.


@given(_measurements())
def test_below_the_noise_limit_the_answer_is_within_the_noise(
    measurement: tuple[Waves, Fraction, list[Fraction]],
) -> None:
    waves, distance, errors = measurement
    ends = [
        (distance + error) % length for error, length in zip(errors, waves.lengths, strict=True)
    ]
    noise = max(abs(error) for error in errors)
    found = waves.locate(ends, noise=noise)
    assert 0 <= found < waves.reach
    assert _around_the_circle(found, distance, waves.reach) <= noise


@given(_measurements())
def test_understated_noise_below_the_limit_never_jumps(
    measurement: tuple[Waves, Fraction, list[Fraction]],
) -> None:
    # Half the spread of the real errors is never more than the real noise, and it is the
    # least the spread check lets through, so usir always answers: the answer may break the
    # stated promise, but it stays within the real noise, which stays below the limit.
    waves, distance, errors = measurement
    ends = [
        (distance + error) % length for error, length in zip(errors, waves.lengths, strict=True)
    ]
    stated = (max(errors) - min(errors)) / 2
    found = waves.locate(ends, noise=stated)
    assert _around_the_circle(found, distance, waves.reach) <= max(abs(error) for error in errors)


@given(_measurements())
def test_noiseless_ends_round_trip_exactly(
    measurement: tuple[Waves, Fraction, list[Fraction]],
) -> None:
    waves, distance, _ = measurement
    assert waves.locate(waves.ends(distance), noise=0) == distance


@given(_measurements())
def test_noiseless_ends_fit_their_waves(
    measurement: tuple[Waves, Fraction, list[Fraction]],
) -> None:
    waves, distance, _ = measurement
    assert all(
        0 <= end < length for end, length in zip(waves.ends(distance), waves.lengths, strict=True)
    )


class TestNoiseCheckedAgainstTheEnds:
    def test_an_error_every_wave_shares_looks_like_another_distance(self) -> None:
        # 23.5 m with every end read 0.2 m long, as a fixed delay would: 2.7, 3.7 and 2.7
        # are exactly the ends of 23.7 m, so no check can tell them apart.
        ends = (Fraction("2.7"), Fraction("3.7"), Fraction("2.7"))
        assert Waves(3, 5, 7).locate(ends, noise=Fraction("0.1")) == Fraction("23.7")

    def test_ends_that_disagree_more_than_the_noise_allows_are_refused(self) -> None:
        # The unlucky ends again, now claimed to be off by at most 0.1 m: the waves then
        # give 2, 2.4 and 2 m, which cannot all be within 0.1 m of one distance.
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate((2, 2.4, 2), noise=0.1)
        assert str(error.value) == (
            "the ends disagree by more than the stated noise 0.1 allows, "
            "so they are noisier than stated and the distance cannot be guaranteed"
        )

    def test_ends_that_fit_no_distance_cannot_be_called_exact(self) -> None:
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate((0, Fraction(1, 2), 0), noise=0)
        assert str(error.value) == (
            "the ends disagree by more than the stated noise 0 allows, "
            "so they are noisier than stated and the distance cannot be guaranteed"
        )

    def test_waves_may_not_disagree_by_more_than_twice_the_noise(self) -> None:
        # The 5 m wave says 23.75 m, the others 23.5 m: 0.25 m apart, over twice 0.1 m.
        ends = (Fraction(5, 2), Fraction(15, 4), Fraction(5, 2))
        with pytest.raises(NoGuaranteeError):
            Waves(3, 5, 7).locate(ends, noise=Fraction("0.1"))

    def test_waves_may_disagree_by_exactly_twice_the_noise(self) -> None:
        # 23.5 m read 0.1 m long on 3 m and 0.1 m short on 5 m: 23.6 and 23.4 m.
        ends = (Fraction("2.6"), Fraction("3.4"), Fraction("2.5"))
        assert Waves(3, 5, 7).locate(ends, noise=Fraction("0.1")) == Fraction(47, 2)


class TestRefusedMeasurements:
    def test_ends_may_come_from_any_iterable(self) -> None:
        ends = (end for end in (Fraction(5, 2), Fraction(7, 2), Fraction(5, 2)))
        assert Waves(3, 5, 7).locate(ends, noise=0) == Fraction(47, 2)

    @pytest.mark.parametrize(
        ("ends", "type_name"),
        [
            (23, "int"),
            ("232", "str"),
            (b"\x02\x03\x02", "bytes"),
            (bytearray(b"\x02\x03\x02"), "bytearray"),
            ({2, 3, 4}, "set"),
            (frozenset({2, 3, 4}), "frozenset"),
            ({2: "a", 3: "b", 4: "c"}, "dict"),
        ],
    )
    def test_ends_that_cannot_carry_one_end_per_wave_in_order(
        self, ends: object, type_name: str
    ) -> None:
        with pytest.raises(TypeError) as error:
            Waves(3, 5, 7).locate(ends, noise=0)  # type: ignore[arg-type]
        assert str(error.value) == (
            f"ends must be numbers in wave order, such as a list or a tuple, got {type_name}"
        )

    def test_too_few_ends(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, 2), noise=0)
        assert str(error.value) == "expected 3 ends, one per wave, got 2"

    def test_too_many_ends(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5).locate((1, 2, 3), noise=0)
        assert str(error.value) == "expected 2 ends, one per wave, got more"

    def test_endless_ends_are_refused_after_one_too_many(self, endless: Iterator[int]) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate(endless, noise=0)
        assert str(error.value) == "expected 3 ends, one per wave, got more"

    def test_only_one_value_past_the_waves_is_read(self) -> None:
        values = iter(range(10))
        with pytest.raises(InvalidMeasurementError):
            Waves(3, 5, 7).locate(values, noise=0)
        assert list(values) == [4, 5, 6, 7, 8, 9]

    def test_an_end_as_long_as_its_wavelength(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, 5, 2), noise=0)
        assert str(error.value) == (
            "end 1 is 5; it must be at least 0 and less than its wavelength 5"
        )

    def test_a_negative_end(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, 2, -0.5), noise=0)
        assert str(error.value) == (
            "end 2 is -0.5; it must be at least 0 and less than its wavelength 7"
        )

    @pytest.mark.parametrize("end", [float("nan"), float("inf"), float("-inf")])
    def test_an_end_that_is_not_a_finite_number(self, end: float) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, end, 2), noise=0)
        assert str(error.value) == f"end 1 is {end}; it must be a finite number"

    @pytest.mark.parametrize(
        ("end", "type_name"), [(True, "bool"), ("1", "str"), (None, "NoneType")]
    )
    def test_an_end_that_is_not_a_number(self, end: object, type_name: str) -> None:
        with pytest.raises(TypeError) as error:
            Waves(3, 5, 7).locate((1, end, 2), noise=0)  # type: ignore[arg-type]
        assert (
            str(error.value)
            == f"end 1 must be a number such as an int, float or Fraction, got {type_name}"
        )

    def test_negative_noise(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=-0.1)
        assert str(error.value) == "noise is -0.1; it cannot be negative"

    def test_noise_that_is_not_a_finite_number(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=float("nan"))
        assert str(error.value) == "noise is nan; it must be a finite number"

    def test_noise_that_is_not_a_number(self) -> None:
        with pytest.raises(TypeError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise="0.1")  # type: ignore[arg-type]
        assert (
            str(error.value) == "noise must be a number such as an int, float or Fraction, got str"
        )

    def test_noise_exactly_at_the_limit(self) -> None:
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=Fraction(1, 4))
        assert str(error.value) == (
            "noise 1/4 is not below the noise limit 1/4 of these waves, so the distance "
            "cannot be guaranteed; use waves whose common unit is more than 1, or less noisy "
            "readings"
        )

    def test_the_ends_are_checked_before_the_noise(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).locate((1, 2), noise=1)
        assert str(error.value) == "expected 3 ends, one per wave, got 2"


class TestNoiselessEnds:
    def test_a_distance_of_zero(self) -> None:
        assert Waves(3, 5, 7).ends(0) == (Fraction(0), Fraction(0), Fraction(0))

    @pytest.mark.parametrize(
        ("distance", "shown"),
        [(10**79, "1" + "0" * 79), (10**80, f"1{'0' * 39}…{'0' * 20} (81 characters)")],
        ids=["80 digits", "81 digits"],
    )
    def test_a_value_of_more_than_80_characters_is_shortened(
        self, distance: int, shown: str
    ) -> None:
        with pytest.raises(OutOfReachError) as error:
            Waves(3, 5, 7).ends(distance)
        assert str(error.value) == (
            f"distance {shown} is out of reach: these waves tell apart distances from 0 up "
            "to, but not including, 105"
        )

    def test_a_long_value_keeps_its_end_and_tells_its_length(self) -> None:
        # Cut from the front, this fraction and 10**80 both read 1000...0: the /3 and the
        # size of the number would be lost.
        with pytest.raises(OutOfReachError) as error:
            Waves(3, 5, 7).ends(Fraction(10**90 + 1, 3))
        assert str(error.value) == (
            f"distance 1{'0' * 39}…{'0' * 19}1 (91 characters)/3 is out of reach: these "
            "waves tell apart distances from 0 up to, but not including, 105"
        )

    @pytest.mark.parametrize(
        ("distance", "shown"),
        [
            (Fraction(10**53 + 1, 10**50), f"1{'0' * 52}1/1{'0' * 50}"),
            (
                Fraction(10**100 + 1, 10**90),
                f"1{'0' * 39}…{'0' * 19}1 (101 characters)/1{'0' * 39}…{'0' * 20} (91 characters)",
            ),
        ],
        ids=["parts short", "parts long"],
    )
    def test_a_long_fraction_keeps_its_slash(self, distance: Fraction, shown: str) -> None:
        # Shortened as one text, the slash fell in the cut middle, and the fraction read like
        # a whole number.
        with pytest.raises(OutOfReachError) as error:
            Waves(3, 5, 7).ends(distance)
        assert str(error.value) == (
            f"distance {shown} is out of reach: these waves tell apart distances from 0 up "
            "to, but not including, 105"
        )

    def test_a_distance_at_the_reach_is_out_of_reach(self) -> None:
        with pytest.raises(OutOfReachError) as error:
            Waves(3, 5, 7).ends(105)
        assert str(error.value) == (
            "distance 105 is out of reach: these waves tell apart distances from 0 up to, "
            "but not including, 105"
        )

    def test_a_negative_distance_is_out_of_reach(self) -> None:
        with pytest.raises(OutOfReachError) as error:
            Waves(3, 5, 7).ends(-0.5)
        assert str(error.value) == (
            "distance -0.5 is out of reach: these waves tell apart distances from 0 up to, "
            "but not including, 105"
        )

    def test_a_distance_that_is_not_a_finite_number(self) -> None:
        with pytest.raises(InvalidMeasurementError) as error:
            Waves(3, 5, 7).ends(float("inf"))
        assert str(error.value) == "distance is inf; it must be a finite number"

    def test_a_distance_that_is_not_a_number(self) -> None:
        with pytest.raises(TypeError) as error:
            Waves(3, 5, 7).ends("23")  # type: ignore[arg-type]
        assert (
            str(error.value)
            == "distance must be a number such as an int, float or Fraction, got str"
        )
