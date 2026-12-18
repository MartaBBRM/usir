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
"""Characters of a value a message shows; values come from the caller and may be huge."""


def printable(value: object) -> str:
    """Show *value* for a message, cut short if it is long.

    Python refuses to print ints of thousands of digits, and those get a placeholder.
    """
    try:
        text = str(value)
    except ValueError:
        return "<number too large to print>"
    if len(text) > _LONGEST_SHOWN:
        return text[:_LONGEST_SHOWN] + "…"
    return text
