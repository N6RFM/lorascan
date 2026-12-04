# lorascan: blind LoRa scanner for 430-440 MHz

lorascan listens to a whole slice of the 70 cm band with an Airspy, finds LoRa packets **without being told where
they are**, decodes them, and shows everything live in a browser. It was built to see what the small LoRa
satellites in the 430-440 MHz band are doing (CSTP, Polytech Universe, PROVES and others) from a home station.
Identifying *which* satellite sent a packet is a separate offline step (Doppler fit against orbital elements).

> **LoRa decoding is done by [softlora](https://pypi.org/project/softlora/)**, a third-party library by
> **LibreCube and Hamza Hassan** (MIT licence, <https://gitlab.com/librecube/prototypes/gsoc-lora-sat-receiver>).
> lorascan does the wideband detection, sweeping, UI and identification around it. See [Credits](#credits).

Works with an **Airspy R2 behind a spyserver**, an **Airspy R2 or Mini plugged into the computer**, or any
**SoapySDR** device. Python 3, Linux (other systems untested).

- [Quick start](#quick-start)
- [Choosing the radio](#choosing-the-radio)
- [Everyday commands](#everyday-commands)
- [Keeping elements fresh](#keeping-elements-fresh)
- [The web UI](#the-web-ui)
- [After a pass: reports and identification](#after-a-pass-reports-and-identification)
- [Troubleshooting](#troubleshooting)
- [How it works](#how-it-works)
- [Example result](#example-result-what-the-scanner-found)
- [Credits](#credits) · [What is verified](#what-is-verified) · [Files](#files)

## Quick start

```bash
git clone https://github.com/N6RFM/lorascan.git && cd lorascan
python3 -m venv .venv && . .venv/bin/activate        # Debian/Ubuntu need a venv (PEP 668)
pip install -r requirements.txt                       # numpy, scipy, softlora, skyfield, sgp4

python3 scan.py --sim --implicit 16                   # try the UI with synthetic signals, no hardware
```

Open <http://localhost:8080/>. With a radio:

```bash
python3 scan.py --spy 192.168.1.50:5555 --gain 21                       # Airspy R2 behind a spyserver
python3 scan.py --radio r2 --gain 15                                    # Airspy R2 on this computer
python3 scan.py --radio mini --gain 15                                  # Airspy Mini on this computer
```

Add `--elements active.json --lat 40.0 --lon -90.0 --alt 200` (your own position, metres) to enable the
Identify button and the "who" hints. Get elements from CelesTrak and keep them fresh (see [Keeping elements fresh](#keeping-elements-fresh)).

## Choosing the radio

| You have | Command | Default rate |
|---|---|---|
| Airspy R2 behind a spyserver | `python3 scan.py --spy HOST:5555 --gain 21` | 2.5 MS/s (set by the server) |
| Airspy R2 on this computer | `python3 scan.py --radio r2 --gain 15` | 2.5 MS/s |
| Airspy Mini on this computer | `python3 scan.py --radio mini --gain 15` | 3 MS/s |
| Either Airspy, auto-detected | `python3 scan.py --radio airspy` | 2.5 / 3 MS/s |
| Anything SoapySDR drives | `python3 scan.py --radio soapy --soapy-args driver=airspy --gain 15` | 3 MS/s if offered, else 2.5 |
| No hardware | `python3 scan.py --sim` | 2.5 MS/s |

**Native Airspy (`--radio r2|mini|airspy`)** talks to libairspy directly; no extra Python package. Install the
system library (`sudo apt install libairspy0 airspy`) and make sure you have USB permission (the `airspy` package
usually installs the udev rule; unplug and replug). It refuses to start if you ask for `mini` and an R2 is plugged in.
Options: `--fs MSPS` (the radio must offer it, and fs divided by 62.5/125/250 kHz must be an integer),
`--gain 0-21` with `--gain-mode sensitivity|linearity`, `--serial HEX` if you have several, and `--bias-t` to power an
external LNA (off by default; leave it off unless your LNA needs it).

**SoapySDR (`--radio soapy`)** needs the Python bindings and a module for your radio
(`sudo apt install python3-soapysdr soapysdr-module-airspy`; create the venv with `--system-site-packages` so it can
see them). `--gain` is passed as the overall gain. Other Soapy radios should work but are untried.

**Spyserver (`--spy`)**: usually one client at a time, so close SDR# / SDR++ first ("connection closed by server"
means someone else is attached). Options: `--decim`, `--link-sps`, `--format int16|float|uint8`.

Stay at 2.5-3 MS/s. The usable width per slice is 80 % of the rate (2.0 MHz at 2.5, 2.4 MHz at 3 MS/s), and 6 or
10 MS/s makes the detector several times more expensive. Only one program can hold a native radio at a time.

## Everyday commands

Sweep the default plan (about five slices, 20 s each) and watch the UI:

```bash
python3 scan.py --spy HOST:5555 --gain 21 --elements active.json --lat 40.0 --lon -90.0 --alt 200
```

Sit on one slice so it gets all the airtime during a pass (a beacon every minute is easy to miss when sweeping):

```bash
python3 scan.py --spy HOST:5555 --gain 21 --centers 437.438 \
    --elements active.json --lat 40.0 --lon -90.0 --alt 200 --save-iq iq
```

A few slices only: `--centers 435.79 437.438 --dwell 15`. Other useful flags:

| Flag | Meaning |
|---|---|
| `--centers MHz [MHz ...]` | slice centres instead of the automatic plan |
| `--dwell S` | seconds per slice (default 20) |
| `--band LO HI` | band to cover in MHz (default 430 440) |
| `--bw 62.5 125` / `--sf62 8-12` / `--sf125 8-10` | LoRa bandwidths (kHz) and spreading factors to look for |
| `--max-len 255` | longest packet to wait for, bytes (PROVES frames are 252; do not set this low) |
| `--implicit LEN` | implicit-header packets of LEN bytes |
| `--save-iq DIR` | keep the IQ snippet of every detection for offline decoding experiments |
| `--no-decode` | detect only |
| `--invert-iq` | conjugate the IQ, if preambles look like down-chirps |
| `--log FILE` | detection log (default `detections.jsonl`) |
| `--port N` / `--host ADDR` | web UI address (default `0.0.0.0:8080`) |

**Leaving it running overnight.** Stop the computer suspending, and use the heartbeat to prove it stayed up. Once a
minute the scanner appends a line to `<log>-heartbeat.log` (`time center load rx_msps dropped_s det crc`):

```bash
tail -1 detections-heartbeat.log          # timestamp should be less than a minute old
tail -5 scan.err                          # run with   2>scan.err   to keep softlora's chatter out of the terminal
grep -c "same-slope alias" detections.jsonl
```

`load` should stay below about 0.8 and `dropped_s` should not keep growing. Do not run `identify.py` during a
pass: it competes for CPU and the scanner will drop samples.

## Keeping elements fresh

Nothing in lorascan downloads elements for you. The scanner reads the `--elements` file once at startup, and
`identify.py` reads whatever file you point it at. An old file does two kinds of damage:

- **Pass predictions and Doppler hints drift.** Expect minutes of timing error after a week or two, faster for a freshly
  deployed train that is still separating.
- **Identification blurs.** The Doppler fit asks which orbit explains the frequency curve. With elements that are weeks off,
  neighbouring satellites in a train become indistinguishable, and a wrong match can look like a clean fit.

lorascan warns you when the elements are old (median epoch 3 days or more is a warning, 7 days or more is "stale"):

- `scan.py` prints it at startup and re-checks every ten minutes while it runs; the web UI shows a banner, and the heartbeat
  log gets `elements_age=4.2d WARN` (or `STALE`) on each line.
- `identify.py` and the Report + identify button measure the age against the *detections*, not today, so a file from the
  day of the pass is fine for that pass. `python3 elemage.py active.json` checks a file by hand.

Refresh with a download that cannot replace a good file with a bad one, and keep a dated copy:

```bash
curl -fsSL "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json" -o active.new \
  && python3 -c "import json;json.load(open('active.new'))" \
  && cp active.json "active-$(date -u +%Y%m%d).json" && mv active.new active.json
```

Daily at 06:00 UTC from cron (`crontab -e`, one line):

```
0 6 * * * cd $HOME/lorascan && curl -fsSL "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json" -o active.new && python3 -c "import json;json.load(open('active.new'))" && cp active.json active-$(date -u +\%Y\%m\%d).json && mv active.new active.json
```

Rules of thumb:

1. **Restart the scanner after a refresh** (when it is not in the middle of a pass you want).
2. **Identify a pass with elements from the day of the pass**, such as `active-20261204.json`, not today's file. Elements a few
   days either side of the detections are fine; weeks are not.
3. **Brand-new objects.** CelesTrak's `active` group can lack objects catalogued only in the last day or two. For those you need
   Space-Track (free account) or a later refresh.
4. Dated copies are 7 MB each. Delete old ones when you no longer need to re-identify those passes.

## The web UI

Waterfall of the current slice, a table of detections (time, frequency, SF/BW, SNR, decode state, payload, a "who"
hint), slice status, and the load pill. The Detections toolbar:

| Button | What it does |
|---|---|
| Copy report | a text report of clusters, CRC-ok frames and their decoded fields, ready to paste |
| Report + identify | the same plus the Doppler identification (needs `--elements`, `--lat`, `--lon`) |
| Copy CRC-ok hex | only the validated payloads |
| Copy table / CSV | what is on screen / a spreadsheet file |
| Log | download the raw `detections.jsonl` |
| Clear view | empty the screen, keep the log |
| Reset log... | archive the log to `<log>-<UTC time>.jsonl` and start a new one (asks twice) |

The same data is at `/api/report[?identify=1]`, `/api/export.csv`, `/api/log` and `POST /api/clear`.

## After a pass: reports and identification

1. Click **Report + identify** and paste the result, or run the same thing offline.
2. **Orbital elements.** Download from CelesTrak, for example all active satellites as OMM JSON:

   ```bash
   curl -o active.json "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json"
   ```

   NORAD IDs above 99999 need OMM (`.json`/`.csv`), not TLE. Elements go stale within days: see [Keeping elements fresh](#keeping-elements-fresh).
3. **When can I see it?** `python3 passes.py --elements active.json --lat 40.0 --lon -90.0 --alt 200 --name PROVES --hours 24 --min-el 5`
   prints rise / peak / set times in local time with the maximum elevation. `--name ""` lists everything.
4. **Who was it?**

   ```bash
   LAT=40.0 LON=-90.0 ALT=200 tools/ident.sh active.json detections.jsonl      # compact output
   python3 identify.py --detections detections.jsonl --elements active.json --lat 40.0 --lon -90.0 --alt 200 --crc-only
   ```

   Useful flags: `--top N`, `--crc-only` (use only CRC-valid detections), `--merge` (test whether separate groups fit one orbit),
   `--min-el`. `identify.py` groups detections into passes, discards catalog objects that were below the horizon at any
   detection time, fits `f(t) = A - (f/c) * range_rate(t)` with one free constant, and ranks by residual rms. It prints
   the margin to the runner-up: **with only 1-3 detections, or satellites on near-identical orbits, the ranking means
   nothing.** The satellite's own frame counter and uptime are better for telling individual spacecraft apart.
5. **Are the decodes real?** `python3 tools/clockcheck.py detections.jsonl` compares each frame's own clock with the
   time it was received. Real CSTP frames land within a few seconds (a steady offset per satellite; a few satellites
   have clocks that are hours off, but steadily). Noise gives random values.

### PROVES satellites

PROVES frames are 252 bytes, LoRa SF8, 125 kHz, near 437.4 MHz. The first six bytes carry the spacecraft ID, and
`classify.py` labels them (shown in the "Who" column and the report):

| First 6 bytes | Spacecraft |
|---|---|
| `00 00 00 00 00 12` | Alcyone |
| `00 00 00 00 00 22` | Atlas |
| `00 00 00 00 00 32` | Electra |
| `00 00 00 00 00 42` | Taygeta |
| `00 00 00 00 00 52` | Maia |

The high nibble of byte 5 is the spacecraft ID (SCID 1-5), so **each PROVES satellite is identified by one valid frame**, unlike the short tags in the CSTP-family frames, which are not IDs. An unlisted SCID is shown as `SCID<n>?`. The packet ID is the reliable identifier; public catalogues disagree about which NORAD number is which. The PROVES
125 kHz decode path was confirmed on a real Electra pass on 2026-12-04 (one CRC-valid 252-byte frame).

**Frames whose CRC failed.** Several detections in a PROVES pass usually fail their CRC even when the ESP32 board decoded
them. lorascan gives each one the best ID it can, and says how it got it (report section "PROVES PASSES", and the live
"Who" column):

| Label | Meaning | How far to trust it |
|---|---|---|
| `[frame]` | CRC-valid frame, ID read from its first six bytes | certain |
| `[header]` | CRC failed but `00 00 00 00 00 <id>2` is intact | very likely right (random errors almost never leave that pattern) |
| `[pass]` | no usable header; the same pass has exactly one ID | probably, but wrong if two PROVES satellites are in view together; the report says "several IDs" in that case |
| none | nothing to go on, or a damaged header | not assigned |

A damaged header is deliberately *not* used: the IDs are one bit apart in places (Alcyone `0x12` and Electra `0x32`, Atlas `0x22`
and Electra), so a single bit error silently turns one satellite into another. Passes are separated by gaps of more than
15 minutes.

## Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `connection closed by server` | another client holds the spyserver; close SDR#/SDR++ |
| `no Airspy found` (native) | not plugged in, no udev permission (try once with `sudo`), or another program holds it |
| `libairspy not found` | `sudo apt install libairspy0 airspy` |
| `SoapySDR python bindings not found` | install `python3-soapysdr` and use a venv with `--system-site-packages` |
| measured rate far from expected | wrong `--decim` / `--link-sps` (spyserver), USB trouble, or a CPU that cannot keep up |
| red load pill, `dropped_s` growing | drop SFs/bandwidths you do not expect, close other programs, stay at 2.5-3 MS/s |
| detections but never a CRC-valid decode | check `softlora` is installed (the UI says so); a weak signal; or a same-slope alias (retried automatically) |
| many `header decode failed` lines in `scan.err` | normal: softlora complaining about detections that are not clean packets |
| packets look like nonsense in the CSTP decoder | the frame may be a Polytech Universe frame with the same header and a different layout (flagged "layout differs") |
| no detections at all | check the antenna and gain; try `python3 test/psd_check.py HOST:5555 15` (add 99.5 or 162.5 to try FM / NOAA); check the slice is not in a skip range |

Tuning checks on a new setup:
1. **Stream rate.** `scan.py` prints the device info, then measures the stream for 3 s. It should match the expected rate.
2. **Usable width per slice.** Defaults to 80 % of the rate. Raise `--usable` (MHz) only if the passband is flat that far.
3. **Format** (spyserver). INT16 by default; UINT8 leaves about 48 dB of range, which a strong carrier eats.
4. **Retune settle.** The first 1.0 s after each retune is discarded (`retune_discard_s`).
5. **Clock.** Packet times come from the host clock; keep it NTP-synced. Doppler fits care: 0.5 s of error is about 100 Hz near closest approach.

## How it works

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

### Sweep

Default plan for 430-440 MHz minus the ISM block and TETRA: 431.0, 432.05, 435.79, 437.438, 439.231 MHz (for 2.5 MS/s),
20 s each; a slice that produced a detection in the last 15 minutes gets double dwell. Each frequency is therefore
watched about 20 % of the time: fine for a pass of several minutes, marginal for a beacon every 60 s. Narrow it with
`--centers`. The UI can lock on one slice during a pass and resume the sweep. A radio plugged into a fast computer can
use a higher rate and watch more at once; the detector and engine do not care where the IQ comes from (a source is a
class with `start / retune / blocks / close`, see `spyserver.py` and `radios.py`).

### Detection (`lora_detect.py`)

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

### Decoding (`lora_decode.py`, which drives softlora)

Each detection becomes a snippet cut from the raw IQ ring, reduced to that one channel at 2x oversampling and centred on
the detected carrier, then given to `softlora.LoRaDecoder`. Attempts in order, stopping at the first valid CRC:
xhonneux sync, gr-lora-sdr sync, gr-lora-sdr with a 6-symbol preamble, and finally Chase soft decoding. Explicit headers
are the default; for implicit-header packets use `--implicit LEN`. The packet's frequency comes from softlora's offset
estimate (state `decoded`), otherwise from the SFD refine (`f_src: sfd`, about 1/4 bin: roughly 50 Hz at SF8, 3 Hz at
SF10), otherwise only the channel centre (`chan`, shown with a "≈").

**Same-slope alias retry.** The detector cannot tell SF8/125k from SF10/250k or SF6/62.5k (same slope). If the decode
at the detected SF/BW has no valid CRC, the decoder retries the same-slope pairs (two attempts each). A hit corrects the
detection's SF/BW and adds a note "same-slope alias: detected SFx/yk, decoded SFx/yk". Disable with `decode["alias"] = False`.

### Log format

`detections.jsonl`, one line per packet:
`{"t": ISO UTC, "f_hz", "sf", "bw", "snr", "crc_ok", "payload_hex", "payload_text", "state", "f_src", "note", ...}`.
Satellites often send each frame twice about 2 s apart, so identical payloads are common.

### Frame decoders (`classify.py`)

The 68-byte "CSTP telemetry" frame (header `00 02 7e c0 3e`) is decoded into sat clock (Unix time, bytes 6-9), frame counter,
resets, uptime, bus voltage and current, battery and cell voltage, battery percent and temperature. Polytech Universe
frames share the header but use a different layout; they are flagged "layout differs". The layouts were
**reverse-engineered** from captured packets and checked against a TinyGS decode of a CSTP-4.1 frame; they are not
from an official specification. Short tags such as `P1P` / `Q40` that appear in some frames are **not** a reliable
per-satellite ID.

## Example result: what the scanner found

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

### Second session: 2026-12-04 (Doppler fits, one station)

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

#### Cross-check with SatNOGS DB and TinyGS lists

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

## Credits

**Authors:** N6RFM (author and maintainer) with Claude (Anthropic). See [AUTHORS.md](AUTHORS.md).

**The LoRa decoding is not ours.** Packet synchronisation, demodulation, Hamming/CRC decoding and Chase soft decoding are
done by **[softlora](https://pypi.org/project/softlora/)** ("LoRa satellite receiver - sync, demodulate, and decode",
version 0.5.3 when this was written) by **LibreCube and Hamza Hassan**, MIT licence, project page
<https://gitlab.com/librecube/prototypes/gsoc-lora-sat-receiver>. lorascan installs it unmodified from PyPI
(`pip install softlora`) and calls its `LoRaDecoder`. softlora offers synchronisation options named `xhonneux` and
`gr-lora-sdr`; see softlora's own documentation for where those come from. Without softlora, lorascan still detects
packets but cannot decode them. `lora_tx.py` (the synthetic transmitter used by the simulator and tests) is adapted
from softlora's test helpers.

**What lorascan adds:** the blind wideband detector, the sweep and retune engine, the spyserver / native Airspy /
SoapySDR sources, the web UI, logging, the same-slope alias retry, the frame decoders in `classify.py`, and the offline
Doppler identification (`identify.py`, using skyfield and sgp4). Orbital elements come from CelesTrak or similar and
are not included. Channel hints come from amateur-radio community reports (TinyGS, SatNOGS, project documentation).
Licences and notices: [THIRD_PARTY.md](THIRD_PARTY.md). lorascan itself is MIT licensed, copyright N6RFM and contributors ([LICENSE](LICENSE)).

## What is verified

**On a real Airspy R2 through a spyserver, with real satellites:** blind detection, a 125 kHz / 252-byte PROVES-Electra decode with a valid CRC, softlora decoding of 62.5 kHz SF8
CSTP frames with valid CRCs, the frame layout (against a TinyGS decode), and the Doppler identification (several
groups fit with rms under 15 Hz).

**Only against simulators or fake objects:** detector accuracy, false alarms and timing against ground truth; the sweep
and retune logic; the spyserver client against a loopback fake server; the web UI; and `radios.py` (native Airspy and
SoapySDR, tested in `test/test_radios.py` against fake libairspy / SoapySDR objects; the detector was also checked at
3 MS/s).

**Not yet verified:** the native Airspy and SoapySDR sources on real hardware; the same-slope alias retry on a real alias signal; and softlora's frequency-offset sign
(`test/selftest_decode.py` is the check). `selftest_decode.py` currently fails in at least one environment (numpy 2.5.3),
where the synthetic transmitter's packets decode to garbage, so treat the simulator's decode results with care.

Reports of what happens on your hardware are the most useful contribution.

## Files

| file | role |
|---|---|
| `scan.py` | entry point, CLI |
| `engine.py` | reader/worker threads, sweep, dedupe, decode scheduling, log, heartbeat, events |
| `lora_detect.py` | channelizer, dechirp detector, SFD refine, alias handling |
| `lora_decode.py` | snippet to softlora, with the same-slope alias retry |
| `spyserver.py` | spyserver client (INT16 / FLOAT / UINT8) |
| `radios.py` | direct radio sources: native Airspy R2/Mini (libairspy via ctypes) and SoapySDR |
| `simsource.py` | simulator + fake spyserver (`python3 simsource.py 5555`) |
| `lora_tx.py` | synthetic modulator, adapted from softlora's test helpers |
| `webui.py`, `static/index.html` | web UI, standard library only |
| `classify.py` | frame decoders (CSTP telemetry, PROVES spacecraft IDs), channel hints, report/CSV builders |
| `passes.py` | rise/peak/set times of catalog objects for your location |
| `identify.py` | offline Doppler identification (needs `retune_scheduler.py` for its element loader) |
| `tools/ident.sh`, `tools/clockcheck.py` | compact identification output; decode reality check |
| `band_sweep.py` | standalone sweep planner/coverage check (not needed by `scan.py`) |
| `retune_scheduler.py` | watchlist-driven retune; only if you later follow known objects |
| `test/` | detector, pipeline, classifier, radio and protocol tests; run each file directly, e.g. `python3 test/test_classify.py` (`selftest_decode.py` needs softlora) |
