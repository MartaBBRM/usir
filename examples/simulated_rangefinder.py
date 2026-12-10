"""A pretend rangefinder, for trying usir without any hardware.

It picks a true distance, works out the phase each wave would show, spoils those phases
the way a real device does, and hands them to usir as a real program would. After many
tries it reports how often usir found the distance, how often it refused, and how often it
was wrong without a warning: a little over its promise but no further off than the worst
real error of an end, or beyond that, on another distance entirely.

Run it, then change the settings below and run it again:

    uv run python examples/simulated_rangefinder.py
"""

import random
from fractions import Fraction

from usir import NoGuaranteeError, Waves

WAVES = (3, 5, 7)
"""Wavelengths in metres: one full turn of phase on each wave covers this distance."""

TRUE_NOISE = 0.15
"""How far, in metres, each end really strays from the truth at most (random each time)."""

STATED_NOISE = 0.2
"""The noise usir is told about. Honest while it is at least TRUE_NOISE."""

OFFSET = 0.0
"""A delay every wave shares, in metres, such as a long cable. Usir cannot see it."""

PHASE_STEP = 0.1
"""The device reports phases rounded to this many degrees."""

TRIES = 1000
SEED = 2026
SHOWN = 5
"""How many tries to print in full."""


def device_phases(
    waves: Waves, distance: float, rng: random.Random, true_noise: float, offset: float
) -> list[float]:
    """Return what the pretend device reports: a phase in degrees per wave, a little off."""
    phases = []
    for length in waves.lengths:
        error = rng.uniform(-true_noise, true_noise) + offset
        end = (distance + error) % length
        phase = round(end / length * 360 / PHASE_STEP) * PHASE_STEP
        phases.append(phase % 360)
    return phases


def ends_from_phases(waves: Waves, phases: list[float]) -> list[float]:
    """Turn degrees into ends in metres: the part of a full turn times the wavelength."""
    return [phase / 360 * length for phase, length in zip(phases, waves.lengths, strict=True)]


def apart(first: Fraction, second: Fraction, cycle: int) -> Fraction:
    """Return how far apart two points are on a circle of the given length."""
    gap = abs(first - second) % cycle
    return min(gap, cycle - gap)


def drive(  # noqa: PLR0913 (every setting is a knob to turn)
    wavelengths: tuple[int, ...],
    true_noise: float,
    stated_noise: float,
    *,
    offset: float = 0.0,
    tries: int = TRIES,
    seed: int = SEED,
    shown: int = 0,
) -> dict[str, int]:
    """Measure many random distances and count how usir answered."""
    rng = random.Random(seed)  # noqa: S311 (a repeatable simulation, not a secret)
    waves = Waves(*wavelengths)
    counts = {"found": 0, "refused": 0, "a bit over": 0, "jumped": 0}
    for attempt in range(tries):
        distance = rng.uniform(0, waves.reach)
        phases = device_phases(waves, distance, rng, true_noise, offset)
        ends = ends_from_phases(waves, phases)
        # How far the worst end really is from the truth, noise, offset and rounding all in.
        real_error = max(
            apart(Fraction(end), Fraction(distance), length)
            for end, length in zip(ends, waves.lengths, strict=True)
        )
        try:
            found = waves.locate(ends, noise=stated_noise)
        except NoGuaranteeError:
            counts["refused"] += 1
            verdict = "refused"
        else:
            error = apart(found, Fraction(distance), waves.reach)
            if error <= Fraction(stated_noise):
                verdict = "found"
            elif error <= real_error:
                verdict = "a bit over"
            else:
                verdict = "jumped"
            counts[verdict] += 1
            verdict = f"{verdict}: {float(found):.3f} m, off by {float(error):.3f} m"
        if attempt < shown:
            readings = ", ".join(f"{phase:.1f}°" for phase in phases)
            print(f"true {distance:7.3f} m | phases {readings} | {verdict}")
    return counts


def main() -> None:
    """Drive with the settings above and print what happened."""
    waves = Waves(*WAVES)
    print(f"Waves {WAVES} m: reach {waves.reach} m, noise limit {float(waves.noise_limit)} m")
    print(f"Real noise up to {TRUE_NOISE} m, stated {STATED_NOISE} m, shared offset {OFFSET} m")
    print()
    counts = drive(WAVES, TRUE_NOISE, STATED_NOISE, offset=OFFSET, shown=SHOWN)
    print()
    print(f"Out of {TRIES} tries:")
    print(f"  found within the promise:    {counts['found']}")
    print(f"  refused honestly:            {counts['refused']}")
    print(f"  a bit over the promise:      {counts['a bit over']}")
    print(f"  jumped to another distance:  {counts['jumped']}")


if __name__ == "__main__":
    main()
