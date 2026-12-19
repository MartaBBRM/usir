"""How Usir reads a number: a subclass through its base type, a proxy through itself."""

import subprocess
import sys
from decimal import Decimal
from fractions import Fraction
from operator import index, mul

import pytest

from usir import NoGuaranteeError, Waves


class _TenthFloat(float):
    """A float that claims to be 1/10, whatever it holds."""

    def as_integer_ratio(self) -> tuple[int, int]:
        return (1, 10)


class _TenthFraction(Fraction):
    """A Fraction that claims to be 1/10, whatever it holds."""

    def as_integer_ratio(self) -> tuple[int, int]:
        return (1, 10)


class _TenthDecimal(Decimal):
    """A Decimal that claims to be 1/10, whatever it holds."""

    def as_integer_ratio(self) -> tuple[int, int]:
        return (1, 10)


class _SevenFloat(float):
    """A float that claims to be the whole number 7, whatever it holds."""

    def __index__(self) -> int:
        return 7


class _DisguisedFloat(float):
    """A float that hides its own class, and claims to be 1/10 or the whole number 7."""

    @property  # type: ignore[misc]
    def __class__(self) -> type:
        return float

    def as_integer_ratio(self) -> tuple[int, int]:
        return (1, 10)

    def __index__(self) -> int:
        return 7


_LIARS = [_TenthFloat, _TenthFraction, _TenthDecimal, _SevenFloat, _DisguisedFloat]
_WHOLE_LIARS = [_SevenFloat, _DisguisedFloat]


class TestSubclassesAreReadThroughTheirBaseType:
    @pytest.mark.parametrize("liar", _LIARS)
    def test_a_distance(self, liar: type[float | Fraction | Decimal]) -> None:
        assert Waves(3, 5, 7).ends(liar("23.5")) == Waves(3, 5, 7).ends(Fraction(47, 2))

    @pytest.mark.parametrize("liar", _LIARS)
    def test_an_end(self, liar: type[float | Fraction | Decimal]) -> None:
        # The wall 23.5 m away ends at 2.5, 3.5 and 2.5.
        assert Waves(3, 5, 7).locate((2.5, 3.5, liar("2.5")), noise=0) == Fraction(47, 2)

    @pytest.mark.parametrize("liar", _LIARS)
    def test_the_noise(self, liar: type[float | Fraction | Decimal]) -> None:
        # The same wall, with two ends read 0.2 m off in opposite directions.
        ends = (Fraction("2.7"), Fraction("3.3"), Fraction("2.5"))
        assert Waves(3, 5, 7).locate(ends, noise=liar("0.2")) == Fraction(47, 2)

    @pytest.mark.parametrize("liar", _WHOLE_LIARS)
    def test_a_wavelength(self, liar: type[float]) -> None:
        with pytest.raises(TypeError) as error:
            Waves(liar(3.0), 5)  # type: ignore[arg-type]
        assert str(error.value) == (
            f"a wavelength must be an int, got {liar.__name__}; measure in a unit fine "
            "enough to make it whole, such as millimetres"
        )


class _Proxy:
    """Stands in for a number, as wrapt and lazy-object-proxy do: it reports the class of
    the number and passes everything on to it."""

    def __init__(self, wrapped: float | Fraction | Decimal) -> None:
        self.wrapped = wrapped

    @property  # type: ignore[misc]
    def __class__(self) -> type:
        return type(self.wrapped)

    def __getattr__(self, name: str) -> object:
        return getattr(self.wrapped, name)

    def __index__(self) -> int:
        return index(self.wrapped)  # type: ignore[arg-type]

    def as_integer_ratio(self) -> tuple[int, int]:
        return self.wrapped.as_integer_ratio()

    def __mul__(self, factor: int) -> object:
        return mul(self.wrapped, factor)

    def __str__(self) -> str:
        return str(self.wrapped)


class TestProxiesAreReadThroughThemselves:
    @pytest.mark.parametrize("distance", [23.5, Fraction(47, 2), Decimal("23.5"), 23])
    def test_a_distance(self, distance: float | Fraction | Decimal) -> None:
        assert Waves(3, 5, 7).ends(_Proxy(distance)) == Waves(3, 5, 7).ends(distance)

    @pytest.mark.parametrize("end", [2.1, Fraction(21, 10), Decimal("2.1"), 2])
    def test_an_end(self, end: float | Fraction | Decimal) -> None:
        # A wall 23 m away ends at 2, 3 and 2; the last end may be read 0.1 m long.
        def found(last: object) -> Fraction:
            return Waves(3, 5, 7).locate((2, 3, last), noise=Fraction(1, 5))  # type: ignore[arg-type]

        assert found(_Proxy(end)) == found(end)

    @pytest.mark.parametrize(
        ("noise", "unit"),
        [(0.3, "1.2"), (Fraction(3, 10), "6/5"), (Decimal("0.3"), "1.2"), (1, "4")],
    )
    def test_the_advice_for_the_noise(self, noise: float | Fraction | Decimal, unit: str) -> None:
        with pytest.raises(NoGuaranteeError) as error:
            Waves(3, 5, 7).locate((1, 2, 3), noise=_Proxy(noise))
        assert str(error.value) == (
            f"noise {noise} is not below the noise limit 1/4 of these waves, so the distance "
            f"cannot be guaranteed; use waves whose common unit is more than {unit}, or less "
            "noisy readings"
        )

    def test_a_wavelength(self) -> None:
        assert Waves(_Proxy(3), _Proxy(5)).lengths == (3, 5)


class _PretendInt:
    """Not a number of any standard kind, but says it is an int and has an exact ratio."""

    @property  # type: ignore[misc]
    def __class__(self) -> type:
        return int

    def as_integer_ratio(self) -> tuple[int, int]:
        return (3, 1)


def test_a_wavelength_that_only_says_it_is_an_int() -> None:
    with pytest.raises(TypeError) as error:
        Waves(_PretendInt(), 5)  # type: ignore[arg-type]
    assert str(error.value) == (
        "a wavelength must be an int, got _PretendInt; measure in a unit fine enough to "
        "make it whole, such as millimetres"
    )


_STRICT_DEFAULT_CONTEXT = """
import decimal

decimal.DefaultContext.clamp = 1
decimal.DefaultContext.traps[decimal.Clamped] = True

from usir import NoGuaranteeError, Waves

try:
    Waves(3, 5, 7).locate((1, 2, 3), noise=decimal.Decimal("1E+5"))
except NoGuaranteeError as error:
    print(error)
"""


def test_the_decimal_context_python_starts_with_does_not_reach_usir() -> None:
    # Usir's exact context is made when it is imported, from whatever DefaultContext is then,
    # so the test sets DefaultContext before importing Usir, in a fresh interpreter.
    result = subprocess.run(  # noqa: S603  # runs this same Python, with code from this test
        [sys.executable, "-c", _STRICT_DEFAULT_CONTEXT],
        capture_output=True,
        text=True,
        check=False,
    )
    # Both streams, so that an error inside Usir shows its traceback when the test fails.
    assert (result.stdout, result.stderr) == (
        (
            "noise 1E+5 is not below the noise limit 1/4 of these waves, so the distance "
            "cannot be guaranteed; use waves whose common unit is more than 4E+5, or less "
            "noisy readings\n"
        ),
        "",
    )
