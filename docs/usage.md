# Using the scanner

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

## Everyday commands

Sweep the default plan (about five slices, 20 s each) and watch the UI:

```bash
python3 scan.py --spy HOST:5555 --gain 21 --elements active.json --lat 40.0 --lon -90.0 --alt 200
```

Tired of typing it? Copy `station.example.json` to `station.json` with the same settings (option names without the dashes) and `./lorascan.sh restart` does the rest; flags on the command line still override the file.

Sit on one slice so it gets all the airtime during a pass (a beacon every minute is easy to miss when sweeping):

```bash
python3 scan.py --spy HOST:5555 --gain 21 --centers 437.438 \
    --elements active.json --lat 40.0 --lon -90.0 --alt 200 --save-iq iq
```

A few slices only: `--centers 435.79 437.438 --dwell 15`.

Two slices for 435 to 437.7 MHz (the CSTP and 2026-257 channels): `--band 435 437.7 --usable 1.7`. The radio's filter fades toward the ends of each 2.5 MHz slice, so `--usable 1.7` puts the slice centres at 435.850 and 436.850 MHz and keeps both ends of the band in the flat middle of a slice. Each slice is watched for 20 s in turn, and every switch tells the radio its centre again, which also corrects a radio that another program (a groundtrack flowgraph) left tuned elsewhere. The band map paints only the slice being watched; the rest of the row stays blank until that slice comes round again.

A wider band: `--band 400 440` plans 21 slices instead of 5, so a full sweep takes about 7 minutes at the default 20 s dwell (about 100 s for 430-440 MHz) and each channel is heard less often. Short passes and 16-51 s beacons are easier to miss, and 400-430 MHz carries non-LoRa services. Other useful flags:

| Flag | Meaning |
|---|---|
| `--centers MHz [MHz ...]` | slice centres instead of the automatic plan |
| `--dwell S` | seconds per slice (default 20) |
| `--band LO HI` | band to cover in MHz (default 430 440); repeat for separate ranges, e.g. `--band 400 402 --band 430 440` (6 slices) |
| `--bw 62.5 125` / `--sf62 8-12` / `--sf125 8-10` | LoRa bandwidths (kHz) and spreading factors to look for |
| `--max-len 255` | longest packet to wait for, bytes (some frames are 252 bytes; do not set this low) |
| `--implicit LEN` | implicit-header packets of LEN bytes |
| `--save-iq DIR` | keep the IQ snippet of every detection for offline decoding experiments |
| `--no-decode` | detect only |
| `--invert-iq` | conjugate the IQ, if preambles look like down-chirps |
| `--log FILE` | detection log (default `detections.jsonl`) |
| `--port N` / `--host ADDR` | web UI address (default `0.0.0.0:8080`) |

**Leaving it running overnight.** Stop the computer suspending, and use the heartbeat to prove it stayed up. Once a
minute the scanner appends a line to `<log>-heartbeat.log` (`time center load rx_msps dropped_s det crc`, then `devc=` and `ctl=` when a SpyServer has answered a tune (the hardware's centre in MHz as the server reports it, and whether this client controls it; some servers never answer), then ` HELD` while the radio is lent to another program):

```bash
tail -1 detections-heartbeat.log          # timestamp should be less than a minute old
tail -5 scan.err                          # run with   2>scan.err   to keep softlora's chatter out of the terminal
grep -c "same-slope alias" detections.jsonl
```

`load` should stay below about 0.8 and `dropped_s` should not keep growing. Do not run `identify.py` during a
pass: it competes for CPU and the scanner will drop samples.

## The web UI

Waterfall of the current slice, a table of detections (time, frequency, SF/BW, SNR, decode state, payload, a "who"
hint), slice status, and the load pill.

When the scanner is set up with groundtrack, a **BEAM control ON** pill in the header says it is steering the antenna rotor
(with what it is doing: following a pass, waiting for one, or "groundtrack has the pass"); **BEAM control off** means it will
not move the rotor, and clicking either takes you to the Investigations page to change it.

The page is only a window: closing it does not stop the scanner, the detection log or the radio/beam controller, which start
with the scanner. When you open it again it shows the last 300 detections and carries on live; the waterfall picture starts
empty (the log has everything). The page costs the scanner almost nothing, so closing it does not lower the CPU load pill,
which is the decoder keeping up with the radio.

Under the band map, **Detections over time** plots every detection in the table as a dot at its time (x, UTC) and frequency (y), coloured by spreading factor, hollow when the CRC was bad. A pass shows as a short curved streak, a beacon as a row of dots, and a quiet band as an empty plot, so it tells at a glance that the radio is hearing things. The Band map and this plot each have a **Hide / Show** button; the choice is remembered in the browser. Buttons choose the last 15 min, 1 h, 6 h or 24 h (it plots what the table holds: the last 300 live detections, or what **Load from log** brought back); **Fit frequency** zooms the axis to where the dots are; click a dot to open that detection.
**Hover** a dot to see its time, frequency, SF/BW, state, the provisional name and, for CRC-ok 130-byte frames whose first byte is in `known-sats.json`, the NORAD ID (a name there is a guess until the Identify tool confirms it; beacons and CRC-bad frames have no NORAD ID). **Drag a box** to zoom to that time and frequency range, down to seconds; double-click the plot or press **Reset zoom** to go back (the 15 min to 24 h buttons also reset it). A LoRa burst at a few dB SNR does not show in the waterfall itself, which is why this plot exists.

Three sliders under the waterfall change how it looks (they are display only; detection never reads the waterfall):
**Smooth** is how many short spectra are averaged into each row (×1 is raw and very noisy, ×16 is the default and ripples by about
1 dB like an ordinary SDR waterfall, ×256 is nearly flat), **Contrast** is how many dB the colours cover, and **Brightness**
moves the noise floor up or down in the colours. **Reset** restores the defaults. The settings are kept in the browser. LoRa
signals around -10 dB SNR do not show in a spectrum however you set these: their power is spread over the whole channel, and the
detector finds them by de-chirping, which gains about 20 dB.

The Detections toolbar:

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

## After a restart: bringing back earlier detections

Restarting the scanner empties the on-screen table and the counters, but `detections.jsonl` keeps everything (it is only ever appended to; "Reset log" renames it to an archive, never deletes it). In the Detections header press **Load from log…**, give a From / To time in UTC (or one of the presets), tick "CRC ok only" if you only want good frames, and press Load. The archives are searched as well. Loaded rows carry a blue edge; Clear view empties the table again.
