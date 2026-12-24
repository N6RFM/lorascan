# After a pass: reports and identification

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

1. Click **Report + identify** and paste the result, or run the same thing offline. The report opens with a plain-language SUMMARY and tables of the satellites that are not named yet (grouped by frame layout and first byte, by beacon boot time and frame counter, or by format); on a log of several days every time carries its date.
2. **Orbital elements.** Download from CelesTrak, for example all active satellites as OMM JSON:

   ```bash
   curl -o active.json "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json"
   ```

   NORAD IDs above 99999 need OMM (`.json`/`.csv`), not TLE. Elements go stale within days: see [Keeping elements fresh](elements.md#keeping-elements-fresh).
3. **When can I see it?** `python3 passes.py --elements active.json --lat 40.0 --lon -90.0 --alt 200 --name SATNAME --hours 24 --min-el 5`
   prints rise / peak / set times in local time with the maximum elevation. `--name ""` lists everything.
4. **Who was it?**

   ```bash
   LAT=40.0 LON=-90.0 ALT=200 tools/ident.sh active.json detections.jsonl      # compact output
   python3 identify.py --detections detections.jsonl --elements active.json --lat 40.0 --lon -90.0 --alt 200 --crc-only
   ```

   Useful flags: `--top N`, `--crc-only` (use only CRC-valid detections), `--merge` (test whether separate groups fit one orbit),
   `--min-el`. `identify.py` groups detections into passes (a detection joins a pass when the frequency step fits 300 Hz/s of Doppler drift plus 300 Hz, within 15 minutes and the same SF/bandwidth), discards catalog objects that were below the horizon at any
   detection time, fits `f(t) = A - (f/c) * range_rate(t)` with one free constant, and ranks by residual rms. Stray detections (a noise detection, or another transmitter in the same pass) are left out of that fit when at least 70% of the points still agree, so one bad frequency estimate cannot hide the right satellite; a wrong candidate keeps all its points. `known-sats.json` (your own list, next to `identify.py`; it is not tracked by git, and without one the placeholders in `known-sats.example.json` are used, so copy that file and edit it) lists satellites known for a channel and optionally a frame layout: `mhz`, `tol_khz` (default 12), `prefix` (hex the frames start with), `norad` (list) and a `note`. A pass on that channel keeps those satellites among its candidates, and is named "resolved from close calls" when one fits within 300 Hz, or "one of A / B" when several do. The names are provisional and never uploaded to SatNOGS. An entry with a `prefix` wins over a channel-only one. `len` (frame length in bytes) and `prefix` can be used without `mhz`: the entry then applies on any channel, which is how the first byte of the 130-byte frames (one value per satellite on some families, see `tools/firstbyte.py`) names a pass. A layout entry wins over a channel-only one. `--known FILE` reads another list. The scanner page's "Who (hint)" column uses the same first-byte entries for 130-byte frames (a `?` after the name marks a guess); it is a hint, and the real status comes from Identify. It prints
   the margin to the runner-up: **with only 1-3 detections, or satellites on near-identical orbits, the ranking means
   nothing.** The satellite's own frame counter and uptime are better for telling individual spacecraft apart.
5. **Are the decodes real?** `python3 tools/clockcheck.py detections.jsonl` compares each frame's own clock with the
   time it was received. For a frame layout that carries a clock, real frames land within a few seconds of the receive time (a steady offset per satellite; some satellites
   have clocks that are hours off, but steadily). Noise gives random values.

## Built-in frame decoders and CRC-bad frames

`classify.py` knows a few frame families whose first bytes carry a spacecraft ID (for example the 252-byte, SF8 / 125 kHz frames of
one amateur satellite group near 437.4 MHz, where the high nibble of byte 5 is the ID). Such a frame is labelled in the "Who" column and
the report from one valid frame. An unlisted ID is shown as `SCID<n>?`. The packet ID is the reliable identifier; public catalogues can
disagree about which NORAD number is which.

**Frames whose CRC failed.** In a pass of such a family several detections usually fail their CRC. lorascan gives each one the best ID it can,
and says how it got it (report section "PROVES PASSES", and the live "Who" column):

| Label | Meaning | How far to trust it |
|---|---|---|
| `[frame]` | CRC-valid frame, ID read from its first six bytes | certain |
| `[header]` | CRC failed but the ID bytes are intact | very likely right (random errors almost never leave that pattern); but if the ID is one or two bits from an ID read from a valid frame in the same pass (Alcyone `12` and Electra `32` differ by one bit), it is treated as a bit error and the frame takes the pass's ID |
| `[pass]` | no usable header; the same pass has exactly one ID | probably, but wrong if two satellites of the family are in view together; the report says "several IDs" in that case |
| none | nothing to go on, or a damaged header | not assigned |

A damaged header is deliberately *not* used: IDs can be one bit apart, so a single bit error silently turns one satellite into another.
Passes are separated by gaps of more than 15 minutes.

## Stopping and not repeating work

The Identify panel has a **Stop** button while a run is going. Each pass is saved to `identify-fits.json` (next to the detection log) as soon as it is fitted. The next run reuses every pass whose detections have not changed and fits only new ones, so a stopped run resumes where it stopped. The SatNOGS and TinyGS checks are always redone. Tick "fit every pass again" (CLI `--refit`) to redo everything, for example after a big catalog change. Frames already sent to SatNOGS are never sent twice: the upload ledger handles that, independent of the fits.

## Looking back at one satellite

`tools/satinfo.py` reads the files Identify leaves next to `detections.jsonl` and prints what the log holds on the satellites you name (any part of the name, or a NORAD number):

```
.venv/bin/python tools/satinfo.py NAME 12345             # passes, frequencies, frames sent / not sent
.venv/bin/python tools/satinfo.py NAME --frames         # plus every decoded frame in hex
.venv/bin/python tools/satinfo.py NAME --detections     # plus every detection of each pass, CRC bad too
.venv/bin/python tools/satinfo.py 12345 --fits          # plus unnamed passes where it was a candidate
.venv/bin/python tools/satinfo.py NAME --csv > frames.csv # satellite,UTC,MHz,SNR,hex per frame
```

It lists only what the last Identify run named, so run Identify first. Passes recorded before update73 lack the start/end/SF/BW columns until the next run.

The same views are in the web page: open `http://<host>:8080/review` (or the "Review & submit" link in the Identify panel). It lists the satellites named by the last run, shows a satellite's passes and frames when you click it, and lets you tick satellites and send only those to the SatNOGS DB. Frames sent earlier are never sent again.

Launch labels for beacons in the summary come from `launches.json` (copy `launches.example.json`; power-on time and tolerance per launch).

A worked example of the whole method on a real launch is on [Example](example.md).
