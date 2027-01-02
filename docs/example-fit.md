# Doppler-fitting against the catalogue

[← worked example](example.md) · [lorascan README](../README.md)

Step 3 of the [worked example](example.md): fit each signal's Doppler curve against every object in the catalogue. The catalogue names and numbers, how to read a fit, and what helped. The fits of individual signals are in the [case files](https://github.com/N6RFM/lora-sat-survey-435-438mhz/blob/main/docs/cases.md).

## Fit and read the margin

Download elements for 2026-257 (OMM JSON, since the ids are above 99999) and run Identify. For a pass it fits the observed frequency against the predicted
curve of every object that was above the horizon, and ranks them by residual rms. **The margin matters more than the winner.**

The command-line fitters (`fit_group.py`, `tools/passfit.py`, `tools/assign.py`) rank every object in the file, including ones that were below the horizon at a frame and so cannot have been heard, unless you add `--min-el 0`. The ranks quoted in this example count those objects, so they are conservative. Use `--min-el 0` when the fit pools several passes or days, where below-horizon objects can win by chance.

## Catalogue names and numbers

**How the names work.** `2026-257` is the launch (the international designator: year 2026, 257th launch of the year). Every object released on it gets a letter, in the order the catalogue
listed them: A, B, C, ... (the sequence skips I and O, which is why J follows H), then AA, AB and so on. So "D", "J" or "257J" in this page and in the reports is shorthand for
**2026-257D**, **2026-257J**, and each letter is one catalogue number (NORAD id). The letter is the catalogue's and says nothing about which satellite it is physically; our
job is to match each radio signal to one letter. The ids mostly run in letter order, but not always, so read them from your element file. These are the ones that showed up in our fits:

| shorthand | full designator | NORAD id |
|---|---|---|
| A | 2026-257A | 101388 |
| B | 2026-257B | 101389 |
| C | 2026-257C | 101390 |
| D | 2026-257D | 101391 |
| E | 2026-257E | 101392 |
| F | 2026-257F | 101393 |
| G | 2026-257G | 101394 |
| H | 2026-257H | 101395 |
| J | 2026-257J | 101396 |
| K | 2026-257K | 101397 |
| L | 2026-257L | 101398 |
| M | 2026-257M | 101399 |
| N | 2026-257N | 101400 |
| P | 2026-257P | 101414 |

Every letter from A to N is simply one more than the one before; P is 101414, not 101401: the numbers are not strictly consecutive. Other launches use the same scheme:
**2025-313Q** is NORAD 67262, **2025-313AF** is 67277, **2025-313AA** is 67272, **2025-313AG** is 67278, **2025-313V** is 67267. The catalogue changes as objects are tracked, so check the letter against your own element file.

| object | NORAD | signal (SF8, 62.5 kHz) | channel, MHz | fit (best vs runner-up) |
|---|---|---|---|---|
| 2026-257D | 101391 | first byte `4d` | 436.350 | 4.6 Hz vs 121 Hz on the best of 4 passes |
| 2026-257E | 101392 | first byte `4c` | 435.143 | 3 Hz vs 123 Hz |
| 2026-257F | 101393 | beacon (68 bytes) | 436.89 | 40 vs 1877, 1.4 vs 40, 24 vs 172 Hz on three days |
| 2026-257H | 101395 | first byte `4a` | 435.417 | 1.3 Hz vs 253 Hz (G) |
| 2026-257J | 101396 | first byte `4b` | 435.053 | first of about 16,960 on two bursts on two days (95 Hz vs 186 Hz, then 122 Hz vs 169 Hz): **confirmed at two stations** (PE2BZ's fit: J 20 Hz, next 123 Hz; Texas 25 Dec 8 Hz vs 188 Hz, 26 Dec 6 Hz vs 280 Hz on a 62 degree pass), see [chasing J](example-chase.md) |

## What the fits showed, and what helped

The channel is the middle of the frequencies received; the Doppler shift moves it by about 7 kHz either way during a pass, so a receiver set to the channel with a bandwidth
of 62.5 kHz hears the whole pass. Objects released into one orbit are hard to separate. Short passes with few detections gave "close calls". The long passes at station B (several frames at
20 to 70 degrees) separated objects that station A's short passes could not. What helped:

- **Many detections in one high pass** (a fit of a few Hz separates objects minutes apart; `fit_group.py` ranks any chosen window of frames).
- **Rule-outs.** `tools/single.py` shows which objects a lone frame cannot be.
- **Independent confirmation.** A second station's fits agreeing with ours counts for more than a third pass of the same station: our two stations 2,470 km apart, or an outside operator's (here, a TinyGS operator's).
- **Two objects 8 km apart cannot be told apart by a short pass.** Two pairs of the 2025-155 objects fly that close: a fit separates the pair from the rest but not the members (rms 27 to 110 Hz on both). `tools/separate.py --norad TARGET RIVAL --mhz CHANNEL --need HZ` lists the passes where the pair's Doppler curves differ by at least that much; the difference grows as the pair drifts apart, so the useful passes are days later, with fresh elements.
- **Honesty about failures.** Combining three days of passes with one shared carrier constant did not fit anything: the transmitter's
  carrier moves by kHz from day to day. That is a reason not to pool, not evidence against an identification.

---
← previous: [Collecting blind, and reading the frames](example-collect.md) · next: [Case files: signals fitted one first byte at a time](https://github.com/N6RFM/lora-sat-survey-435-438mhz/blob/main/docs/cases.md) →
