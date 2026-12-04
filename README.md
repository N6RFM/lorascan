# lorascan: blind LoRa scanner for 430-440 MHz

Sweeps an Airspy R2 or Mini (through a spyserver, directly, or through SoapySDR) across the band, finds LoRa packets without knowing
where they are, decodes them with the third-party [`softlora`](https://pypi.org/project/softlora/) library (see Credits), logs them, and shows it all in a browser. Satellite
identification is a separate, offline step (`identify.py`) that uses the log plus TLE/OMM elements.

```
spyserver  --2.5 MS/s INT16-->  reader thread  -->  queue  -->  worker thread
                                 (sweeps slices)               1.05 s blocks, 50 % overlap
                                                               channelize -> dechirp -> run detect
                                                               -> SFD refine (carrier, +/- 1 bin)
                                  decode pool  <-- snippet <-- ring buffer of raw IQ
                                  softlora (sync, demod, CRC, Chase)
                                        |
                       detections.jsonl  +  web UI (SSE)  -->  identify.py (offline)
```

## Web UI extras

The Detections toolbar has Copy report, Report + identify, Copy CRC-ok hex, Copy table, CSV and log download,
Clear view and Reset log (archives the log first). The same data is at `/api/report`, `/api/export.csv` and
`POST /api/clear`.

## Credits: what is and is not ours

**The LoRa decoding is not ours.** Packet synchronisation, demodulation, Hamming/CRC decoding and Chase soft decoding
are done by **[softlora](https://pypi.org/project/softlora/)** (version 0.5.3 when this was written), "LoRa
satellite receiver - sync, demodulate, and decode", by **LibreCube and Hamza Hassan** (MIT licence; project page
https://gitlab.com/librecube/prototypes/gsoc-lora-sat-receiver). lorascan installs it unmodified from PyPI
(`pip install softlora`) and calls its `LoRaDecoder`. softlora's synchronisation options are named `xhonneux` and
`gr-lora-sdr`; see softlora's own documentation for where those come from. If softlora is missing, lorascan still detects
packets but cannot decode them.

**What lorascan adds:** the blind wideband detector (`lora_detect.py`: channelizer, dechirp, run detection, SFD carrier
refinement), the sweep and retune engine, the spyserver / native Airspy / SoapySDR sources, the web UI, logging, the
same-slope alias retry, the CSTP / PROVES frame decoders in `classify.py`, and the offline Doppler identification
(`identify.py`, using skyfield and sgp4). Frame layouts in `classify.py` were reverse-engineered from captured and
TinyGS-decoded packets and are not from an official specification. See `THIRD_PARTY.md` for licences.

## Install and run

```bash
python3 -m venv .venv && . .venv/bin/activate      # Debian/Ubuntu need this (PEP 668)
pip install -r requirements.txt

python3 test/selftest_decode.py           # once: proves softlora decoding + frequency sign
python3 scan.py --sim --implicit 16       # try the UI with synthetic signals, no hardware
python3 test/psd_check.py HOST:5555 15    # is the radio hearing anything? (try 99.5 162.5 for FM / NOAA)
python3 scan.py --spy HOST:5555 --gain 15
```

A spyserver usually accepts one client at a time: disconnect SDR# / SDR++ before starting.

### Choosing the radio

| You have | Command | Default rate |
|---|---|---|
| Airspy R2 behind a spyserver | `python3 scan.py --spy HOST:5555 --gain 21` | 2.5 MS/s (set by the server) |
| Airspy R2 on this computer | `python3 scan.py --radio r2 --gain 15` | 2.5 MS/s |
| Airspy Mini on this computer | `python3 scan.py --radio mini --gain 15` | 3 MS/s |
| Either Airspy, auto-detected | `python3 scan.py --radio airspy` | 2.5 / 3 MS/s |
| Anything SoapySDR drives | `python3 scan.py --radio soapy --soapy-args driver=airspy --gain 15` | 3 MS/s if offered, else 2.5 |

`--radio r2|mini|airspy` talks to libairspy directly (`sudo apt install libairspy0 airspy`; no Python package
needed). It refuses to start if you ask for `mini` and an R2 is plugged in. Options: `--fs MSPS` (the radio must
offer it, and fs divided by every LoRa bandwidth must be an integer), `--gain 0-21` with
`--gain-mode sensitivity|linearity` (the two Airspy gain tables), `--serial HEX` if you have several, and
`--bias-t` to power an external LNA (off by default: leave it off unless your LNA needs it).

`--radio soapy` needs the SoapySDR Python bindings and a module for your radio
(`sudo apt install python3-soapysdr soapysdr-module-airspy`; make the venv with `--system-site-packages`).
`--gain` is passed to SoapySDR as the overall gain. Other Soapy radios work in principle but have not been tried.

Keep to 2.5-3 MS/s: the usable width per slice is 80 % of the rate (2.0 MHz at 2.5, 2.4 MHz at 3), and 6 or 10 MS/s
makes the detector several times more expensive. If you see `dropped_s` growing, the CPU cannot keep up.
Only one program can hold a native radio at a time (close SDR++ / SDR# first).

Open `http://<host running scan.py>:8080/`. With a catalog, the Identify button works:

```bash
python3 scan.py --spy HOST --elements cubesats.json --lat 40.0 --lon -90.0
```

## First run on the real radio: check these

1. **Stream rate.** `scan.py` prints the device info, then measures the stream for 3 s. It should say about
   2.5 MS/s. If it does not, adjust `--decim` (spyserver decimation *stage*, rate = max / 2^stage) or
   `--link-sps`.
2. **Usable width per slice.** Default `--usable 2.0` (of 2.5 MHz). Look at the waterfall edges, or feed a
   known carrier across a slice, and raise it toward 2.2 if the passband is flat that far.
3. **Format.** INT16 by default. UINT8 leaves about 48 dB of range, which a strong TETRA carrier eats.
4. **Retune settle.** After each retune the first 1.0 s of IQ is discarded (`retune_discard_s`).
   If the first block of each slice looks smeared, raise it.
5. **Clock.** Packet times come from the host clock (kept NTP-synced) minus constant link latency.
   Doppler fits care: 0.5 s of error is about 100 Hz near closest approach.

## Following a known satellite

Restrict the scan to one slice so it gets all the airtime during a pass. Example, PROVES-Electra
(LoRa, 437.4 MHz nominal, SF8, 125 kHz, CR 4/5; get fresh elements first, they go stale in days):

```bash
python3 scan.py --spy HOST:5555 --gain 15 --centers 437.438 \
    --elements electra.tle --lat LAT --lon LON --alt METRES
```

After the pass press "Run identification" in the UI.

## Sweep

Default plan for 430-440 MHz minus the ISM block and TETRA: 431.0, 432.05, 435.79, 437.438, 439.231 MHz,
20 s each (slices that produced a detection in the last 15 min get double dwell). Each frequency is
therefore watched about 20 % of the time: fine for a pass of several minutes, marginal for a beacon
every 60 s. Narrow it to where you expect traffic:

```bash
python3 scan.py --spy HOST --centers 435.79 437.438 --dwell 15
```

The UI can lock on one slice during a pass ("lock") and resume the sweep.

If the scanner can run on the spyserver host itself (the R2 on USB, SoapyAirspy, 10 MS/s), the 2.5 MS/s
link limit disappears and the whole band is watched at once. The detector and engine do not care where the IQ
comes from: write a source class with `start / retune / blocks / close` like `spyserver.py`.

## Detection (lora_detect.py)

Per slice block: one FFT, one small IFFT per channel (channels bw wide, spaced bw/2, critically sampled), then
dechirp per (BW, SF). A LoRa preamble is identical up-chirps, so every symbol-length window dechirps to the
same FFT bin whatever the window alignment: 4+ consecutive strong windows with the same bin is a preamble.
The SFD down-chirps give a second bin; (up + down) / 2 is the carrier offset to a fraction of a bin, with the
timing offset cancelled. Two traps are handled:

* (BW, SF), (2 BW, SF + 2), ... share one chirp slope, so one packet answers to several hypotheses. Aliases
  are rejected by their twin-peak signature, and the wider hypothesis is tested directly even if it is not in
  the scan list (a real SF12/125k packet is not reported as SF10/62.5k).
* The carrier estimate is only known modulo BW/2; the channel centring that captures the whole chirp wins.

Defaults scan 62.5 kHz SF8-12 and 125 kHz SF8-10 (the wide-hypothesis test covers 125 kHz SF11-12 and
250 kHz). Change with `--bw`, `--sf62`, `--sf125`. If the load pill is red, drop SFs you do not expect.

## Decoding (lora_decode.py)

Each detection becomes a snippet cut from the raw IQ ring, reduced to that one channel at 2x oversampling and
centred on the detected carrier, then given to `softlora.LoRaDecoder`. Attempts in order, stopping at the first
valid CRC: xhonneux sync, gr-lora-sdr sync, gr-lora-sdr with a 6-symbol preamble (as the PU-3 preset uses),
and finally Chase soft decoding. Explicit headers are the default; for implicit-header packets use
`--implicit LEN`. The packet's frequency comes from softlora's offset estimate (state `decoded`), otherwise from
the SFD refine (`f_src: sfd`, about 1/4 bin: roughly 50 Hz at SF8, 3 Hz at SF10), otherwise it is only the
channel centre (`chan`, shown with a "≈").

## Same-slope alias retry

A chirp's slope is BW^2 / 2^SF, so SF8/125k, SF10/250k and SF6/62.5k look identical to the dechirp
detector. If the decode at the detected SF/BW has no valid CRC, `lora_decode.decode` retries the
same-slope pairs (two attempts each). A hit updates the detection's SF/BW and adds the note
"same-slope alias: detected SFx/yk, decoded SFx/yk". Turn it off with `decode["alias"] = False`.

## Log and identification

`detections.jsonl`, one line per packet:
`{"t": ISO UTC, "f_hz", "sf", "bw", "snr", "crc_ok", "payload_hex", "payload_text", "state", "f_src", ...}`

`identify.py` groups detections into passes, discards catalog objects that were below the horizon at any
detection time, fits `f(t) = A - (f/c) * range_rate(t)` with one free constant, and ranks by residual rms. One
packet cannot separate close orbital neighbours; it prints the margin to the runner-up. NORAD IDs above 99999
need OMM (`.json`/`.csv`), not TLE.

## Example result: what the scanner found

One real session (a mid-latitude US site, Airspy R2 via spyserver, 437.438 MHz slice, 2026-12-03 22:04-22:11 UTC) decoded 23 CRC-valid LoRa frames, all SF8, BW 62.5 kHz, sync word 0x12, 6-symbol preamble, in four frequency groups.

| Group | Frames | Approx. frequency | Best Doppler fit (rms) |
|---|---|---|---|
| 1 | 8 | 436.726 MHz | 2025-155J / 64884 (137 Hz; weakest fit) |
| 2 | 6 | 437.161 MHz | 2025-155G / 64882 (6.6 Hz) |
| 3 | 5 | 437.241 MHz | 2025-155H / 64883 (11.9 Hz) |
| 4 | 4 | 437.321 MHz | 2025-155V / 64895 (100 Hz) |

How it was checked:
- Symbol-level check of saved IQ: six identical up-chirps, then sync symbols at +8/+16 bins, in every strong packet and most weak ones. The data symbols of weak packets match the strong ones far above chance.
- Every frame is 68 bytes with a fixed header. Bytes 6-9 are a little-endian Unix timestamp that tracks real UTC to within seconds. Bytes 10 and 24-25 are counters.
- Groups carry different counters and clocks, so they are separate transmitters. A merged single-orbit fit is rejected (`--merge`, rms 454 Hz).

These match the CSTP-4.x LoRa satellites from the 2025-07-25 Soyuz rideshare launch (62.5 kHz LoRa near 436.73, 437.16, 437.25 and 437.33 MHz, as reported by the amateur community and SatNOGS DB).

Caveats: the mapping of each channel to a specific NORAD object is by Doppler fit only, and sister satellites on nearly the same orbit are hard to separate (groups 1 and 4 especially). Public sources disagree on which NORAD number is CSTP-4.1 to 4.4. No published frame specification was found; the field meanings above are reverse-engineered. These are not PROVES frames.

## Files

| file | role |
|---|---|
| `scan.py` | entry point, CLI |
| `engine.py` | reader/worker threads, sweep, dedupe, decode scheduling, log, events |
| `lora_detect.py` | channelizer, dechirp detector, SFD refine, alias handling |
| `lora_decode.py` | snippet to softlora |
| `spyserver.py` | spyserver client (INT16 / FLOAT / UINT8) |
| `radios.py` | direct radio sources: native Airspy R2/Mini (libairspy via ctypes) and SoapySDR |
| `simsource.py` | simulator + fake spyserver (`python3 simsource.py 5555`) |
| `lora_tx.py` | synthetic modulator, adapted from softlora's test helpers |
| `webui.py`, `static/index.html` | web UI, standard library only |
| `classify.py` | frame decoders (CSTP telemetry, PROVES spacecraft IDs), channel hints, report/CSV builders |
| `passes.py` | rise/peak/set times of catalog objects for your location |
| `identify.py` | offline identification (needs `retune_scheduler.py` for its element loader) |
| `band_sweep.py` | standalone sweep planner/coverage check (not needed by `scan.py`) |
| `retune_scheduler.py` | watchlist-driven retune; only if you later follow known objects |
| `test/` | detector, pipeline, classifier and protocol tests; `selftest_decode.py` needs softlora (run each file directly: `python3 test/test_classify.py`) |

## Not verified here

Developed and tested without the radio and without softlora in the build sandbox. Verified: detector accuracy
and false alarms, timing against ground truth, sweep and retune logic, the spyserver client against a
loopback fake server, the web UI. Not verified: the native Airspy and SoapySDR sources (`radios.py`) against real hardware (`test/test_radios.py` only exercises them against fake libairspy / SoapySDR objects; the detector was checked at 3 MS/s with the simulator); the spyserver client against a real server (the protocol
constants come from the published header, the decimation-stage meaning and server retune latency are assumptions),
and every call into softlora (`test/selftest_decode.py` is the check; it currently fails in at least one environment with numpy 2.5.3, where the synthetic transmitter's packets decode to garbage, so treat the simulator's decode results with care). The same-slope alias retry has not been exercised on a real alias signal.
