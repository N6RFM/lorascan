# Worked example: who are the unknown LoRa satellites of launch 2026-257?

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

A real case, as an illustration of how the tools fit together. On 14 Nov 2026 a Soyuz rideshare (international designator
**2026-257**) put 14 small objects (A to P) into one orbit. Several of them send LoRa in the 70 cm amateur band. Nobody published which
signal belongs to which object, and nobody expected the sponsor to. The goal is modest and well defined: **map each signal to a NORAD
catalogue number**, with a stated confidence. Names, missions and what the frames mean are out of reach unless the operator publishes them.

This page is a snapshot (10 Dec 2026) from two home stations, one on the US east coast (Airspy R2, with a rotor and a beam) and one in Texas
(Airspy R2 behind a spyserver). The live status is kept outside this repository.

## 1. Collect without knowing where to look

The scanner ran over 435 to 437 MHz and logged every LoRa detection, CRC good or bad, with the IQ snippet (`--save-iq`). Nothing was
tuned to a known channel. In a few days that gave the signals below: SF8 / 62.5 kHz LoRa on about a dozen channels (435.05, 435.14, 435.41,
436.35, 436.55, 436.89, 436.99, 437.57, 437.88 MHz and others).

## 2. Read what the frames say

Two frame families turned up, and each says something different:

- **130-byte frames.** One layout shared by all transmitters, but the **first byte differs per satellite** (`4d`, `4c`, `4a`, `4b`, `49`, ...) with a
  small counter and a three-letter tag. `tools/firstbyte.py` lists which first bytes went with which Doppler fits. A first byte is a name
  only once a fit agrees; frames with a bad CRC are never named from their first byte (one flipped bit turns `3e` into `3f`).
- **68-byte beacons** carry the satellite's own clock, a frame number and its uptime. They carry **no satellite number**, but receive time minus
  uptime is the **boot time**, which stays fixed for one spacecraft until it reboots (`tools/boots.py`). Receive time minus *total* uptime is the
  **power-on time**, which names the launch: every 2026-257 beacon powers on within minutes of 14 Nov 02:15 UTC, other launches on other dates.
  Most beacons reboot a whole number of weeks apart, so boots can be joined across weeks.

`tools/clockcheck.py` confirms a decode is real: the frame's own clock tracks the receive time, whereas noise gives random values.

## 3. Doppler-fit each signal against the catalogue

Download elements for 2026-257 (OMM JSON, since the ids are above 99999) and run Identify. For a pass it fits the observed frequency against the predicted
curve of every object that was above the horizon, and ranks them by residual rms. **The margin matters more than the winner.**

| object | NORAD | signal | fit (best vs runner-up) |
|---|---|---|---|
| 2026-257D | 101391 | first byte `4d`, 436.350 MHz | 4.6 Hz vs 121 Hz on the best of 4 passes |
| 2026-257E | 101392 | first byte `4c`, 435.140 MHz | 3 Hz vs 123 Hz |
| 2026-257F | 101393 | beacon, 436.8933 MHz | 40 vs 1877, 1.4 vs 40, 24 vs 172 Hz on three days |
| 2026-257H | 101395 | first byte `4a`, 435.415 MHz | 1.3 Hz vs 253 Hz (G) |
| 2026-257J | 101396 | first byte `4b`, 435.050 MHz | 2.8 Hz vs 11.6 Hz, margin only about 4x |

Objects released into one orbit are hard to separate. Short passes with few detections gave "close calls". The long Texas passes (several frames at
20 to 70 degrees) separated D, H and J that Bristol's short passes could not. What helped:

- **Many detections in one high pass** (a fit of a few Hz separates objects minutes apart; `fit_group.py` ranks any chosen window of frames).
- **Rule-outs.** `tools/single.py` shows which objects a lone frame cannot be.
- **Independent confirmation.** A second station's fits (here, a TinyGS operator's) agreeing with ours counts for more than a third pass of the same station.
- **Honesty about failures.** Combining three days of passes with one shared carrier constant did not fit anything: the transmitter's
  carrier moves by kHz from day to day. That is a reason not to pool, not evidence against an identification.

## 4. State the confidence, and what is still open

| status | objects | basis |
|---|---|---|
| Confirmed | D, E, F, H | Doppler margin of several times, usually two or more passes or two stations |
| Confirmed, thin margin | J | about 4x on one channel; one more pass would harden it |
| Weak | G | only an outside station's fit at 436.99 MHz; a possible lead at 437.57 MHz not yet fitted |
| Unknown | A, B, C, K, L, N, P | no signal found yet |

What would settle the rest: new first bytes or beacon channels, more strong passes, and watching for reboots (the 2026-257 batch reboots about 02:15 UTC on a
weekly cycle, so the weekly join can be tested). One more lesson: an earlier guess (first byte `41` as a different launch's object) was **withdrawn** when its
frames turned out to share a channel with a 2026-257 beacon. Guesses are labelled `(guess)` in `known-sats.json` and are removed when contradicted.

## 5. What to do with the result

Frames of a positively identified satellite can be uploaded to the SatNOGS DB (`docs/satnogs.md`); provisional names from `known-sats.json` are never uploaded.
