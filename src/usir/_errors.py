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


def printable(value: object) -> str:
    """Show *value*, or a placeholder when Python refuses to print numbers that large."""
    try:
        return str(value)
    except ValueError:
        return "<number too large to print>"
