# Example result: what the scanner found

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

One real session (a mid-latitude US site, Airspy R2 via spyserver, 437.438 MHz slice, 2026-12-03 22:04-22:11 UTC) decoded
23 CRC-valid LoRa frames, all SF8, BW 62.5 kHz, sync word 0x12, in four frequency groups.

| Group | Frames | Approx. frequency | Best Doppler fit (rms) |
|---|---|---|---|
| 1 | 8 | 436.726 MHz | 2025-155J / 64884 (137 Hz; weakest fit) |
| 2 | 6 | 437.161 MHz | 2025-155G / 64882 (6.6 Hz) |
| 3 | 5 | 437.241 MHz | 2025-155H / 64883 (11.9 Hz) |
| 4 | 4 | 437.321 MHz | 2025-155V / 64895 (100 Hz) |

How it was checked:
- Symbol-level check of saved IQ: identical up-chirps, then sync symbols at +8/+16 bins, in every strong packet and most weak ones.
- Every frame is 68 bytes with a fixed header. Bytes 6-9 are a little-endian Unix timestamp that tracks real UTC to within seconds, and the frame counters step at the satellites' beacon interval.
- Groups carry different counters and clocks, so they are separate transmitters. A merged single-orbit fit is rejected (`--merge`, rms 454 Hz).

These match the CSTP-4.x LoRa satellites from the 2025-07-25 Soyuz rideshare launch (62.5 kHz LoRa near 436.73, 437.16, 437.25 and 437.33 MHz, as reported by the amateur community and SatNOGS DB).

Caveats: the mapping of each channel to a specific NORAD object is by Doppler fit only, and sister satellites on nearly the same orbit are hard to separate (groups 1 and 4 especially). Public sources disagree on which NORAD number is CSTP-4.1 to 4.4. These are not PROVES frames.

## Summary: identified objects, 2026-12-04

One station (Southlake, TX), about 12 hours. **Confirmed** is certain or strong (at least 5 detections and a 10x margin, or the same
answer on two passes). **Likely** is a fit that points to one object but has one pass, a thin margin or no database name.

| Tier | MHz | Object | SF / BW | Frame |
|---|---|---|---|---|
| Confirmed | 437.40 | PROVES-Electra (69795) | SF8 / 125 kHz | PROVES, 252 B |
| Confirmed | 436.55 | Polytech Universe-3 (57191) | SF8 / 62.5 kHz | CSTP, 68 B |
| Confirmed | 437.06 | 2024-199AS, CSTP-2.2 (61775) | SF8 / 62.5 kHz | CSTP, 68 B |
| Confirmed | 437.16 | 2025-155G (64882) | SF8 / 62.5 kHz | CSTP, 68 B |
| Confirmed | 437.24 | 2025-155H (64883) | SF8 / 62.5 kHz | CSTP, 68 B |
| Confirmed | 437.32 | 2025-155V (64895) | SF8 / 62.5 kHz | CSTP, 68 B |
| Confirmed | 436.81 | 2025-313AA (67272), no name known | SF8 / 62.5 kHz | tagged "Q34", 130 B |
| Likely | 436.73 | 2025-155J, CSTP-4.4 (64884) | SF8 / 62.5 kHz | CSTP, 68 B |
| Likely | 437.48 | 2024-199AU, CSTP-2.1 (61777) | SF8 / 62.5 kHz | tagged "P1P", 130 B |
| Likely | 437.78 | Polytech Universe-4 (61747) | SF8 / 62.5 kHz | CSTP, 68 B |
| Likely | 437.89 (04:45) | Polytech Universe-5 (61745) | SF8 / 62.5 kHz | CSTP, 68 B |
| Likely | 437.89 (05:14) | 2026-257D (101391) | SF8 / 62.5 kHz | CSTP, 68 B |
| Likely | 436.90 (05:05, 15:46) | 2026-257F (101393) | SF8 / 62.5 kHz | CSTP, 68 B |
| Likely | 436.55 (05:05) | 2026-257H (101395) | SF8 / 62.5 kHz | CSTP, 68 B |
| Likely | 437.58 | 2026-257G (101394) | SF8 / 62.5 kHz | CSTP, 68 B |
| Likely | 436.99 | 2025-313V (67267) | SF8 / 62.5 kHz | tagged format, 130 B (one snippet, CRC bad) |

Every identification is a Doppler fit of one station's detections against public orbital elements; only PROVES-Electra is also
named by its own frame. The CSTP-4.x names are our fit order, and public sources disagree on which NORAD number is which.
The 2026-257 objects have no database entry.

## Second session: 2026-12-04 (Doppler fits, one station)

Same station, 437.438 MHz slice plus the sweep, about 12 hours. Fits are `identify.py` on the whole log, counted as
strong only with at least 5 detections and a margin of 10x or more over the runner-up (rms in Hz), or the same answer on two passes; otherwise likely.
The satellite's own frame counters and uptime (a reboot time can be read from them) separated satellites sharing a channel.

| Channel (MHz) | Best fit | rms (runner-up) | Strength |
|---|---|---|---|
| 437.40 (SF8/125k) | **PROVES-Electra** (69795), also from the frame's spacecraft-ID bytes | 36 on the 15:18 UTC pass (254) | certain, by ID |
| 436.73 | 2025-155J (64884) | 137 / 43 (182 / 123) | likely (two passes, margins only 1.3-2.9x) |
| 437.16 | 2025-155G (64882) | 6.7, 5.0, 10.1 (168, 108, 117) | strong, 3 passes |
| 437.24 | 2025-155H (64883) | 12.4 (304) | strong |
| 437.32 | 2025-155V (64895) | 99.5, 9.4 (355, 106) | strong, 2 passes |
| 436.55 (03:33 UTC pass) | Polytech Universe-3 (57191) | 3.1 (54) | strong |
| 436.90 (03:45 UTC pass, frames tagged PV5) | 2024-199AU (61777) | 11 (117) | likely (3 detections, one pass) |
| 437.48 (03:45 UTC pass, frames tagged P1P) | 2024-199AU (61777) | 11 (225) | likely (4 detections, one pass); the different tag says a second transmitter has the same orbit |
| 436.99 | 2025-313V (67267) | 6.7 (160) | likely (3 detections) |
| 436.81 | 2025-313AA (67272), not Vladivostok-1 | 6.4 (324) | strong |
| 437.06 | 2024-199AS (61775) | 3.9 (72) | strong |
| 436.90 (05:05 UTC pass) | 2026-257F (101393) | 35.6 (336) | likely (one pass; 7 detections, 9.4x margin, refit on that pass alone) |
| 436.55 (05:05 UTC pass) | 2026-257H (101395) | 74 (216) | likely |
| 437.58 | 2026-257G (101394), unconfirmed | 42 (254) | likely |
| 437.89 (04:45 UTC pass) | Polytech Universe-5 (61745); clock set, rebooted 2026-12-03 23:51 | 26 (217) | likely (3 detections, 8x) |
| 437.89 (05:14 UTC pass) | 2026-257D (101391); clock not set, rebooted 2026-11-28 02:18 | 60 (321, 2026-257C) | likely (6 detections, 5x) |
| 437.78 (15:40 UTC pass) | Polytech Universe-4 (61747) | 120 (789) | likely (4 detections, one pass) |

Four satellites (fits point at 2026-257D, F, G and H) all report an uptime that began on 2026-11-28 at about 02:18 UTC. 2026-257 is
Soyuz Rideshare 17, launched 2026-11-14 (orbitalradar.com), so that reboot is not the deployment. Two of the four send clocks that
are not set (2023 dates) as Polytech Universe frames do, and the community lists Polytech Universe-5 near 437.885 MHz, so the
2026-257 attributions are only fits, with no database entry to back them. 437.89 is a shared channel: the 04:45 UTC pass
has a satellite with a set clock and 0.21 d of uptime (frame #25), the 05:14 pass one with an unset clock and 6.12 d (frames
#1119-1124), and uptime cannot go from 0.21 to 6.12 d in 28 minutes, so they are two satellites. The first fits Polytech
Universe-5, the second 2026-257D, which shares the batch reboot of the other 2026-257 satellites. The four CSTP-4.x satellites (2025-155G, H, J, V) share a reboot on 2026-11-29 at about 20:40 UTC.
A channel can hold more than one satellite (436.55 and 436.90 each did, on different passes), so cluster by pass
before fitting. The `seen:` entries in `classify.py` carry these as hints.

**One satellite across passes, by frame counter.** The 436.90 frames at 05:05-05:11 UTC (#1145-1152, uptime 6.12 d) and a frame
at 15:46:47 UTC (#1899, uptime 6.56 d) differ by 747 frames in 38,096 s, 51.0 s per frame, with matching uptimes: one satellite.
At 04:49-04:54 the same channel carried a different satellite (#497-502, uptime 4.61 d), so a fit across both is meaningless.
Cut a log by pass with `tools/slice.py` before fitting.

Fitting each 436.90 pass on its own (`tools/slice.py`, then `tools/ident.sh`):

| UTC pass | detections | best fit (rms Hz) | runner-up (rms Hz) | result |
|---|---|---|---|---|
| 03:45-03:49 | 3 | 2024-199AU (9.4) | Starlink (155) | likely |
| 05:05-05:11 | 7 | 2026-257F (35.6) | Starlink (336) | likely |
| 15:39-15:46 | 3 | nothing (3,700) | | no fit; two different frame types, see below |

The 15:39 pass holds two different frame types, which is why no single object fits. The 15:46 burst is a CSTP frame (#1899,
uptime 6.56 d) and ties to the 05:05 satellite (2026-257F) by counter: 747 frames in 38,096 s, 51.0 s per frame. The 15:39:54
and 15:44:03 bursts carry the 130-byte tagged format described below (`36 04 82 0c ff ff ...` and `36 00 82 0c ff ff ...`, identical except
byte 1, tag `PV5`) and no CSTP fields. Fitted on their own they give 2024-199AU (5.4 Hz rms, 14-21 deg) at a common
frequency of 436.9052 MHz, the same channel centre as its 03:45 pass, with Starlink objects at equal rms that do not use LoRa
on 436.9 MHz. Two bursts leave one degree of freedom, so this is a lead (weak), not an identification.

### A second frame format: 130 bytes with a three-letter tag

Several channels send 130-byte frames that are not CSTP: `XX nn 8m 0c ff ff 00 00 YY 00 ...`, then an ASCII tag at bytes 13-15,
then zero padding. Byte 1 counts up. The tag differs per transmitter: `PV5` (436.90, 03:45 and 15:39-15:44 UTC passes), `Q34`
(436.81, 04:12-04:18 UTC, the Doppler match for 67272) and `P1P` (437.48, 03:45 and 04:49 passes). So the 03:45 pass
fit of 2024-199AU "on both channels" is probably two transmitters, either two satellites with near-identical orbits or two
radios on one, since the tags differ. What the tags mean is not known; the first byte of these frames looks like a satellite number instead (see the open items in identification.md and `tools/firstbyte.py`). `classify.family` labels such frames `tag-XXX`. CSTP
frames, by contrast, are on 437.06 (61775), matching its CSTP-2.2 name.

### PROVES-Electra: the sequence byte

Frames start `00 00 00 00 00 32`, then a sequence byte (sent twice), then `18`. Passes on 2026-12-04:

| UTC | seq byte | |
|---|---|---|
| 13:42:57 | 0x79 | CRC ok (other frames in the pass fall at 16 s steps and have bad CRCs) |
| 15:18:43 | 0xe0 | CRC ok |
| 15:19:15 ... 15:20:19 | 0xe2 0xe3 0xe4 0xe5 0xe6 | CRC ok |
| 15:20:35, 15:21:06 | (0xe7, 0xe9 by timing) | CRC bad, ID bytes intact |
| 15:21:22, 15:21:38 | 0xea 0xeb | CRC ok |

The counter advances one per 16 s frame. From 13:42:57 to 15:18:43 is 5746 s, and 0xe0 - 0x79 + 256 = 359 frames is 5744 s at 16 s:
the two passes are one satellite on one continuous counter. A burst that looked like an offset dot on the waterfall turned out
to be one of these frames (id #8, 0xe5): its detector estimate was a half-bandwidth (62.5 kHz) wrong, and softlora decoded it anyway.

### Cross-check with SatNOGS DB and TinyGS lists

| NORAD | SatNOGS DB name | Listed LoRa channel | Our Doppler fit |
|---|---|---|---|
| 64895 (2025-155V) | CSTP-4.1 | 436.725 (SatNOGS suggestion); 437.3186 (TinyGS list) | 437.32: agrees with TinyGS |
| 64883 (155H) | CSTP-4.2 | 437.162 (SatNOGS, unconfirmed) | 437.24: disagrees |
| 64882 (155G) | CSTP-4.3 | not seen | 437.16 |
| 64884 (155J) | CSTP-4.4 | not seen | 436.73 |
| 61777 (2024-199AU) | CSTP-2.1 | 437.485 (TinyGS list) | 437.48: agrees |
| 61775 (2024-199AS) | CSTP-2.2 | 437.050 (TinyGS list) | 437.06: agrees |
| 57191 (2023-091AB) | Polytech Universe-3 | 436.550 | 436.55: agrees |
| 67267 (2025-313V) | AIST-ST (alt name 2025-313V, awaiting review) | LoRa, frequency not read | 436.99 |
| 67272 (2025-313AA) | no entry found (keeptrack alt name SITRO-AIS-59) | none | 436.81 |
| 69795 (1998-067YL) | PROVES - Electra (temporary 98290) | 437.400, 125 kHz | decoded by ID bytes |

If the CSTP-4.x fits hold up, the four sit in a tidy order (4.1 at 437.32, 4.2 at 437.24, 4.3 at 437.16, 4.4 at 436.73), which would
mean the SatNOGS transmitter entries at 436.725 and 437.162 are attached to the wrong satellites. More passes are needed
before reporting that.
