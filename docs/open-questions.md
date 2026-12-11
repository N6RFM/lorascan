# Open questions: identifying the 2026-257 satellites

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

State of the investigation on 2026-12-10, written down so it can be picked up later. Five of the 14 objects are now
identified (D, E, F, H, J, see the next section); the other nine are not. Names in `known-sats.json` for the unidentified
ones are provisional.

## What is established

- The 130-byte frames share one layout: a first byte that differs per transmitter, a 0 to 7 counter, constant bytes,
  a three-letter tag (Q50, Q40, Q32, P22, G43), then zeros. Several transmitters of one family are heard.
- At 436.35 MHz the first byte is `4d` (19 detections, 15 CRC-ok at the time of writing). Frames that fail CRC near
  the top of a pass are often drift victims; the live decoder now retries them (see the changelog).
- CSTP beacons near 436.55 MHz carry the satellite's own clock, frame number and uptime. A different transmitter near
  435.41 MHz sends the same kind of beacon with a different clock (2024-01-23) and uptime (about 2.7 days).

## What is identified (2026-12-10)

Doppler fits from the Texas log (Identify subset run, 95 groups), checked against PE2BZ (Ben)'s fits from his own station.
A fit is believed when the best object beats the next by several times on frames from the same channel.

| object | NORAD | first byte / signal | evidence |
|---|---|---|---|
| 2026-257D | 101391 | `4d`, 436.350 MHz | best of 4 passes 4.6 Hz vs 121 Hz; PE2BZ agrees; also heard at Bristol |
| 2026-257E | 101392 | `4c`, 435.140 MHz | 3 Hz vs 123 Hz; PE2BZ 17 Hz on 17 frames |
| 2026-257F | 101393 | beacon, 436.8933 MHz | fits on 3 days (40 vs 1877 Hz, 1.4 vs 40 Hz, 24 vs 172 Hz); the beacon's power-on time is the 2026-257 launch |
| 2026-257H | 101395 | `4a`, 435.415 MHz | 1.3 Hz vs 253 Hz for G; PE2BZ 17 to 18 Hz vs G 56 to 95 Hz; also heard at Bristol |
| 2026-257J | 101396 | `4b`, 435.050 MHz | 2.8 Hz vs 11.6 Hz on three `4b` frames; PE2BZ 20 Hz vs 123 Hz |

The older note that G, H and J cannot be told apart held for short Bristol passes; the Texas passes (several frames over
20 to 70 degrees) separate them. G is not on 435.415 (250 Hz or worse on every pass).

## What Doppler could not do

- One pass of four frames (2026-12-09 14:22 to 14:26 UTC): 2026-257 A to E were above the horizon, so one of them is the
  only 257 candidate. B fits to 63 Hz at +28 s and D to 268 Hz at +30 s, both at the edge of the +-30 s search, and
  Starlinks fit as well by chance. No identification.
- Three passes on three days together (14:22, 14:40 and 14:59 UTC windows, sharing one carrier constant): the best 257
  member fits to 1.2 kHz rms. Nothing fits. The likely reason is that the transmitter's carrier moves by kilohertz
  from day to day (crystal temperature, sunlight and eclipse), so one shared carrier constant is wrong.
- 2026-257 B, C and D are close on short passes; D is settled only by the longer Texas passes (above).

## Open items

| item | what is known | what would settle it |
|---|---|---|
| `49` = 257G | only PE2BZ's TinyGS fits (105 to 112 Hz), 4 frames at 436.985 | a pass with 3 or more `49` frames, or the 437.57 MHz beacon (a 2026-257 launch beacon on a channel the list gives to G; not fitted yet) |
| A, B, C, K, L, N, P | no signal found for any of them | a new first byte or beacon channel; the 2026-257 beacons are on 436.55, 436.89, 437.57 and 437.88 MHz |
| first byte `41`, tag Q40 | 32 frames over 6 days on 436.540 to 436.558 MHz, the channel of the 2026-257 beacon; the earlier guess 2025-313AG is withdrawn | a pass with several `41` frames fitted against the 2026-257 family |
| first byte `42`, tag G43, 436.083 MHz | decoded 2026-12-09 16:08 UTC (one CRC-ok, one CRC-bad), not placed | more passes |
| 436.17 to 436.23 MHz burst, 2026-12-08 03:21 UTC | short CSTP-style frames and two CRC-bad detections, not explained | a repeat sighting |
| 435.41 MHz beacon transmitter | power-on 2025-12-28 16:05 (launch 2025-313); Texas fits 2025-313AG (67278) at 435.416 MHz on three passes (6.8 vs 113 Hz best), about 1 kHz from H at 435.415 | one more strong pass; track frame number and uptime across days |
| FossaSat-2E24 lead at 435.417 MHz | fit 4 Hz on only 2 frames (#1902, #1903, 2026-12-09 14:48); listed by TinyGS only; frames not yet compared with what FossaSat sends | more frames; check the frame layout against FossaSat's |
| 436.55 MHz beacon is two spacecraft or a restarting counter | frame #1785 (up 4.61 d) then #1673 (up 5.15 d) with the same boot time; the same pattern at 435.41 MHz (two boots two minutes apart, 21:06 and 21:08, each with falling frame numbers) | see whether the frame number ever continues from a lower value |
| weekly reboots | in the Texas log most CSTP beacons reboot a whole number of weeks apart (for example 436.72 MHz at 11-29 20:41 and 12-06 20:42; 435.41 at 21:06 and 21:07); the 2026-257 batch on 11-28 and 12-05 about 02:15 | if new boots appear on 2026-12-12 about 02:15 (2026-257) and on 12-13 at the same times of day as above, the weekly join is right |
| KOSAR frequency | the log shows about 436.032 to 436.10 MHz depending on the frame; an alias of about half the bandwidth is suspected | not investigated |

## Frames that cannot be recovered

Two real frames (130 bytes, CRC flag set) fail CRC under every timing, drift and clock correction tried, and the CRC they
carried matches no variant of the usual constant bytes. They are weak signals. A search over the few variable bytes
was tried and rejected: it produced a spurious match.

Tianqi (400.2 MHz, SF10) frames that decode to `eb 00 00 4e` followed by `0xcc` to the end of the frame are filler: the same
bytes came out of three passes under every timing, frequency and drift variant, with the same CRC mismatch. They carry no
data and are not worth chasing. Other CRC-bad Tianqi frames are mostly rescued by the low-data-rate (LDRO) retry.

## Picking it up again

Leave the scanners running and log passes. After about a week, refresh the elements (see [elements.md](elements.md)) and
run Identify once (see [identification.md](identification.md)). Look first at 437.57 MHz (G?), 436.99 MHz (G) and 435.05 MHz (J), then at the unnamed first bytes.
