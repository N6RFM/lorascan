# Open questions: identifying the 2026-257 satellites

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

State of the investigation on 2026-12-09, written down so it can be picked up later. Nothing here is a confirmed
identification. Names in `known-sats.json` are provisional.

## What is established

- The 130-byte frames share one layout: a first byte that differs per transmitter, a 0 to 7 counter, constant bytes,
  a three-letter tag (Q50, Q40, Q32, P22, G43), then zeros. Several transmitters of one family are heard.
- At 436.35 MHz the first byte is `4d` (19 detections, 15 CRC-ok at the time of writing). Frames that fail CRC near
  the top of a pass are often drift victims; the live decoder now retries them (see the changelog).
- CSTP beacons near 436.55 MHz carry the satellite's own clock, frame number and uptime. A different transmitter near
  435.41 MHz sends the same kind of beacon with a different clock (2024-01-23) and uptime (about 2.7 days).

## What Doppler could not do

- One pass of four frames (2026-12-09 14:22 to 14:26 UTC): 2026-257 A to E were above the horizon, so one of them is the
  only 257 candidate. B fits to 63 Hz at +28 s and D to 268 Hz at +30 s, both at the edge of the +-30 s search, and
  Starlinks fit as well by chance. No identification.
- Three passes on three days together (14:22, 14:40 and 14:59 UTC windows, sharing one carrier constant): the best 257
  member fits to 1.2 kHz rms. Nothing fits. The likely reason is that the transmitter's carrier moves by kilohertz
  from day to day (crystal temperature, sunlight and eclipse), so one shared carrier constant is wrong.
- 2026-257 G, H and J cannot be told apart, nor B, C and D.

## Open items

| item | what is known | what would settle it |
|---|---|---|
| `4d` = 257D | first byte seen on its passes only; not an orbit fit | a pass with many frames (8 or more across the whole arch), fitted with its own carrier constant |
| `4a` = G, H or J | two passes fit all three with one carrier | beacon counters or uptimes per spacecraft |
| `4b` = 257B, `4c` = 257C | guesses by counting from a neighbour; one such guess already proved wrong | Texas passes and an Identify run on the `4c` frames near 435.15 MHz |
| first byte `42`, tag G43, 436.083 MHz | decoded 2026-12-09 16:08 UTC (one CRC-ok, one CRC-bad), not placed | more passes |
| 436.17 to 436.23 MHz burst, 2026-12-08 03:21 UTC | short CSTP-style frames and two CRC-bad detections, not explained | a repeat sighting |
| 435.41 MHz beacon transmitter | clock 2024-01-23, uptime about 2.7 d; the community lists 67278 / Object AG near 435.416 MHz | track its frame number and uptime across days |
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
run Identify once (see [identification.md](identification.md)). Look first at 436.35 MHz and 436.55 MHz.
