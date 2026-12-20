# Usir

[![DOI](https://zenodo.org/badge/github/1491777727.svg)](https://doi.org/10.5281/zenodo.25402018)

Turn several noisy wave readings into one distance, with an honest limit on the noise it
can survive.

> Status: alpha. The API may still change before 1.0.

## Install

```sh
pip install usir
```

or `uv add usir`. Requires Python 3.11 or newer. It brings in one dependency,
[aset](https://pypi.org/project/aset-rns/) (published as `aset-rns`), which solves the
remainder puzzle at the heart of usir.

## A wall 23.5 metres away

A wave measured by its phase shows only where in its cycle a distance ends, not how many
whole cycles came before. With waves of 3, 5 and 7 metres, a wall 23.5 metres away ends
2.5, 3.5 and 2.5 metres into them. Readings are never perfect: here each is a tenth of a
metre off, and the device promises they are never more than 0.2 metres off:

```python
>>> from usir import Waves
>>> waves = Waves(3, 5, 7)
>>> distance = waves.locate((2.6, 3.4, 2.4), noise=0.2)
>>> round(float(distance), 2)
23.47

```

The waves tell distances apart up to 105 metres, and ends that are each off by less than
a quarter of a metre still lead to the right distance. Beyond that, Usir refuses rather
than guesses:

```python
>>> waves.reach
105
>>> waves.noise_limit
Fraction(1, 4)
>>> waves.locate((2, 2.4, 2), noise=0.6)
Traceback (most recent call last):
    ...
usir.NoGuaranteeError: noise 0.6 is not below the noise limit 1/4 of these waves, so the distance cannot be guaranteed; use waves whose common unit is more than 2.4, or less noisy readings

```

## Giving Usir your measurements

**One unit for everything.** Wavelengths are whole numbers, so pick a unit fine enough to
make them whole: a 0.3 metre wave is `300` in millimetres. Ends, noise and the distance
that comes back are all in that same unit.

**An end per wave, in wave order.** Each end is how far into its wave the distance ends:
at least 0 and less than the wavelength. Lists, tuples and NumPy arrays all work, and
every number is taken at its exact value.

**Phases in degrees.** Devices usually report a phase: an angle from 0° up to 360°, or
from −180° up to 180° as `atan2` gives it (−90° is the same direction as 270°). Each phase
stands for that part of its wavelength (90° on a 4 metre wave is an end of 1 metre), so
`locate_phases` takes them as they come, in either way of writing them, while the noise
stays in the unit of the wavelengths. Degrees, not radians: an angle in radians would be
read as a few degrees. Here a wall 23.5 metres away shows phases of 300°, 252° and 128.6° (rounded
to a tenth of a degree), and `phases` shows what a distance looks like without noise:

```python
>>> round(float(waves.locate_phases((300, 252, 128.6), noise=0.2)), 2)
23.5
>>> waves.phases(23.5)
(Fraction(300, 1), Fraction(252, 1), Fraction(900, 7))

```

**There and back.** Give the distance one full cycle of phase stands for. When a wave
travels to the target and back, that is half its wavelength: a signal whose wavelength is
6 metres repeats its phase every 3 metres of distance, so it is a `3` here.

**Noise, with room to spare.** The noise is the most any single end can be off by. A good
estimate comes from measuring something that does not move many times and looking at how
far the ends spread, from the device's datasheet, or from the signal strength (weak
echoes are noisier). Random noise has no hard upper bound, so the noise you state is a
bound you trust, not a certainty, and it is worth leaving room: a float such as `2.6` is
not exactly 2.6, so ends that are off by exactly the stated noise can be refused.

## What Usir promises, and what it does not

- If every end really is off by at most the stated noise, and that noise is below the
  noise limit, the distance it returns is within the stated noise of the true one. At or
  above the limit, Usir refuses with `NoGuaranteeError` instead of guessing.
- If the stated noise is too small but every end is still off by less than the noise
  limit, the answer may break the stated promise, yet it stays within the real noise: it
  never jumps to another distance.
- The ends are checked against the stated noise: waves that disagree about the distance
  by more than twice the noise are refused, since the readings are worse than stated.
  This catches many such readings, not all: very large errors can line up to look exactly
  like another distance.
- Usir cannot see an error that every wave shares, such as a fixed delay in cables or
  electronics: all the ends shift together and look exactly like another distance, however
  small the shift. Calibrate such offsets out before giving Usir the ends.
- Distances wrap around at the reach, like a clock face: just above 0, the answer may come
  out just below the reach.
- Usir measures nothing itself and cannot be more precise than the readings it is given.

## Try it without any hardware

`examples/simulated_rangefinder.py` pretends to be a device: it picks distances, turns them
into noisy phases in degrees and asks Usir, then counts what came back. Run it from a clone
of this repository:

```sh
uv run python examples/simulated_rangefinder.py
```

Then change the settings at the top and run it again: state less noise than the device
really has, add a delay that every wave shares, or pick other wavelengths, and watch the
promises above hold or break.

## Porting Usir to another language

To write Usir in another language, for example in C or Rust for a device, check your
version against
[`vectors/usir.json`](https://github.com/MartaBBRM/usir/blob/main/vectors/usir.json):
waves, ends or phases and noise, with exact numbers and Usir's answer to each, a
distance or the kind of refusal. [`vectors/README.md`](https://github.com/MartaBBRM/usir/blob/main/vectors/README.md)
describes the format.

## Background

The method is the closed-form robust Chinese remainder theorem of Wenjie Wang and
Xiang-Gen Xia, "A Closed-Form Robust Chinese Remainder Theorem and Its Performance
Analysis", IEEE Transactions on Signal Processing 58(11), 5655–5666, 2010
([PDF from the author](https://www.eecis.udel.edu/~xxia/WJWang_RCRT.pdf)), which also
proves the quarter-unit noise limit.

## Why the name Usir?

Usir is the Egyptian name of the god the Greeks called Osiris: written *Wsjr* in
hieroglyphs, whose vowels are lost, and conventionally read Usir or Wesir. In the myth,
Osiris is torn apart and the pieces of his body are scattered across Egypt, until they are
found and he is made whole again. He became the god of the afterlife and of rebirth.

A distance measured with waves is torn apart in a similar way. Each wave keeps only one
piece of it, where in its cycle the distance ends, and no piece alone tells how far away
anything is. Usir gathers the pieces and makes the distance whole again.

## Development

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
make install-hooks  # checks on commit, the full gate on push
make gate           # lint, strict type checks, tests with coverage and doctests
```

`make mutate` runs mutation testing and `make gate-matrix` runs the tests on every
supported Python. To propose a change, see
[`CONTRIBUTING.md`](https://github.com/MartaBBRM/usir/blob/main/CONTRIBUTING.md).
For what changed in each release, see
[`CHANGELOG.md`](https://github.com/MartaBBRM/usir/blob/main/CHANGELOG.md).

## License

[MIT](https://github.com/MartaBBRM/usir/blob/main/LICENSE) © 2026 Marta Błahuta
