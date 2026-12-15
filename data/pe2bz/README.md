# Data from PE2BZ (Ben)

[← lorascan README](../../README.md) · [worked example](../../docs/example.md)

PE2BZ made these fits with his own receivers (a TinyGS board, an Airspy R2 and an Airspy Mini at Naaldwijk, the Netherlands) and posted them
in the public LibreSpace community thread on this launch. This folder keeps copies of two of his files, so the status rows in the
[worked example](../../docs/example-results.md) can be checked against the evidence, and lists where the rest of his work is.
**The files are his, not covered by this repository's MIT licence.** He is asked to confirm he is happy for the copies to be kept
here, and can have them corrected or removed at any time.

## Files here

| file | what it is |
|---|---|
| `g0x49_per_pass.csv` | his own file, unchanged (attached to post 52 of the thread): the refit of first byte `49` (2026-257G), pass by pass, 22 Nov to 14 Dec 2026 |
| `lora-identifications-evidence-2026-11-29.pdf` | his document "LoRa satellite identifications - evidence (PE2BZ, Nov 2026)", dated 29 Nov 2026, exported by N6RFM from his Google Doc on 15 Dec 2026 (the Google Doc may have changed since; it is linked below) |

### g0x49_per_pass.csv

| column | meaning |
|---|---|
| `start` | start of the pass (UTC), year 2026 |
| `n` | frames in the pass |
| `rcv` | `R2` and `Mini`: his Airspy R2 and Airspy Mini; `TTGO`: his TinyGS board; `Mini/TTGO`: both heard it |
| `maxel` | highest elevation of the pass, degrees |
| `age_d` | age of the element set used, days (the set nearest each pass) |
| `G`, `H`, `J` | rms of the Doppler fit for 2026-257G, H and J, Hz (lower is better) |
| `best` | the object with the lowest rms of the three |

His note with it: G wins 8 of 10 multi-frame passes; all Airspy passes fit G at 11 to 59 Hz against 43 to 492 Hz for H; TTGO overall rms
G 115 Hz, H 179 Hz, J 611 Hz; elements at most 1.3 days old in November and up to 3.8 days for 9 to 14 Dec. The file compares G, H and J
only. His document of 29 Nov says every identification is ranked against the whole catalogue, and that an earlier full-catalogue fit of
`49` put only 2026-257 objects on top; whether the 15 Dec per-pass table was ranked against the whole catalogue too is asked. His TTGO
logs cover 26 Nov to 2 Dec only, so they say nothing about passes with no frames outside that window.
`test/test_pe2bz_data.py` checks that `best` is the lowest of the three on every row and that the totals above hold.

## Where the rest is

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
| [52](https://community.libre.space/t/soyuz-2-1b-fregat-vostochny-2026-11-14-01-16-utc/15659/52) | 15 Dec | the refit of `49` (2026-257G), the KeepTrack names, and `g0x49_per_pass.csv` |

His Google Doc: [LoRa satellite identifications - evidence (PE2BZ, Nov 2026)](https://docs.google.com/document/d/1hJuO608O_bSfklChKoVqCAMYomGdyeE83nPbbiCYluA/edit?usp=sharing).
N6RFM's own posts in the thread are 42 to 47 and 53. His per-pass fits of `3c` and `3d` (post 50) are not yet kept here as a file.
