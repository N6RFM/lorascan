# Tianqi satellites decoded by lorascan

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

lorascan decoded frames from the Tianqi LoRa constellation near 400.265 MHz. This page records what was decoded and under which settings. It holds no other captured data.

## LoRa settings that decode

| Parameter | Value |
|---|---|
| Frequency | about 400.265 MHz (carrier shifts 7-30 kHz between frames) |
| Spreading factor / bandwidth | SF10, 125 kHz |
| Coding rate | 4/5 |
| Header | explicit, payload CRC present |
| **LDRO** | **on**: each payload symbol carries SF-2 bits. Without it the same frames show as CRC bad |
| Frame | 100 bytes, only the first 9 non-zero |

Station: Southlake TX, Airspy R2, session 2026-12-04 / 05 UTC, 63 CRC-valid frames from 80 snippets.

## Frame layout (observed)

| Byte | Meaning |
|---|---|
| 0 | `eb` |
| 1-2 | frame counter, +1 per 15 s (6-bit wrap) |
| 4-6 | 24-bit big-endian seconds clock, shared by all satellites (no identity) |
| 7 | satellite number, not the CelesTrak number except for some satellites |
| 8 | group, `00`/`10`/`20`/`30` |

## Satellites confirmed

The CelesTrak TIANQI-n was the only one above the horizon at every frame carrying that byte-7 value (`tools/tianqi.py`).

| Satellite | Byte 7 | Frames | Example frame (UTC, SNR, hex) |
|---|---|---|---|
| TIANQI-23 | `17` | 8 | 21:06 to 23:02, up to 23 degrees elevation |
| TIANQI-18 | `12` | 2 | 2026-12-05 01:17:40.5, -15.1 dB, `ebfa2810c9ec341230` |
| TIANQI-18 | `12` | | 2026-12-05 01:17:55.5, -14.7 dB, `ebfa6810c9ec431230` |

## Tentative (one frame each)

| Satellite | Byte 7 | Frame |
|---|---|---|
| TIANQI-16 | `14` | 2026-12-05 01:43:10.5, -16.0 dB, `ebf9e810c9f22e1430` |
| TIANQI-17 | `10` | 2026-12-05 02:11:40.5, -3.0 dB, `ebf2a810c9f8dc1030` |

## Heard, but only to a pair

Byte 7 does not equal the CelesTrak number for these. The candidates are two neighbouring satellites, both overhead, so the data cannot separate them.

| Byte 7 | Frames | Candidates |
|---|---|---|
| 25 | 19 | TIANQI-33 or 26 |
| 26 | 7 | TIANQI-28 or 34 |
| 27 | 6 | TIANQI-27 or 35 |
| 28 | 4 | TIANQI-25 or 36 |
| 33 | 5 | TIANQI-34 or 28 |
| 34 | 3 | TIANQI-35 or 27 |
| 35 | 5 | TIANQI-25 or 36 |
| 36 | 2 | TIANQI-33 or 26 |

## Live naming

`tianqi_id.py` does this inside the scanner (needs `--elements`, `--lat`, `--lon`). For every CRC-ok frame it checks the layout (byte 0 `eb`, byte 3 `10`, zero padding after byte 8). A frame that fails is probably a false CRC pass and is labelled "odd layout". Otherwise it keeps, per byte-7 value, the TIANQI satellites above the horizon at every frame with that value:

| Label | Meaning |
|---|---|
| `TIANQI-18` | one candidate, seen on two or more passes (confirmed) |
| `TIANQI-18?` | one candidate, one pass so far |
| `TIANQI-27\|35` | neighbours in one orbit, cannot be separated |
| `Tianqi byte 7=18 (unnamed)` | no elements, or too many candidates so far. 18 is the byte value in the frame, **not** a satellite number; the label is not updated when later frames narrow it down, the TIANQI section of the report is |

## Frames of one satellite

`tools/tianqi_sat.py 37 38 --elements active.json --lat 32.94 --lon -97.13 --alt 210` lists every logged frame of the named
satellites: receive time, frequency, SNR, bytes 1-2, the clock, the group byte, the elevation, azimuth and range of that
satellite at that moment, and the frame in hex. Only satellites named beyond doubt are listed; for another number it shows
the candidates.

Add `--csv` for one `satellite,UTC,MHz,SNR,hex` line per frame (full hex), e.g. `... --csv > tianqi-37-38.csv`.

To see the frames behind a label, use the byte value: `tools/tianqi_sat.py --byte7 29 --elements active.json --lat 32.94 --lon -97.13 --alt 210`
prints the frames with byte 7 = 29, the satellites they can be (one elevation column each) and whether the passes narrow
it down. A TIANQI number such as `37` only works for a satellite that is named beyond doubt.
