"""The wavelengths a distance is measured with, and how a distance is found from them."""

from __future__ import annotations

import sys
from collections.abc import Iterable, Mapping
from collections.abc import Set as AbstractSet
from contextlib import suppress
from dataclasses import dataclass
from decimal import MAX_EMAX, MAX_PREC, MIN_EMIN, Context, Decimal, localcontext
from fractions import Fraction
from itertools import combinations, islice
from math import gcd, lcm
from operator import index, mul
from statistics import mean
from typing import TYPE_CHECKING, Protocol, SupportsIndex, TypeGuard, TypeVar, runtime_checkable

from aset import Basis

from usir._errors import (
    InvalidMeasurementError,
    InvalidWavesError,
    NoGuaranteeError,
    OutOfReachError,
    printable,
)

if TYPE_CHECKING:
    from collections.abc import Sequence


@runtime_checkable
class _Exact(Protocol):
    """A number that can say exactly which fraction it is."""

    def as_integer_ratio(self) -> tuple[int, int]:
        """Return the numerator and the denominator."""
        ...


# Not exported, on purpose: the public API stays small, and the alias would promise more
# than it checks. isinstance(True, Number) is true, yet Usir refuses bools, and the same
# goes for NumPy arrays that Usir refuses; only Usir's own reading of a number decides.
Number = SupportsIndex | _Exact
"""A length, an end or a noise level: an int (or a NumPy integer), or any number that can
say exactly which fraction it is, such as a float, a Fraction, a Decimal or a NumPy float.
Each is taken at its exact value, so nothing is rounded on the way in: every finite float
is a fraction whose denominator is a power of two."""

_Kind = TypeVar("_Kind")

_FEWEST_WAVES = 2
"""One wave cannot tell how many whole cycles it made, so it takes at least two."""

_FULL_TURN = 360
"""Degrees in one full turn of phase."""

_LOWEST_PHASE = -180
"""Phases are taken from here up to a full turn, so both common ways of writing an angle
work: 0 up to 360 degrees, and -180 up to 180 as atan2 gives it. -90 is the same direction
as 270, not another value. A full turn itself is taken as 0, since a device that rounds
359.97 degrees shows 360; anything outside both ways is refused as a likely mistake."""

_EXACT_DECIMALS = Context(prec=MAX_PREC, Emax=MAX_EMAX, Emin=MIN_EMIN, clamp=0, traps=[])
"""Decimal arithmetic that never rounds, whatever decimal context the caller has set.

Fields left out are copied from DefaultContext as it is when Usir is imported, which the
caller may have changed: clamp=1 there gave other digits or, trapped, an error. traps=[] is
only a safeguard: at this precision and these exponents nothing here rounds, overflows or
is clamped, so no signal is raised and a test cannot tell it is there."""

_SAFE_SHARE = 4
"""Noise is safe below a quarter of the common unit. Two ends are compared through their
difference, which without noise is a whole number of units. Rounding it lands on the right
number while it is off by less than half a unit, and the two ends may err in opposite
directions, so each of them gets half of that half."""


def _number(value: object) -> _Exact | None:
    """Return *value* as a number Usir can read exactly, or None if it is not one.

    Standard numbers are checked first: they are the usual case, and much quicker to
    recognise than the protocols that other numbers are checked against.
    Bools are not numbers here: True is neither a wavelength nor a distance, and anything
    that says it is a bool, such as a proxy of one, is refused too.
    """
    if isinstance(value, bool):
        return None
    standard = _standard(value)
    if standard is not None:
        return standard
    return _other_number(value)


def _standard(value: object) -> int | float | Fraction | Decimal | None:
    """Return a standard number as a plain int, float, Fraction or Decimal, else None.

    The real type decides, not __class__, which a subclass or a proxy can change. So a
    subclass is read through its base type, never through methods it may override, and
    cannot pass for another number; a proxy is not a standard number, whatever it says.
    """
    if _is(value, int):
        # Only for speed: without this branch an int would still be read correctly, as
        # operator.index returns a plain int and ignores the __index__ of an int subclass.
        return int.__index__(value)
    if _is(value, float):
        return float.__float__(value)
    if _is(value, Fraction):
        return Fraction(*Fraction.as_integer_ratio(value))
    if _is(value, Decimal):
        # The constructor copies another Decimal's digits without calling its methods.
        return Decimal(value)
    return None


def _is(value: object, kind: type[_Kind]) -> TypeGuard[_Kind]:
    """Tell whether the real type of *value* is *kind* or a subclass of it."""
    return issubclass(type(value), kind)


def _other_number(value: object) -> _Exact | None:
    """Return a number of another kind as Usir reads it, or None if it is not a number.

    A whole number such as a NumPy integer comes back as an int; any other number that can
    say exactly which fraction it is, such as a NumPy float, comes back as itself.
    """
    if isinstance(value, SupportsIndex):
        # Some objects offer __index__ only for some values, such as a NumPy array
        # holding one float: those are not whole numbers.
        with suppress(TypeError):
            return index(value)
    return value if isinstance(value, _Exact) else None


def _read(value: object, name: str) -> _Exact:
    """Return *value* as a number Usir can read exactly; refuse anything else."""
    number = _number(value)
    if number is None:
        msg = (
            f"{name} must be a number such as an int, float or Fraction, got {type(value).__name__}"
        )
        raise TypeError(msg)
    return number


def _refuse_too_long(number: Decimal, name: str) -> None:
    """Refuse a Decimal too long to take exactly, past Python's limit on long numbers.

    A Decimal is short to write but may stand for a huge whole number, or a fraction with a
    huge denominator: 1e10000000 is ten million digits, and taking it exactly would take
    seconds and memory before anything could be checked. Python guards its long numbers the
    same way when it turns them into text, so Usir follows that limit
    (sys.set_int_max_str_digits); 0 means no limit.

    The digits are counted from the value, however it is written (1E-4299 and 1.000E-4299
    count the same), as an upper bound: a whole number counts its digits, and a fraction
    its digits or those of the power of ten it is divided by, whichever is more, though it
    may reduce to fewer (5E-4300 is 1/(2*10**4299)).
    """
    if not number.is_finite():
        return  # NaN and infinity are refused as not finite
    plain = number.normalize(_EXACT_DECIMALS)  # no trailing zeros; MAX_PREC rounds nothing
    digits = len(plain.as_tuple().digits)
    exponent = plain.adjusted() - digits + 1  # the exponent of the last digit
    # A whole number has digits + exponent digits; a fraction its own digits, or the 1 -
    # exponent digits of the power of ten it is divided by. The larger one is the bound.
    needed = max(digits, digits + exponent, 1 - exponent)
    limit = sys.get_int_max_str_digits()
    if limit and needed > limit:
        msg = (
            f"{name} is {printable(number)}; taken exactly it would have more than {limit} "
            "digits, Python's limit on long numbers"
        )
        raise InvalidMeasurementError(msg)


def _fraction(number: _Exact, name: str) -> Fraction:
    """Return *number* at its exact value; refuse one that is not finite.

    A number that cannot say which fraction it is, or says it in a way that is not a
    fraction (a zero denominator, a part that is not whole, or not two parts), is refused
    too, rather than left to fail with an error that does not name it.
    """
    if _is(number, Decimal):
        _refuse_too_long(number, name)
    try:
        ratio = number.as_integer_ratio()
    except (ValueError, OverflowError):
        msg = f"{name} is {printable(number)}; it must be a finite number"
        raise InvalidMeasurementError(msg) from None
    except TypeError:
        msg = (
            f"{name} is {printable(number)}; its as_integer_ratio() raised TypeError, so it "
            "does not say which fraction it is"
        )
        raise InvalidMeasurementError(msg) from None
    try:
        numerator, denominator = ratio
        exact = Fraction(index(numerator), index(denominator))
    except (TypeError, ValueError, ZeroDivisionError):
        msg = (
            f"{name} is {printable(number)}; its as_integer_ratio() gave {printable(ratio)}, "
            "which is not a fraction"
        )
        raise InvalidMeasurementError(msg) from None
    return exact


def _exact(value: object, name: str) -> Fraction:
    """Take a number at its exact value; refuse anything else."""
    return _fraction(_read(value, name), name)


def _times(number: _Exact, factor: int, exact: Fraction) -> str:
    """Show *number* times *factor* in the number's own kind, for a message.

    0.6 times 4 reads 2.4 and Decimal 0.3 reads 1.2, as the person who wrote the value
    would expect. Standard numbers are already plain, so a subclass cannot change the
    advice, and Decimals multiply exactly, whatever the caller's decimal context. Other
    numbers (NumPy floats) multiply themselves. A number that cannot, or whose product
    overflows to infinity, is shown through its *exact* fraction instead.

    NumPy warns about such an overflow, and the warning is left alone: silencing it would
    change the warning filters of the whole process, which a library must not touch. Where
    warnings are errors, it arrives here as an exception, and the exact fraction is shown.
    """
    try:
        with localcontext(_EXACT_DECIMALS):
            product = mul(number, factor)
        product.as_integer_ratio()  # infinity cannot say which fraction it is
    except (TypeError, AttributeError, OverflowError, RuntimeWarning):
        return printable(exact * factor)
    return printable(product)


def _wavelengths(lengths: Sequence[SupportsIndex]) -> tuple[int, ...]:
    """Check that every wavelength is a positive whole number; return them as plain ints."""
    plain = []
    for length in lengths:
        whole = _number(length)
        if not _is(whole, int):
            msg = (
                f"a wavelength must be an int, got {type(length).__name__}; "
                "measure in a unit fine enough to make it whole, such as millimetres"
            )
            raise TypeError(msg)
        plain.append(whole)
    for length in plain:
        if length < 1:
            msg = f"a wavelength must be positive, got {printable(length)}"
            raise InvalidWavesError(msg)
    return tuple(plain)


def _refuse_repeats(lengths: tuple[int, ...]) -> None:
    """Refuse a wave given twice: it measures nothing the first one did not."""
    for first, second in combinations(lengths, 2):
        if first == second:
            msg = f"wavelength {printable(first)} is given twice; a repeated wave adds no reach"
            raise InvalidWavesError(msg)


def _refuse_shared_factors(lengths: tuple[int, ...], unit: int) -> None:
    """Refuse wavelengths whose counts of the common unit share a factor.

    If they did, those two waves would line up again before every wave does, and
    distances that far apart would look the same to them.
    """
    for first, second in combinations(lengths, 2):
        shared = gcd(first // unit, second // unit)
        if shared != 1:
            msg = (
                f"wavelengths {printable(first)} and {printable(second)} are "
                f"{printable(first // unit)} and {printable(second // unit)} times the "
                f"common unit {printable(unit)}, and those counts share the factor "
                f"{printable(shared)}; pick wavelengths whose counts share no factor"
            )
            raise InvalidWavesError(msg)


def _turn(position: int, phase: object) -> Fraction:
    """Check one phase in degrees; return it as a part of a full turn, from 0 up to 1."""
    exact = _exact(phase, f"phase {position}")
    if not _LOWEST_PHASE <= exact <= _FULL_TURN:
        msg = (
            f"phase {position} is {printable(phase)}; it must be at least {_LOWEST_PHASE} "
            f"and at most {_FULL_TURN} degrees"
        )
        raise InvalidMeasurementError(msg)
    return exact % _FULL_TURN / _FULL_TURN


def _reading(position: int, end: object, length: int) -> tuple[int, Fraction]:
    """Check one end against its wavelength; pair them up."""
    exact = _exact(end, f"end {position}")
    if not 0 <= exact < length:
        msg = (
            f"end {position} is {printable(end)}; it must be at least 0 and less "
            f"than its wavelength {printable(length)}"
        )
        raise InvalidMeasurementError(msg)
    return length, exact


@dataclass(frozen=True, slots=True, init=False)
class Waves:
    """Wavelengths that measure a distance together, all whole multiples of a common unit.

    A wave read by its phase shows how far into its cycle the distance ends, like the
    minute hand of a clock without an hour hand: its *end*, from 0 up to its wavelength.
    Several wavelengths tell distances apart up to their :attr:`reach`. Because every
    wavelength is a whole number of the same :attr:`unit`, ends that are each off by less
    than :attr:`noise_limit` still point to the right distance.

    Wavelengths are ints: measure them in a unit fine enough to make them whole. Ends,
    noise and distances are given and returned in that same unit.

    Example:
        >>> waves = Waves(3, 5, 7)
        >>> waves.unit
        1
        >>> waves.reach
        105
        >>> waves.noise_limit
        Fraction(1, 4)
        >>> Waves(6, 10, 14).noise_limit
        Fraction(1, 2)
    """

    lengths: tuple[int, ...]
    """The wavelengths, in the order given."""

    def __init__(self, *lengths: SupportsIndex) -> None:
        """Check the wavelengths and keep them in the order given."""
        plain = _wavelengths(lengths)
        if len(plain) < _FEWEST_WAVES:
            msg = f"it takes at least {_FEWEST_WAVES} waves to measure, got {len(plain)}"
            raise InvalidWavesError(msg)
        _refuse_repeats(plain)
        _refuse_shared_factors(plain, gcd(*plain))
        object.__setattr__(self, "lengths", plain)

    @property
    def unit(self) -> int:
        """The largest length every wavelength is a whole number of.

        Example:
            >>> Waves(6, 10, 14).unit
            2
        """
        return gcd(*self.lengths)

    @property
    def reach(self) -> int:
        """How far the waves tell distances apart: from 0 up to, but not including, this.

        All the waves start a new cycle together only here, so a distance and the same
        distance plus the reach give the same ends.

        Example:
            >>> Waves(6, 10, 14).reach
            210
        """
        return lcm(*self.lengths)

    @property
    def noise_limit(self) -> Fraction:
        """Ends each off by strictly less than this still give the right distance.

        A quarter of the :attr:`unit`. Noise at or above it carries no guarantee.

        Example:
            >>> Waves(300, 500, 700).noise_limit
            Fraction(25, 1)
        """
        return Fraction(self.unit, _SAFE_SHARE)

    def ends(self, distance: Number) -> tuple[Fraction, ...]:
        """Show where *distance* ends on each wave: what noiseless readings would be.

        Only distances from 0 up to the :attr:`reach` can be shown: a longer one would end
        exactly where a shorter one does, so it is refused rather than silently confused.

        Example:
            >>> Waves(3, 5, 7).ends(23.5)
            (Fraction(5, 2), Fraction(7, 2), Fraction(5, 2))
        """
        exact = self._within_reach(distance)
        return tuple(exact % length for length in self.lengths)

    def phases(self, distance: Number) -> tuple[Fraction, ...]:
        """Show the phase, in degrees, each wave would show at *distance*, without noise.

        A phase is how far into its cycle the distance ends, as a part of a full turn of
        360 degrees: from 0 up to, but not including, 360.

        Example:
            >>> Waves(3, 5, 7).phases(23.5)
            (Fraction(300, 1), Fraction(252, 1), Fraction(900, 7))
        """
        exact = self._within_reach(distance)
        return tuple(exact % length / length * _FULL_TURN for length in self.lengths)

    def locate_phases(self, phases: Iterable[Number], *, noise: Number) -> Fraction:
        """Find the distance from noisy *phases* in degrees, one per wave.

        Each phase stands for the same part of its wavelength, so this is :meth:`locate`
        with phases instead of ends. Phases may be written from 0 up to 360 degrees or from
        -180 up to 180, as atan2 gives them: -90 is the same as 270, and 360, which a device
        that rounds its phases may show, the same as 0. They must be degrees, not radians.
        The *noise* stays in the unit of the wavelengths: it is how far an end may be off,
        not how many degrees.

        Example:
            >>> distance = Waves(3, 5, 7).locate_phases((300, 252, 128.6), noise=0.2)
            >>> round(float(distance), 2)
            23.5
        """
        given = self._one_per_wave(phases, "phases")
        readings = tuple(
            (length, _turn(position, given[position]) * length)
            for position, length in enumerate(self.lengths)
        )
        return self._locate(readings, noise, "phases")

    def _within_reach(self, distance: Number) -> Fraction:
        """Take *distance* exactly, refusing one the waves cannot tell apart."""
        exact = _exact(distance, "distance")
        if not 0 <= exact < self.reach:
            msg = (
                f"distance {printable(distance)} is out of reach: these waves tell apart "
                f"distances from 0 up to, but not including, {printable(self.reach)}"
            )
            raise OutOfReachError(msg)
        return exact

    def locate(self, ends: Iterable[Number], *, noise: Number) -> Fraction:
        """Find the distance from noisy *ends*, one per wave, each off by at most *noise*.

        If every end really is off by at most *noise*, and *noise* is below the
        :attr:`noise_limit`, the answer is within *noise* of the true distance. Distances
        wrap around at the :attr:`reach` like a clock face, so just above 0 the answer may
        come out just below the reach. At or above the limit nothing can be promised, and
        the distance is refused rather than guessed. If *noise* is understated but every
        end is still off by less than the limit, an answer may miss the stated promise,
        yet it stays within the real noise and never jumps to another distance.

        The stated *noise* is also checked against the ends themselves: if each end were
        off by at most *noise*, no two waves could disagree about the distance by more
        than twice that. Ends that do are refused, since they are noisier than stated.
        This catches many readings that are worse than stated, not all of them: very
        large errors can line up to look exactly like another distance, and an error that
        every wave shares, such as a fixed delay, looks like another distance however small
        it is, so calibrate it out first. State the noise
        as a bound with room to spare: a float such as 2.6 is not exactly 2.6, so ends
        that are off by exactly the stated noise can be refused.

        Example:
            >>> waves = Waves(3, 5, 7)
            >>> waves.locate((2.5, 3.5, 2.5), noise=0)
            Fraction(47, 2)
            >>> distance = waves.locate((2.6, 3.4, 2.4), noise=0.2)
            >>> round(float(distance), 2)
            23.47
        """
        return self._locate(self._readings(ends), noise, "ends")

    def _locate(
        self, readings: tuple[tuple[int, Fraction], ...], noise: Number, name: str
    ) -> Fraction:
        """Find the distance from checked *readings*, one per wave.

        *name* says what the caller gave, "ends" or "phases", so that a refusal names it.
        """
        stated = _read(noise, "noise")
        error = _fraction(stated, "noise")
        if error < 0:
            msg = f"noise is {printable(noise)}; it cannot be negative"
            raise InvalidMeasurementError(msg)
        if error >= self.noise_limit:
            msg = (
                f"noise {printable(noise)} is not below the noise limit "
                f"{printable(self.noise_limit)} of these waves, so the distance cannot be "
                "guaranteed; use waves whose common unit is more than "
                f"{_times(stated, _SAFE_SHARE, error)}, or less noisy readings"
            )
            raise NoGuaranteeError(msg)
        distances = self._distances(readings)
        if max(distances) - min(distances) > 2 * error:
            msg = (
                f"the {name} disagree by more than the stated noise {printable(noise)} allows, "
                "so they are noisier than stated and the distance cannot be guaranteed"
            )
            raise NoGuaranteeError(msg)
        return mean(distances) % self.reach

    def _one_per_wave(self, values: Iterable[Number], name: str) -> tuple[Number, ...]:
        """Check that *values* hold one number per wave, in wave order."""
        # Text and bytes iterate as characters and small ints, and sets and dicts lose the
        # order of the waves: none of them can carry one value per wave.
        unordered = (str, bytes, bytearray, AbstractSet, Mapping)
        if isinstance(values, unordered) or not isinstance(values, Iterable):
            msg = (
                f"{name} must be numbers in wave order, such as a list or a tuple, "
                f"got {type(values).__name__}"
            )
            raise TypeError(msg)
        # One value past the waves is enough to tell there are too many, so an endless or a
        # huge input is never read whole.
        expected = len(self.lengths)
        given = tuple(islice(values, expected + 1))
        if len(given) > expected:
            got = "more"
        elif len(given) < expected:
            got = str(len(given))
        else:
            return given
        msg = f"expected {expected} {name}, one per wave, got {got}"
        raise InvalidMeasurementError(msg)

    def _readings(self, ends: Iterable[Number]) -> tuple[tuple[int, Fraction], ...]:
        """Check that there is one end per wave; pair each end with its wavelength."""
        given = self._one_per_wave(ends, "ends")
        return tuple(
            _reading(position, given[position], length)
            for position, length in enumerate(self.lengths)
        )

    def _distances(self, readings: tuple[tuple[int, Fraction], ...]) -> list[Fraction]:
        """Count the whole wavelengths before each end; return the distance each wave gives.

        All counts are in common units. One wave is the reference: the one with the fewest
        units, so that a wave of a single unit (which cannot be a clock) is never asked.
        Every other end, minus the reference's, rounds to how many whole units shorter
        that wave's whole cycles are; below the noise limit it is never off by half a unit,
        so it rounds to the right number (exact halves would go to the even neighbour,
        where nothing is promised anyway). That makes a remainder puzzle for the units
        laid out by the reference: none left over on its own count, and that many on
        every other count. Solving it gives every wave's whole cycles; adding each end
        gives a distance per wave.
        """
        unit = self.unit
        waves = [(length // unit, end) for length, end in readings]
        _, reference = min(waves)
        shortfalls = [(count, round((end - reference) / unit), end) for count, end in waves]
        clocks = [(count, shortfall % count) for count, shortfall, _ in shortfalls if count > 1]
        laid_out = Basis(*(count for count, _ in clocks)).join(
            tuple(reading for _, reading in clocks)
        )
        return [(laid_out - shortfall) * unit + end for _, shortfall, end in shortfalls]

    def __repr__(self) -> str:
        """Return code that rebuilds these waves."""
        return f"Waves({', '.join(printable(length) for length in self.lengths)})"
