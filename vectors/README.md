# Test vectors for usir

`usir.json` lists cases with usir's answer to each, for anyone who writes usir again, in
another language or for a device, to check that their version answers the same.

## The file

```json
{"name": "wall without noise", "why": "The wall 23.5 m away from the README, on waves of 3, 5 and 7 m.", "waves": [3, 5, 7], "ends": ["5/2", "7/2", "5/2"], "noise": "0", "result": {"distance": "47/2"}}
```

Each case has:

- `name` and `why`: what the case is and what it shows.
- `waves`: the wavelengths, as integers, in order.
- `ends` or `phases`: one number per wave, in wave order. Ends are in the unit of the
  wavelengths; phases are in degrees, from -180 up to and including 360.
- `noise`: how far any end may be off, in the unit of the wavelengths.
- `result`: either `{"distance": d}`, the distance `locate` or `locate_phases` gives, or
  `{"refused": kind}`, where `kind` is one of
  - `invalid_waves`: the wavelengths cannot measure together (fewer than two, not
    positive, repeated, or counts of the common unit that share a factor);
  - `invalid_measurement`: the ends, phases or noise do not fit the waves (a wrong count,
    out of range, or a negative noise);
  - `no_guarantee`: the noise is not below the noise limit, or the ends disagree by more
    than the noise allows.

Every number other than a wavelength is an exact rational in a string, an integer such as
`"23"` or a fraction in lowest terms such as `"47/2"`, so nothing is rounded on the way
in. A distance matches only if it is exactly the same rational.

Most cases need only small integers, but the ones named "needs more than 64 bits" have a
reach and a distance wider than 64 bits. Exact rational arithmetic can also need wider
integers in its own steps than in the values it gives, since numerators and denominators
are multiplied on the way. A port needs big integers, or must refuse waves past its
range; a port on 64-bit integers that does neither can overflow silently.

The cases chosen by hand come first: the wall from the README, the edges of the noise
limit, waves that fall on both sides of the reach, phases written both ways, every kind of
refusal, and one case with two faults. The 300 after them are random, from a fixed seed,
with every end off by at most the noise and the noise below the limit; two thirds of the
errors sit at the edges of the noise, and a tenth of the true distances lie within the
noise of 0.

## How usir answers

To agree with usir exactly, a port has to answer the same way:

- **The answer is a mean.** Each wave gives a distance: its end plus the whole cycles
  before it, found with the closed-form robust Chinese remainder theorem of Wang and Xia
  ([PDF from the author](https://www.eecis.udel.edu/~xxia/WJWang_RCRT.pdf)). The answer
  is the mean of those distances, taken **before** wrapping, and then wrapped into 0 up
  to the reach (the product of the wavelengths' counts of their common unit, times the
  unit). Waves that fall on both sides of the reach, such as 104.97 and 105.07 m on
  waves of 3, 5 and 7 m, give an answer just above 0, not one in between.
- **What is in range.** An end is at least 0 and less than its wavelength. A phase is at
  least -180 and at most 360 degrees; it stands for that part of a full turn of its
  wavelength, so -60 is the same as 300 and 360 the same as 0. The noise is at least 0
  and must be below the noise limit, a quarter of the common unit; the waves may then
  disagree by at most twice the noise.
- **Which fault is refused first**, when a case has several: the waves (at least two,
  positive, none repeated, counts of the common unit that share no factor), then the
  number of ends or phases, then each end or phase in wave order, then the noise itself
  (at least 0), then a noise not below the limit, and last waves that disagree by more
  than twice the noise. A few cases have more than one fault and depend on this order:
  the one chosen to show it, and those with a wavelength of zero or below, which no end
  can fit.

## Writing it again

The file is written by `generate.py`, and a test checks that it is exactly what the
script writes. After a change to the cases, or to what usir answers, write it again from
a clone of the repository:

```sh
make vectors
```

The script checks every answer before it writes it: a chosen case against the answer
written for it by hand, a random one against the guarantee, that the distance is within
the noise of the true one.
