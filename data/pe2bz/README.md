# Data from PE2BZ (Ben)

[← lorascan README](../../README.md) · [worked example](../../docs/example.md)

PE2BZ made these fits with his own receivers and posted them in the public LibreSpace community thread on this launch. The work is his;
this folder points to his originals and keeps a copy of the tables the status rows in the [worked example](../../docs/example-results.md)
rest on. PE2BZ is asked to confirm he is happy for the copy to be kept here, and can have it corrected or removed at any time.

## Where his originals are

The thread is [Soyuz 2.1b / Fregat, Vostochny, 2026-11-14 01:16 UTC](https://community.libre.space/t/soyuz-2-1b-fregat-vostochny-2026-11-14-01-16-utc/15659) (LibreSpace community); post numbers below.

| post | date | what it has |
|---|---|---|
| [22](https://community.libre.space/t/soyuz-2-1b-fregat-vostochny-2026-11-14-01-16-utc/15659/22) | 18 Nov | the LoRa signal at 436.905 MHz from an IQ file, with channel settings |
| [38](https://community.libre.space/t/soyuz-2-1b-fregat-vostochny-2026-11-14-01-16-utc/15659/38) | 21 Nov | the 436.350 MHz transmitter fitted to 2026-257D, with the method and results |
| [39](https://community.libre.space/t/soyuz-2-1b-fregat-vostochny-2026-11-14-01-16-utc/15659/39) | 23 Nov | four more passes for 2026-257D, average rms over nine passes |
| [40](https://community.libre.space/t/soyuz-2-1b-fregat-vostochny-2026-11-14-01-16-utc/15659/40) | 23 Nov | frame layouts of COSMOS 2606 and 2026-257D compared |
| [44](https://community.libre.space/t/soyuz-2-1b-fregat-vostochny-2026-11-14-01-16-utc/15659/44) | 6 Dec | answers on 436.350, 435.146, 435.406 and 436.905 MHz; the table of sender (first) bytes by satellite and the table of ID bytes; links the Google Doc below |
| [48](https://community.libre.space/t/soyuz-2-1b-fregat-vostochny-2026-11-14-01-16-utc/15659/48) | 14 Dec | TinyGS and Airspy logs of the new first bytes `3c` (about 435.334 MHz) and `3d` (about 435.500 MHz); how to export TinyGS packet data |
| [50](https://community.libre.space/t/soyuz-2-1b-fregat-vostochny-2026-11-14-01-16-utc/15659/50) | 15 Dec | the pass-by-pass fit of `3c` and `3d` against the four CSTP-4 objects |
| [52](https://community.libre.space/t/soyuz-2-1b-fregat-vostochny-2026-11-14-01-16-utc/15659/52) | 15 Dec | the refit of `49` (2026-257G), the KeepTrack names, and the attached `g0x49_per_pass.csv` |

Also his Google Doc [LoRa satellite identifications - evidence (PE2BZ, Nov 2026)](https://docs.google.com/document/d/1hJuO608O_bSfklChKoVqCAMYomGdyeE83nPbbiCYluA/edit?usp=sharing),
which holds the first-byte table and his fits of D, E, H and J. N6RFM's own posts in the thread are 42 to 47 and 53.
The file `g0x49_per_pass.csv` (post 52) is his original of the table below.

## g-49-per-pass.csv

2026-257G (first byte `49`, 436.990 MHz), refitted pass by pass with the orbital elements nearest in time. Received 15 Dec 2026.
Transcribed by hand (by Claude) from a screenshot of his spreadsheet, with the same nine columns as his `g0x49_per_pass.csv` in post 52; replace this
copy with that file once it has been downloaded and compared.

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
