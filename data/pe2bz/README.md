# Data from PE2BZ (Ben)

[← lorascan README](../../README.md) · [worked example](../../docs/example.md)

Tables of fits that PE2BZ made with his own receivers and sent to N6RFM. The work is his; what is here is a copy, kept so that the
status rows in the [worked example](../../docs/example-results.md) can be checked against the evidence. PE2BZ is asked to confirm he is
happy for it to be kept here, and can have it corrected or removed at any time.

## g-49-per-pass.csv

2026-257G (first byte `49`, 436.990 MHz), refitted pass by pass with the orbital elements nearest in time. Received 15 Dec 2026.
Transcribed by hand (by Claude) from a screenshot of his spreadsheet, so check a value against his original before relying on it.

| column | meaning |
|---|---|
| `start_utc` | start of the pass (UTC) |
| `frames` | CRC-good frames in the pass |
| `receiver` | `R2` and `Mini`: his Airspy R2 and Airspy Mini; `TTGO`: his TinyGS board; `Mini/TTGO`: both heard it |
| `max_el_deg` | highest elevation of the pass, degrees |
| `elements_age_days` | age of the element set used, days |
| `rms_G_hz`, `rms_H_hz`, `rms_J_hz` | rms of the Doppler fit for 2026-257G, H and J, Hz (lower is better) |
| `best` | the object with the lowest rms of the three |

His note with it: G wins 8 of 10 multi-frame passes; all Airspy passes fit G at 11 to 59 Hz against 43 to 492 Hz for H; TTGO overall rms
G 115 Hz, H 179 Hz, J 611 Hz; elements at most 1.3 days old in November and up to 3.8 days for 9 to 14 Dec. The table compares G, H and J
only; whether other objects, 2025-313V in particular, were ranked too is asked. His TTGO logs cover 26 Nov to 2 Dec only, so they say
nothing about passes with no frames outside that window.
