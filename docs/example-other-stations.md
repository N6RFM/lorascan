# Other stations' data

[← worked example](example.md) · [lorascan README](../README.md)

Data from stations that are not ours counts the same as ours. Who gave what, and what we learned from it.

Two of the stations that matter here are not ours, and their data counts the same as ours. A fit from another station is an independent look from another place, which is the strongest check there is.

| who | what | where it is used |
|---|---|---|
| PE2BZ (Ben) | (his originals are posts in the LibreSpace thread and a Google Doc, listed in [`data/pe2bz/`](../data/pe2bz/README.md), which also keeps the per-pass fit of `49`) a table of which first byte belongs to which 2026-257 object, built from his own TinyGS logs and fits; fits of D, E, H and J (J 20 Hz vs 123 Hz for F; E 17 Hz on 17 frames; H 17 to 18 Hz); a fit of G (see [the Names table](example-results.md)); pass-by-pass fits of `3c` (435.334 MHz) and `3d` (435.500 MHz) against the four CSTP-4 objects, each pass with the elements nearest in time, from TinyGS and his own Airspy scan; the ID fields of the status frames (`3c` carries `01 50 32 32`, "P22"; `3d` carries `02 51 33 32`, "Q32"); a note that SatNOGS's CSTP-4.1 signal at 436.725 MHz is probably CSTP-4.4's 436.723 MHz | KeepTrack's names for 2026-257 (D is "Germes 4" from KAIS; E, F, G, H, J and K are placeholders "CSTP x.01" to "x.06" from STTS); the first-byte names in `known-sats.json`, the J row and the 2025-155 rows of [the confidence table](example-results.md) |
| TA8WTF | the first-byte-as-unit-number idea; first bytes `4b`, `4c`, `4d` and `45` from his own frames; the name ANSAT-1 for first byte `45` | [the first-byte table](example-collect.md) |

**Byte 12 is not a unit number.** PE2BZ noticed that byte 12 of the status frames reads `01` for `3c` and `02` for `3d`, which matches CSTP-4.1 and 4.2, and rightly called it a pointer, not proof. Our Texas log (CRC-good 130-byte frames, bytes 12 to 15) shows why it cannot be more: `3d`, `3e` and `3f` all read `02 51 33`, so it does not separate them; 2026-257 D, E and H (`4d`, `4c`, `4a`) all read `0e 51 35`, and J and G (`4b`, `49`) both read `10 47 39`. The field is a frame-type tag and a counter shared inside a group, not a satellite number. It does not help to confirm `3e` or `3f`.

**His evidence document of 29 Nov** ([copy](../data/pe2bz/README.md)) has seven chapters, each a transmitter with its fit against the whole catalogue: 2025-313AG (68-byte beacon, 435.416 MHz); 2025-313V (`47`, 436.995 MHz); 2026-257G and H (`49` and `4a`); 2026-257E and J (`4c` and `4b`); 2025-313Q (`45`); the two 125 kHz senders of 2025-313 in the 400 MHz band, AK and AJ; and 2026-257E with 2025-313AE, whose 68-byte beacons share 435.14 MHz. Where we heard the same things, the numbers agree with ours. It also gives frame layouts, the ID fields (`G94` for G, `Q50` for E and H, `P1Q` for V) and a note that the "Qnn" labels follow the operator's own numbering, not the launch letters, which is what our byte-12 check found too.

Its one warning for TinyGS users: his SX1278 board reads frequency offsets 7 to 10 percent too large at 62.5 kHz and SF8, so frequencies from such a board should not be used as carrier frequencies. Doppler fits that need no scale factor come from SDR measurements.

A note for anyone reading TinyGS exports: the "frequency error" column is the set frequency minus the received one, and the 9-byte "Error_CRC" packets are TinyGS placeholders, not frames.

---
← previous: [Neighbours that fit alike](example-neighbours.md)
