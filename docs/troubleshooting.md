# Troubleshooting

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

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
| `stopped: reader: TimeoutError: timed out` after a good run | the spyserver stream stalled. On the server check `pgrep -af spyserver`, `lsusb \| grep -i airspy` and the network; then start `scan.py` again |
| the band map shows vertical streaks, black blocks or a smeared edge after you move to two or more slices | version 0.9.0 repainted the half of the band the radio was not watching with its last reading and let the faded slice edges overwrite good data; since update 307 each row paints only the watched slice (blank elsewhere), and `--usable 1.7` keeps the band ends out of the faded edge |
| detections are logged but none decode, with the note `channel extract: channel outside the slice`, on a slow radio such as an RTL-SDR at 250 kS/s | fixed after version 0.9.0 (issue #1): with no decimation the channel was rejected at any offset from the slice centre. Update; a channel is refused only if its edges pass the edge of the sampled band, so keep `--usable` and the slice centre so the signal and its Doppler stay inside |
| every satellite is heard off its usual channel by the same amount (say 0.8 MHz), for minutes to hours after a groundtrack pass | another program left the radio tuned elsewhere and the scanner kept labelling with its own centre. A SpyServer scanner now compares the server's own report with what it asked for: `scan.err` shows `radio: server says device center ... we asked ...` and the scanner asks again, three tries 5 s apart; `devc=` in the heartbeat shows the hardware centre. `python3 tools/shiftcheck.py` lists the stretches in an existing log |
| `scan.out` shows nothing new after starting with `nohup` | Python buffers output sent to a file; start with `python -u`, or check `*-heartbeat.log` and `pgrep -af scan.py` |
| a small grey mark on the band axis | a skip range: the ISM block (433.05-434.79 MHz) and the TETRA slot (438.4375-438.4625 MHz) are not scanned (`SKIP_DEFAULT` in `engine.py`) |
| the antenna did not follow a satellite | it must be on the Investigations list, `rotor_on` must be true (`curl -s localhost:8080/api/investigate`, or the BEAM control pill), and the pass must not be given to groundtrack. A restart without `--rotor` turns the rotor off unless you saved the choice on the page. `grep "rotor:" scan.err` shows "pointed at the rise of ..." then "tracking ..." when it works |
| every `rotor:` line twice, and the antenna parked in the middle of a pass | two rotor controllers in one scanner (fixed in 0.8.2: update and restart) |
| no detections at all | check the antenna and gain; try `python3 test/psd_check.py HOST:5555 15` (add 99.5 or 162.5 to try FM / NOAA); check the slice is not in a skip range |

Tuning checks on a new setup:
1. **Stream rate.** `scan.py` prints the device info, then measures the stream for 3 s. It should match the expected rate.
2. **Usable width per slice.** Defaults to 80 % of the rate. Raise `--usable` (MHz) only if the passband is flat that far.
3. **Format** (spyserver). INT16 by default; UINT8 leaves about 48 dB of range, which a strong carrier eats.
4. **Retune settle.** The first 1.0 s after each retune is discarded (`retune_discard_s`).
5. **Clock.** Packet times come from the host clock; keep it NTP-synced. Doppler fits care: 0.5 s of error is about 100 Hz near closest approach.

## Update elements says "not asking again before ..."

CelesTrak refused a request from this computer (403) and the folder `~/satelements/` shared with groundtrack holds both programs back for 24 hours, whichever of them was refused. Wait; see [Keeping elements fresh](elements.md#one-celestrak-download-for-every-program-on-the-computer).

## CRC-bad frames: really bad, or a setting?

A frame whose header decodes but whose CRC fails is either noise or a transmitter setting the decoder does not follow (low data rate optimisation forced on, a clock a little off, another SF/BW with the same chirp slope). With the scanner started with `--save-iq iq` each decode leaves its channel snippet in `iq/`; then:

```
.venv/bin/python tools/crctriage.py iq/ --mhz 435.9 437.1
.venv/bin/python tools/crctriage.py iq/ --since "2026-12-05 16:20" --until "2026-12-05 16:40"
```

The scanner itself now retries CRC-bad frames with small clock corrections (the note says so when that rescues one). The tool skips snippets the scanner already decoded, so only its failures are listed, with a summary at the end (`--verbose` for every variant, `--out rescued.jsonl` to keep rescued frames, `--update-log` to mark them decoded in `detections.jsonl` with the scanner stopped; the old log is kept as `.bak`). Each snippet gets a verdict: RESCUED (a variant gives a valid CRC, and which one), HEADER OK BUT CRC BAD EVERYWHERE (the header's length and CR, and the CRC sent against the CRC computed: noise or drift, not a setting), LIKELY FALSE HEADER (claims no CRC, so noise that passed the header check), or NO HEADER (a false or very weak detection). `tools/iqrescue.py` goes further on clock error and fractions of a bin.
