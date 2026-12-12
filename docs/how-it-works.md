# How it works

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

```
radio  --2.5-3 MS/s-->  reader thread  -->  queue  -->  worker thread
(spyserver / libairspy   (sweeps slices)                1.05 s blocks, 50 % overlap
 / SoapySDR)                                            channelize -> dechirp -> run detect
                                                        -> SFD refine (carrier, +/- 1 bin)
                          decode pool  <-- snippet <-- ring buffer of raw IQ
                          softlora (sync, demod, CRC, Chase)
                                |
               detections.jsonl  +  web UI (SSE)  -->  identify.py (offline)
```

## Sweep

Default plan for 430-440 MHz minus the ISM block and TETRA: 431.0, 432.05, 435.79, 437.438, 439.231 MHz (for 2.5 MS/s),
20 s each; a slice that produced a detection in the last 15 minutes gets double dwell. Each frequency is therefore
watched about 20 % of the time: fine for a pass of several minutes, marginal for a beacon every 60 s. Narrow it with
`--centers`. The UI can lock on one slice during a pass and resume the sweep. A radio plugged into a fast computer can
use a higher rate and watch more at once; the detector and engine do not care where the IQ comes from (a source is a
class with `start / retune / blocks / close`, see `spyserver.py` and `radios.py`).

## Detection (`lora_detect.py`)

Per slice block: one FFT, one small IFFT per channel (channels bw wide, spaced bw/2, critically sampled), then
dechirp per (BW, SF). A LoRa preamble is identical up-chirps, so every symbol-length window dechirps to the same FFT
bin whatever the window alignment: 4+ consecutive strong windows with the same bin is a preamble. The SFD
down-chirps give a second bin; (up + down) / 2 is the carrier offset to a fraction of a bin, with the timing offset
cancelled. Two traps are handled:

* (BW, SF), (2 BW, SF + 2), ... share one chirp slope (BW^2 / 2^SF), so one packet answers to several hypotheses.
  Aliases are rejected by their twin-peak signature, and the wider hypothesis is tested directly even if it is not
  in the scan list.
* The carrier estimate is only known modulo BW/2; the channel centring that captures the whole chirp wins.

Defaults scan 62.5 kHz SF8-12 and 125 kHz SF8-10 (the wide-hypothesis test covers 125 kHz SF11-12 and 250 kHz).

## Decoding (`lora_decode.py`, which drives softlora)

Each detection becomes a snippet cut from the raw IQ ring, reduced to that one channel at 2x oversampling and centred on
the detected carrier, then given to `softlora.LoRaDecoder`. Attempts in order, stopping at the first valid CRC:
xhonneux sync, gr-lora-sdr sync, gr-lora-sdr with a 6-symbol preamble, and finally Chase soft decoding. Explicit headers
are the default; for implicit-header packets use `--implicit LEN`. The packet's frequency comes from softlora's offset
estimate (state `decoded`), otherwise from the SFD refine (`f_src: sfd`, about 1/4 bin: roughly 50 Hz at SF8, 3 Hz at
SF10), otherwise only the channel centre (`chan`, shown with a "≈").

**Same-slope alias retry.** The detector cannot tell SF8/125k from SF10/250k or SF6/62.5k (same slope). If the decode
at the detected SF/BW has no valid CRC, the decoder retries the same-slope pairs (two attempts each). A hit corrects the
detection's SF/BW and adds a note "same-slope alias: detected SFx/yk, decoded SFx/yk". Disable with `decode["alias"] = False`.

**LDRO and clock retries.** If the header decodes but the CRC fails, the decoder retries with low data rate optimisation forced on (both sync algorithms; from SF10 up always, below that only once a header decoded), then with a clock-error grid of ±10, 20, 40 and 80 ppm (a transmitter crystal slightly off drifts long packets), then both together. A frame is kept only if its CRC is then valid, and the note says what worked ("CRC ok after a -10 ppm clock correction"). Disable with `decode["ldro"] = False` and `decode["ppm"] = False`. `tools/crctriage.py` runs the same variants on saved snippets (see troubleshooting).

## Log format

`detections.jsonl`, one line per packet:
`{"t": ISO UTC, "f_hz", "sf", "bw", "snr", "crc_ok", "payload_hex", "payload_text", "state", "f_src", "note", ...}`.
Satellites often send each frame twice about 2 s apart, so identical payloads are common.

## Frame decoders (`classify.py`)

The 68-byte "CSTP telemetry" frame (header `00 02 7e c0 3e`) is decoded into sat clock (Unix time, bytes 6-9), frame counter,
resets, uptime, bus voltage and current, battery and cell voltage, battery percent and temperature. Polytech Universe
frames share the header but use a different layout; they are flagged "layout differs". The layouts were
**reverse-engineered** from captured packets and checked against a TinyGS decode of a CSTP-4.1 frame; they are not
from an official specification. Short tags such as `P1P` / `Q40` that appear in some frames are **not** a reliable
per-satellite ID.

KOSAR 1.5 (NORAD 67264, 2025-313S; TinyGS "KOSAR 1.5 433", LoRa 436.1 MHz SF8/125k) sends frames that start with the
text `TINYGS` and `F2`, followed by a window onto a repeating stream of small records, so every frame starts at a
different record. Two record styles are understood so far: `06 06 60 <id> 43 <n> <4 bytes>` (the 4 bytes are
little-endian floats; ids 0x28 and 0x29 look like a position and velocity vector but stayed frozen for 13 hours, so they
are not a live fix) and `01 03 <id> <3 x uint16 mV>` (battery cell voltages, matching what TinyGS shows). The report
prints the cell voltages; the rest is not decoded.

## Tianqi frames

The Tianqi LoRa constellation near 400.265 MHz is decoded with SF10, 125 kHz, coding rate 4/5, explicit header, payload CRC, and
**low data rate optimisation (LDRO) on**; without LDRO the same frames show as CRC bad. The carrier shifts 7-30 kHz between frames. A frame is
100 bytes, only the first nine non-zero:

| Byte | Meaning |
|---|---|
| 0 | `eb` |
| 1-2 | frame counter, +1 per 15 s (6-bit wrap) |
| 3 | `10` |
| 4-6 | 24-bit big-endian seconds clock, shared by all satellites (no identity) |
| 7 | satellite number, not the CelesTrak number except for some satellites |
| 8 | group, `00`/`10`/`20`/`30` |

`tianqi_id.py` names the satellite inside the scanner (needs `--elements`, `--lat`, `--lon`). Byte 7 is used as a group key: for every frame
with the same value it keeps the TIANQI satellites above the horizon at every one of those frames. A CRC-ok frame whose layout does not match is
probably a false CRC pass and is labelled "odd layout".

| Label | Meaning |
|---|---|
| `TIANQI-18` | one candidate, seen on two or more passes (confirmed) |
| `TIANQI-18?` | one candidate, one pass so far |
| `TIANQI-27\|35` | neighbours in one orbit, cannot be separated |
| `Tianqi byte 7=18 (unnamed)` | no elements, or too many candidates so far. 18 is the byte value in the frame, **not** a satellite number; the label is not updated when later frames narrow it down, the TIANQI section of the report is |

`tools/tianqi_sat.py 37 38 --elements active.json --lat 40.0 --lon -90.0 --alt 200` lists every logged frame of the named satellites (receive time,
frequency, SNR, counter, clock, group byte, elevation / azimuth / range of that satellite, frame in hex); `--csv` prints one
`satellite,UTC,MHz,SNR,hex` line per frame, and `--byte7 29` lists the frames behind a label with the candidates. Only satellites named
beyond doubt can be given by number.
