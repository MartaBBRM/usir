# Changelog

Notable changes to usir. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `vectors/usir.json`: test vectors for anyone who writes usir again, in another
  language or for a device: cases with exact numbers and usir's answer to each.

## [0.1.1] - 2026-12-19

### Changed

- Reading a number is quicker, most of all on Python 3.11.
- `locate_phases` takes a phase of 360 degrees as a full turn, the same as 0, as a device
  that rounds 359.97 degrees shows it.

### Fixed

- A number whose `as_integer_ratio()` raises `TypeError` or does not give a fraction,
  such as one with a zero denominator, is refused with `InvalidMeasurementError` naming
  the value.
- A Decimal too long to take exactly, such as `Decimal("1e10000000")`, is refused at once
  instead of taking seconds and memory to read: one whose digits, counted from its value
  as an upper bound, are more than Python's limit on long numbers.
- The advice on refusal for a noise near the largest float, or one of its own kind that
  overflows when multiplied, names the exact common unit instead of "inf".
- A value longer than 80 characters is shortened in messages to its beginning, its end
  and its length (a fraction numerator and denominator apart), so a huge value from the
  caller cannot make a huge message.
- When phases disagree by more than the noise allows, the refusal says "phases", not
  "ends".
- Ends or phases are read only one value past the number of waves, so an endless iterator
  is refused at once instead of being read until memory runs out; the message then says
  "got more".
- A program that sets `decimal.DefaultContext` before importing Usir, for example to clamp
  exponents, no longer changes Usir's exact decimal arithmetic.
- A subclass of float, Fraction or Decimal is read through its base type, as int
  subclasses already were, so overriding `as_integer_ratio`, adding `__index__` or
  changing `__class__` cannot make it pass for another number.
- A proxy, such as one from wrapt or lazy-object-proxy, is read through its own methods. A
  proxy of an int, and the advice on refusal for a proxy of a float, a Decimal or an int,
  raised an internal TypeError.
- The advice on refusal names the exact common unit for a Decimal noise, whatever decimal
  context is in force; a context that trapped `Inexact` made it raise instead.

## [0.1.0] - 2026-12-17

First public release.

### Added

- `Waves`: wavelengths that are whole multiples of a common unit, with counts of that
  unit that share no factor. `Waves.unit` is the common unit, `Waves.reach` how far the
  waves tell distances apart, and `Waves.noise_limit` the noise they survive: a quarter
  of the unit.
- `Waves.locate` and `Waves.ends`: find a distance from noisy ends, one per wave, and
  show the ends of a distance without noise. While every end really is off by at most
  the stated noise, and that noise is below the noise limit, the distance found is within
  the noise of the true one. If the stated noise is too small but every end is still off
  by less than the noise limit, the distance may miss that promise but never jumps to
  another distance.
- `Waves.locate_phases` and `Waves.phases`: the same with phases in degrees, written
  from 0 up to 360 or from -180 up to 180.
- `NoGuaranteeError` when the noise is not below the noise limit, naming the common unit
  that noise needs, or when the ends disagree more than the stated noise allows. An error
  that every wave shares cannot be seen and must be calibrated out.
- Ends, noise and distances may be ints, floats, Fractions, Decimals or NumPy numbers,
  all taken at their exact value, and ends and phases may come in any ordered
  collection, such as a NumPy array. NumPy is not a dependency.
- `UsirError`, the base of `InvalidWavesError`, `InvalidMeasurementError`,
  `OutOfReachError` and `NoGuaranteeError`, which are also `ValueError`. Values of the
  wrong type raise `TypeError`.
- `examples/simulated_rangefinder.py`: a pretend device for trying usir without any
  hardware.

[Unreleased]: https://github.com/MartaBBRM/usir/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/MartaBBRM/usir/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/MartaBBRM/usir/releases/tag/v0.1.0
