# Uploading to the SatNOGS DB

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

The scanner can send the frames it decoded from **positively identified** satellites to the
[SatNOGS DB](https://db.satnogs.org). It is off until you press the button, and it needs your callsign and station
position.

## What counts as positively identified

Nothing else is ever offered for upload.

| Source | Rule |
|---|---|
| Doppler identification | graded IDENTIFIED: 3 or more frames, fit within 50 Hz, runner-up at least 3 times worse |
| Tianqi (400.265 MHz) | byte 7 resolves to a single TIANQI satellite over two or more passes (see [Tianqi](tianqi.md)) |

PROBABLE matches, ambiguous groups, single frames and anything whose CRC failed are never uploaded.

## Using it

1. Start the scanner with the position (and, if you like, your callsign so the box is pre-filled):
   `scan.py ... --elements active.json --lat 32.94 --lon -97.13 --alt 210 --callsign N6RFM/5`
2. Run identification in the Identify panel (the Tianqi satellites need no run).
3. In **SatNOGS DB upload** check the callsign and press **Preview upload**. It lists each satellite with the
   number of new frames and the callsign and position that will be sent.
4. Press **Upload N frames**. Progress is shown; the first errors are listed if any frame is refused.

## What is sent

One request per frame to `https://db.satnogs.org/api/telemetry/`: the NORAD number, your callsign, the UTC time of
reception, the frame as hex, your longitude and latitude, and `lorascan <version>`. No login is used. The DB shows
your callsign with a Maidenhead grid square, not the exact position.

## Safeguards

* A ledger, `satnogs-sent.jsonl` next to the detection log, records every frame sent, so no frame goes twice.
* After five failures in a row the upload stops.
* The satellite must exist in the SatNOGS DB under that NORAD number, or the DB refuses the frame.

Frames are sent exactly as received (for Tianqi that is the full 100-byte frame including the zero padding).
