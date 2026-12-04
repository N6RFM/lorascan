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

## Second session: 2026-12-04 (Doppler fits, one station)

Same station, 437.438 MHz slice plus the sweep, about 12 hours. Fits are `identify.py` on the whole log, counted as
strong only with at least 5 detections and a margin of 10x or more over the runner-up (rms in Hz), or the same answer on two passes; otherwise likely.
The satellite's own frame counters and uptime (a reboot time can be read from them) separated satellites sharing a channel.

| Channel (MHz) | Best fit | rms (runner-up) | Strength |
|---|---|---|---|
| 437.40 (SF8/125k) | **PROVES-Electra** (69795), also from the frame's spacecraft-ID bytes | 195 (209) | certain, by ID |
| 436.73 | 2025-155J (64884) | 137 / 43 (207 / 123) | likely |
| 437.16 | 2025-155G (64882) | 6.6, 4.9, 9.9 (163, 108, 118) | strong, 3 passes |
| 437.24 | 2025-155H (64883) | 11.9 (297) | strong |
| 437.32 | 2025-155V (64895) | 99.8, 9.6 (340, 111) | strong |
| 436.55 (03:33 UTC pass) | Polytech Universe-3 (57191) | 3.1 (54) | strong |
| 436.90 and 437.48 (03:45 UTC pass) | 2024-199AU (61777), on both channels at once | 11 and 11 (117, 225) | likely (3 and 4 detections, one pass) |
| 436.99 | 2025-313V (67267) | 6.7 (160) | likely (3 detections) |
| 436.81 | 2025-313AA (67272), not Vladivostok-1 | 6.4 (324) | strong |
| 437.06 | 2024-199AS (61775) | 3.9 (72) | strong |
| 436.90 (05:05 UTC pass) | 2026-257F (101393) | 34.7 (336) | likely (one pass; 7 detections, 9.7x margin) |
| 436.55 (05:05 UTC pass) | 2026-257H (101395) | 79 (215) | likely |
| 437.58 | 2026-257G (101394), unconfirmed | 42 (254) | likely |
| 437.89 | 2026-257D (101391), or Polytech Universe-5 (61745)? | 60 (170) | unsettled |

Four satellites (fits point at 2026-257D, F, G and H) all report an uptime that began on 2026-11-28 at about 02:15 UTC. 2026-257 is
Soyuz Rideshare 17, launched 2026-11-14 (orbitalradar.com), so that reboot is not the deployment. Two of the four send clocks that
are not set (2023 dates) as Polytech Universe frames do, and the community lists Polytech Universe-5 near 437.885 MHz, so the
2026-257 attributions are only fits, with no database entry to back them. The four CSTP-4.x satellites (2025-155G, H, J, V) share a reboot on 2026-11-29 at about 20:40 UTC.
A channel can hold more than one satellite (436.55 and 436.90 each did, on different passes), so cluster by pass
before fitting. Not settled: 437.78 (Polytech Universe-4: no object fit), 437.99 (CSTP-2.11 versus 2024-205A tie), the
436.90 satellite at 04:49 UTC (2025-313AL versus 2026-052E, not separable), and anything with one or two detections.
The `seen:` entries in `classify.py` carry these as hints.

### Cross-check with SatNOGS DB and TinyGS lists

| NORAD | SatNOGS DB name | Listed LoRa channel | Our Doppler fit |
|---|---|---|---|
| 64895 (2025-155V) | CSTP-4.1 | 436.725 (SatNOGS suggestion); 437.3186 (TinyGS list) | 437.32: agrees with TinyGS |
| 64883 (155H) | CSTP-4.2 | 437.162 (SatNOGS, unconfirmed) | 437.24: disagrees |
| 64882 (155G) | CSTP-4.3 | not seen | 437.16 |
| 64884 (155J) | CSTP-4.4 | not seen | 436.73 |
| 61777 (2024-199AU) | CSTP-2.1 | 437.485 (TinyGS list) | 437.48: agrees |
| 61775 (2024-199AS) | CSTP-2.2 | 437.050 (TinyGS list) | 437.06: agrees |
| 61744 (2024-199K) | CSTP-2.11 | 437.9845 (TinyGS list) | 437.99: agrees (fit alone was a tie) |
| 57191 (2023-091AB) | Polytech Universe-3 | 436.550 | 436.55: agrees |
| 67267 (2025-313V) | AIST-ST (alt name 2025-313V, awaiting review) | LoRa, frequency not read | 436.99 |
| 67272 (2025-313AA) | no entry found (keeptrack alt name SITRO-AIS-59) | none | 436.81 |
| 69795 (1998-067YL) | PROVES - Electra (temporary 98290) | 437.400, 125 kHz | decoded by ID bytes |

If the CSTP-4.x fits hold up, the four sit in a tidy order (4.1 at 437.32, 4.2 at 437.24, 4.3 at 437.16, 4.4 at 436.73), which would
mean the SatNOGS transmitter entries at 436.725 and 437.162 are attached to the wrong satellites. More passes are needed
before reporting that.
