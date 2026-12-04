# Changelog

## Unreleased

- Documentation split: the README is now a short overview and the detail lives in `docs/` (radios, usage, elements, identification, troubleshooting, how it works, results, verified, files).

## 0.1.0 (2026-12-04)

First public release. Blind LoRa band scanner for 430-440 MHz, with offline satellite identification.

**Scanning**
- Wideband blind detection by dechirping, in sweep or locked-on-one-slice mode, with a live web UI (waterfall, detections, report).
- Radio sources: Airspy R2 through a spyserver, native Airspy R2 / Mini (libairspy), and any SoapySDR device (`--radio`).
- Decoding through [softlora](https://pypi.org/project/softlora/) (LibreCube and Hamza Hassan, MIT): see THIRD_PARTY.md.
- Same-slope alias retry: when the CRC fails, the frame is retried at the SF/BW pairs that share the detected chirp slope.

**Identification**
- Frame families recognised: CSTP 68-byte telemetry (with clock and uptime checks) and PROVES 252-byte frames.
- PROVES spacecraft are named from the leading ID bytes (Alcyone, Atlas, Electra, Taygeta, Maia). CRC-failed frames get an ID
  from an intact header or from the other frames of the same pass, with the method shown.
- Doppler identification (`identify.py`) against orbital elements, with confidence rules and a SatNOGS / TinyGS cross-check in the README.
- Stale orbital elements are flagged at scanner start, in the UI, in the heartbeat log and in `identify.py`; `elemage.py` checks a file by hand.

**Tools and docs**
- `tools/ident.sh`, `tools/clockcheck.py`, `passes.py`, `elemage.py`.
- README with radio choice, everyday commands, troubleshooting, a worked example and a "What is verified" section.

**Known limits**
- Native Airspy and SoapySDR sources, and the alias retry on a real alias signal, are not yet tested on real hardware or signals.
- `test/selftest_decode.py` fails with numpy 2.5.3 (synthetic packets decode to garbage), so simulator decode results need care.
- Elements are not downloaded automatically; see "Keeping elements fresh".
