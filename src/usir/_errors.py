"""Errors raised by usir."""

from __future__ import annotations


class UsirError(Exception):
    """Base class for every error usir raises on purpose."""


class InvalidWavesError(UsirError, ValueError):
    """Wavelengths that cannot work together to measure a distance."""


class InvalidMeasurementError(UsirError, ValueError):
    """Ends or noise that do not fit the waves: wrong count, out of range or not finite."""


class OutOfReachError(UsirError, ValueError):
    """A distance the waves cannot tell apart from a shorter one."""


class NoGuaranteeError(UsirError, ValueError):
    """Noise too large for the waves to promise the right distance."""


_LONGEST_SHOWN = 80
"""Characters of a value a message shows whole; values come from the caller, may be huge."""

_SHOWN_FIRST = 40
_SHOWN_LAST = 20
"""A longer value shows its first and last characters and its length: the end tells values
apart, the length how big a number is."""


def printable(value: object) -> str:
    """Show *value* for a message, shortened in the middle if it is long.

    A fraction is shortened numerator and denominator apart, so its slash is never cut out
    and it cannot read like a whole number. Only the first slash splits: a value has at
    most two parts, each shortened, so no value can make a long message. Python refuses to
    print ints of thousands of digits, and those get a placeholder.
    """
    try:
        text = str(value)
    except ValueError:
        return "<number too large to print>"
    return "/".join(_shortened(part) for part in text.split("/", 1))


def _shortened(text: str) -> str:
    """Shorten *text* in the middle if it is long, saying how long it was."""
    if len(text) > _LONGEST_SHOWN:
        return f"{text[:_SHOWN_FIRST]}…{text[-_SHOWN_LAST:]} ({len(text)} characters)"
    return text
