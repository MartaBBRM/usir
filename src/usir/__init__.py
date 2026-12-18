"""Turn several noisy wave readings into one distance, or refuse honestly.

A wave measured by its phase shows only where in its cycle the distance ends, not how
many whole cycles came before. Several wavelengths narrow that down, but plain
reconstruction falls apart under small reading errors. With wavelengths that share a
common unit, Usir has a margin: readings that are each off by less than a
quarter of that unit still lead to the right distance.
"""

from usir._errors import (
    InvalidMeasurementError,
    InvalidWavesError,
    NoGuaranteeError,
    OutOfReachError,
    UsirError,
)
from usir._waves import Number, Waves

__version__ = "0.1.1.dev0"

__all__ = [
    "InvalidMeasurementError",
    "InvalidWavesError",
    "NoGuaranteeError",
    "Number",
    "OutOfReachError",
    "UsirError",
    "Waves",
    "__version__",
]

# Report errors as `usir.X` in tracebacks rather than `usir._errors.X`.
for _error in (
    UsirError,
    InvalidWavesError,
    InvalidMeasurementError,
    OutOfReachError,
    NoGuaranteeError,
):
    _error.__module__ = __name__
del _error
