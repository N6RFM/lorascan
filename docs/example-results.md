# Confidence, names and what is still open

[← worked example](example.md) · [lorascan README](../README.md)

Step 5 of the [worked example](example.md): what is confirmed, likely, weak or open, with the evidence for each, and the names.

| status | objects | basis |
|---|---|---|
| Confirmed | D, E, F, H | Doppler margin of several times, usually two or more passes or two stations; D, E and H are also fitted independently by PE2BZ (see [Other stations' data](example-other-stations.md)) |
| Confirmed at two stations | J | station B: first of about 16,960 on two bursts on two days, margins 2.0x and 1.4x over chance Starlink and Flock fits; PE2BZ's station: J at 20 Hz with 2026-257F second at 123 Hz; Texas 25 and 26 Dec: J 8 Hz vs 188 Hz (23x) and J 6 Hz vs 280 Hz (47x, 9 frames on a 62 degree pass) |
| Confirmed, other launches | 2025-313AD (first byte `40`, Texas, 19 Dec), 2025-313AA (first byte `46`), 2025-313Q (first byte `45`) and 2025-313AF (first byte `42`), both by repetition, 2025-313AG (beacon at 435.41), 2024-199K (first byte `3b`, by repetition) | Doppler margin of 5x and 16x; first byte `41` is AG too: first on 5 of 10 passes over two stations (confirmed at both stations) |
| Confirmed | G | Texas 23 Dec, pass 05:37 to 05:42 UTC (elements 0.6 h old, 4 frames at 436.985 to 437.002 MHz): G 6 Hz, H 239 Hz (40x), F 654 Hz, J 2,540 Hz. The rest agrees: `4a`, `4b`, `4c` and `4d` are H, J, E and D and `48` is F (next row of evidence below), so `49` is G, the only satellite and the only first byte left. Earlier fits agree: Texas has G first over H by 1.5x to 2.4x on three passes and J and F far behind; PE2BZ's refit of `49`, pass by pass with the elements nearest in time ([table](../data/pe2bz/g0x49_per_pass.csv); 10 Airspy frames, 22 Nov to 14 Dec; 36 TTGO frames on 436.990 MHz, 26 Nov to 2 Dec): G first on 14 of 18 passes and on 8 of 10 multi-frame passes; all six Airspy passes fit G at 11 to 59 Hz against 43 to 492 Hz for H; TTGO overall rms G 115 Hz, H 179 Hz, J 611 Hz. His table compares G, H and J; his document of 29 Nov says every identification is ranked against the whole catalogue and that a full-catalogue fit of `49` put only 2026-257 objects on top, and 2025-313V is a separate sender (`47`) that he fits on its own (see below). Whether the per-pass table was ranked against everything is asked, and our two stations' G passes this week are the second look. Our two stations heard 4 frames on 4 and 5 Dec, then nothing on two tracked high passes (13 and 14 Dec) |
| Confirmed at two stations, other launch | 2025-155V (first byte `3c`, CSTP-4.1, NORAD 64895) | PE2BZ, pass by pass with the nearest-epoch elements: first on 14 of 19 passes with 2 or more frames (4.3 on 3, 4.2 and 4.4 on 1 each), decisive on his Airspy passes (21 Hz vs 1,429 Hz and 41 Hz vs 699 Hz for the next object); station B: first or second on 4 of 5 usable passes, 62x ahead of 2025-155G on 10 Dec (3 frames per pass, thin) |
| Confirmed, other launch | 2025-155H (first byte `3d`, CSTP-4.2, NORAD 64883) | Texas 24 Dec 10:37 to 10:39 UTC (3 frames, low elevation): H 4 Hz, G 14 Hz, not separated; the 23 Dec second look had H 6 Hz vs V 133 Hz. Texas 22 Dec 22:05 UTC pass, elements 0.1 h old: H 30 Hz vs V 125 Hz, G 149 Hz (4.2x). Earlier: PE2BZ's station: first on 8 of 16 passes, including all six passes from 9 Dec 12:59 to 11 Dec 06:05 UTC where the elements are under a day old (16 to 92 Hz vs 113 Hz or more); 4.4 first on 4, 4.3 on 3. The overall rms is close (4.2 at 380 Hz, 4.4 at 386 Hz) and the deciding passes are mostly single frames, so he rates it likely, and so do we. Station B: the best joint assignment puts H on `3d` on both passes (see [the joint assignment](example-neighbours.md)). More multi-frame passes on 435.50 MHz are wanted; station B gets only 1 to 3 frames per pass |
| Confirmed, other launch | 2025-155G (first byte `3e`, CSTP-4.3, NORAD 64882) | Texas 24 Dec 10:39 to 10:43 UTC (3 frames): J 29 Hz vs G 35 Hz, not separated; `3f` is J by 19x on 23 Dec, so G stays by elimination. Texas 22 Dec 22:05 UTC pass, elements 0.1 h old: G 25 Hz vs J 132 Hz (5.3x). The 10:02 UTC pass that morning had left G and J unseparated. Earlier: station B: first on both good passes (180 Hz vs 304 Hz on 14 Dec, 104 Hz vs 150 Hz on 15 Dec, 1.7x and 1.4x), and in every best joint assignment (see below) |
| Confirmed, other launch | 2025-155J (first byte `3f`, CSTP-4.4, NORAD 64884) | Texas 23 Dec 21:36 to 21:43 UTC (7 frames, elements 0.6 h old): J 6 Hz vs G 113 Hz (19x). Texas 22 Dec 22:05 UTC pass, elements 0.1 h old: J 19 Hz vs G 110 Hz (5.8x). Earlier: station B: first on 14 Dec (126 Hz vs 140 Hz), second on 15 Dec (81 Hz vs 72 Hz); the best joint assignment over both passes puts it on `3f`. Margins of 1.1x, so one more good pass is wanted |
| Confirmed (PE2BZ; Texas 24 Dec), other launch | 2025-313V (first byte `47`, 436.995 MHz), 2025-313AE (68-byte beacon, 435.141 MHz), 2025-313AK (401.315 MHz) and 2025-313AJ (401.440 MHz, both 125 kHz LoRa in the 400 MHz band, outside our scans) | Texas 24 Dec, pass 05:04 to 05:10 UTC (elements 1.2 h old, 7 frames at 436.987 to 437.005 MHz): V 10 Hz, next object 230 Hz (23x). PE2BZ's Doppler fits against the whole catalogue: V 106 Hz on 10 frames over 6 passes against 4,575 Hz for the next; AE 79 Hz against 2,579 Hz on TinyGS and 32 Hz against 929 Hz on his Airspy; AK 14 Hz against 330 Hz and AJ 17 Hz against 487 Hz over three passes each. 2025-313Q is also fitted first at his station (23 Hz against 102 Hz on 30 Nov, 167 Hz against 318 Hz on 3 Dec), so it is confirmed at two stations |
| Confirmed, other launch | 2025-313AL (first byte `44`, 437.485 MHz, NORAD 67282) | Texas 23 Dec, pass 17:02 to 17:06 UTC (elements 1.2 h old, 3 frames at 437.479 to 437.495 MHz, elevation 12 to 44): AL 7 Hz, next object 121 Hz (17x); the nearest 2026-257 object is 4,898 Hz. Repeated on three more Texas passes with the same carrier (437.485 MHz), AL first of 17,001 objects each time: 26 Dec 17:27 UTC (9 frames, 5 to 52 degrees, 91 Hz, loose because of half-bandwidth wrap frames), 27 Dec 04:01 UTC (3 frames, 2 Hz) and 27 Dec 17:04 UTC (7 frames, 3 to 66 degrees, 9 Hz); the older passes need the elements of their own day (`--elements-dir`). The frames are in the 2025-313 launch's run of first bytes (`40` to `47`) and `44` was the one number not yet placed. KeepTrack lists Grifon-3 as AL (see Open below) |
| Confirmed, other launch | 2024-199N (first byte `38`, Polytech Universe-4, NORAD 61747) | Doppler fit first on two separate passes (29 Hz vs 139 Hz, 4.8x, on 11 Dec; 167 Hz vs 482 Hz, 2.9x, on 15 Dec); the 435.250 MHz channel and 62.5 kHz bandwidth match SatNOGS's listed transmitter; TinyGS carries it by name and NORAD number; sits in the `36` to `3b` run |
| Confirmed, other launch | 2023-091AN (first byte `35`, CSTP-1.1, NORAD 57202, 435.05 MHz) | `tools/poolfit.py`, Texas 7 to 31 Dec: 28 frames (15 days, one or two per pass, too few for passfit) pooled in one fit, each pass with the elements nearest in time. CSTP-1.1 has 22 of 28 frames within 50 Hz of one carrier (435.0503 MHz, rms 50 Hz on the 24 kept); Polytech Universe-3 (57191, same launch) 424 Hz with 4 frames within 50 Hz. The four low frames are low for both (the carrier was 0.2 to 0.7 kHz low on those days); one stray at 435.819 MHz is another signal. Of 146 objects of the four launches, 3 were above the horizon at every frame. The SatNOGS DB lists CSTP-1.1 at 436.075 MHz (the channel of Vladivostok-2) and Polytech Universe-3 at 436.55 MHz, neither at 435.05. An earlier all-frames screen (`tools/screen.py`, one elements set) could not tell 57191 from 57202 and had left `35` as Polytech Universe-3 |
| Confirmed, other launch | Polytech Universe-3 (2023-091AB, NORAD 57191): 68-byte beacons at 436.55 MHz (SF8, 62.5 kHz; this layout has the total uptime at bytes 20 to 23 and a clock in 2023 at bytes 6 to 9) | Texas pass of 31 Dec, 10:09 to 10:16 CST, 86 degrees: 14 frames, frequency falling from 436.5618 to 436.5427 MHz, power-on (packet time minus uptime) 09:00:00 to 09:00:05 UTC on every frame. TinyGS's Polytech_Universe-3 page showed uptime 24928 s at its 9:55 CST packet, a power-on of 09:00:02 UTC: the same spacecraft, to the second. Before that `tools/poolfit.py --clock` could not separate it from CSTP-1.1 (45 frames over 11 passes, 384 and 453 Hz). SatNOGS DB lists 436.55 MHz for 57191. TinyGS page times are the viewer's local time, here Texas |
| Confirmed, other launch | CSTP-1.2 (2023-091W, NORAD 57186): 68-byte beacons at 436.27 MHz (SF8, 62.5 kHz; uptime counter at bytes 20 to 23, older CSTP layout that lorascan lists as not decoded) | `tools/poolfit.py --mhz 436.25 436.30 --norad 57186`, Texas 6 Dec to 1 Jan: 189 frames over 50 passes, rms 78 Hz, carrier 436.2713 MHz (TinyGS lists 436.27), 188 of 189 frames with the satellite above the horizon; of 38 objects of the 2023-091 launch it is the only one visible at 90 percent of the frames. The reboot (packet time minus the counter) falls once a day and drifts one minute later each day, from 23:51:53 UTC on 5 Dec to 00:17:53 on 1 Jan (26 days with frames); TinyGS's CSTP-1.2 packet of 31 Dec 16:10 UTC (uptime 57182 s) gives 00:16:58, our frames of that day 00:16:56 to 00:16:58. Found by checking the TinyGS packet list of the station against the log |
| Confirmed, other channel | CSTP-1.1 (57202) 68-byte beacons at 436.076 MHz, 2023 clock | `tools/poolfit.py --clock`, 22 frames over 5 passes (21 to 27 Dec): 57 Hz against 313 Hz for 57191 (gap 256 Hz), carrier 436.0763 MHz; SatNOGS lists 436.075 for 57202. AF (`42`) 130-byte frames share this channel | 
| Confirmed, other launch | PROVES-Electra (NORAD 69795, 1998-067YL): the 252-byte SF8 / 125 kHz frames at 437.398 MHz (ID byte `32`) | `tools/passfit.py --mhz 437.385 437.41 --len 252`, Texas 24 to 28 Dec: first of 568 to 785 objects on 5 of 8 passes with 15 or more frames (rms 12 to 47 Hz, one pass 158 Hz), the same carrier 437.3978 to 437.3979 MHz each time; the other three passes are low-elevation passes where Starlink objects tie. The elements hold only PROVES-ELECTRA and PROVES-TAYGETA; KeepTrack lists PROVES-ELECTRA as 69799, so the packet ID (`32`) and the fit decide which NORAD number is Electra. SatNOGS DB lists Electra under the temporary number 98290 (LoRa 125 kHz, 437.400 MHz) and nothing under 69795 | 
| Lead only | two 2026-257 beacons at 437.57 MHz (H or G) and 437.88 MHz (probably D; its power-on, 14 Nov 2026 02:16:30 UTC, is within 5 s of a 436.32 MHz beacon, near D's channel) | one clean pass each, see below; the 436.55 beacons (68 bytes) fit J on one of three passes (2.8x), a thin lead |
| Unknown | A, B, C, K, L, M, N, P | no signal found yet |

## Names

Each object has a catalogue designation (launch plus letter) and NORAD number. A name appears only where an operator, TinyGS or KeepTrack lists one; a dash means nobody has given us one.

| launch | object | NORAD | first byte | name | operator | status | SatNOGS DB (16-17 Dec) | TinyGS list (17 Dec) |
|---|---|---|---|---|---|---|---|---|
| 2026-257 | D | 101391 | `4d` | Germes 4 (KAIS) (b) | - | confirmed | agrees (436.350; DB name Object D) | not listed |
| 2026-257 | E | 101392 | `4c` | CSTP x.01 (b) | - | confirmed | not in DB | not listed |
| 2026-257 | F | 101393 | beacon, `48` | CSTP x.02 (b) | - | confirmed (beacon; `48` first on 5 Texas passes: 14, 15 and 18 Dec loose, 28 Dec 16:17 UTC 3 frames F 3 Hz vs 26 Hz (8.7x), 29 Dec about 05:25 UTC 10 frames at 1 to 62 degrees F 10 Hz vs 146 Hz (14.6x); F about 20x ahead of the rest of 2026-257) | not in DB | not listed |
| 2026-257 | G | 101394 | `49` | CSTP x.03 (b) | - | confirmed (23 Dec pass, elements 0.6 h old: G 6 Hz vs H 239 Hz, 40x; by elimination and earlier fits 1.5x to 2.4x) | not in DB | not listed |
| 2026-257 | H | 101395 | `4a` | CSTP x.04 (b) | - | confirmed | not in DB | not listed |
| 2026-257 | J | 101396 | `4b` | CSTP x.05 (b) | - | confirmed, two stations (Texas 25 Dec: J 8 Hz vs 188 Hz, 23x; 26 Dec, 62 degree pass, 9 frames: J 6 Hz vs 280 Hz, 47x) | not in DB | not listed |
| 2025-313 | AA | 67272 | `46` | Grifon-2 | NOVSU? (Grifon series) [2] | confirmed | not in DB | Grifon-2 |
| 2025-313 | AF | 67277 | `42` | Vladivostok-2 | - | confirmed (Texas 5 to 30 Dec, `tools/poolfit.py --byte 42`: 167 frames over 56 passes, AF 106 Hz against 2813 Hz for 2025-313AN) | agrees (436.075; also lists 435.840, 435.050) | Vladivostok-2 |
| 2025-313 | AG | 67278 | `41`, beacon | - | - | confirmed, two stations | beacon agrees (435.416); `41` not listed | not listed |
| 2025-313 | Q | 67262 | `45` | ANSAT-1 (a) | - | confirmed, two stations (Texas recheck 15 Dec: first on 5 of 7 passes, margins to 3.4x; Bristol's two frames inconclusive) | agrees (435.735; DB name OBJECT Q) | ANSAT-1 |
| 2025-313 | V | 67267 | `47` | - | - | confirmed (PE2BZ; Texas 24 Dec: V 10 Hz vs 230 Hz, 23x) | not in DB | not listed |
| 2025-313 | AL | 67282 | `44` | - (KeepTrack: Grifon-3) | NOVSU? [2] | confirmed (Texas 23 Dec: AL 7 Hz vs 121 Hz, 17x; 27 Dec: 2 Hz and 9 Hz, first of 17,001 objects) | not in DB | not listed |
| 2025-313 | AD | 67275 | `40` | SM-3.1 | - | confirmed (Texas, elements under 6 h old: first on 17 Dec 16:09 UTC 5.6x, 17 Dec 17:40 UTC 2.3x and 19 Dec 03:53 UTC, 6 frames at 3 Hz vs 201 Hz, 67x; 19 Dec 05:26 UTC 46 Hz vs 90 Hz, 2.0x; earlier: first on 10 Dec, 3.5x). Bristol's three frames of 18 Dec 15:44 UTC do not fit AD (1,543 Hz, rank 42): unexplained, not a contradiction of the Texas fits | agrees (435.840; also 436.176); DB name Object AD | SM-3.1 (2 transmitters) |
| 2025-313 | AE | 67276 | `43` | VM-3.1 | Voyenmekh? (from the name) [3] | confirmed (Texas: first on 4 of 5 passes, margins to 40x; second on the fifth) | not in DB | VM-3.1 |
| 2025-313 | AE | 67276 | beacon, 435.141 MHz | VM-3.1 | Voyenmekh? (from the name) [3] | confirmed (PE2BZ; Texas 5 to 31 Dec, `tools/poolfit.py --mhz 435.10 435.18 --len 68`: 201 frames over 55 passes, AE 117 Hz against 1954 Hz for AD) | not in DB | VM-3.1 |
| 2025-313 | AK | 67281 | 401.315 MHz, 125 kHz | Grifon-1 | - | confirmed (PE2BZ) | agrees (Grifon-1) | Grifon-1 |
| 2025-313 | AJ | 67280 | 401.440 MHz, 125 kHz | Grifon-3 | - | confirmed (PE2BZ) | agrees (Grifon-3) | Grifon-3 |
| 2025-155 | V | 64895 | `3c` | CSTP-4.1 | STC [1] | confirmed, two stations; a second beacon at 437.321 MHz (Texas 3 to 31 Dec, `tools/poolfit.py --mhz 437.30 437.42 --len 68`: 57 frames over 21 passes, V 82 Hz against 457 Hz for H) | other channel (DB lists 436.725, the beacon) | CSTP-4.1 |
| 2025-155 | H | 64883 | `3d` | CSTP-4.2 | STC [1] | confirmed | other channel (DB lists 437.162) | CSTP-4.2 |
| 2025-155 | G | 64882 | `3e` | CSTP-4.3 | STC [1] | confirmed | agrees (435.575) | CSTP-4.3 |
| 2025-155 | J | 64884 | `3f` | CSTP-4.4 | STC [1] | confirmed | other channel (DB lists 436.723, the beacon) | CSTP-4.4 |
| 2024-199 | K | 61744 | `3b` | CSTP-2.11 | STTS [2] | confirmed | agrees (435.950) | CSTP-2.11 |
| 2024-199 | N | 61747 | `38` | Polytech Universe-4 | SPbPU [3] | confirmed | agrees (435.250) | Surve-260827-K4KDR |
| 2024-199 | AU | 61777 | `36` | CSTP-2.1 | STTS? (CSTP series) [2] | confirmed (first on three passes: 3.1x earlier; Texas 29 Dec 15:52 UTC, 6 frames at 2 to 29 degrees, AU 68 Hz vs Polytech Universe-4 284 Hz, 4.2x; Texas 30 Dec 03:13 UTC, 4 frames at 7 to 13 degrees, AU 7 Hz vs STARLINK-36851 69 Hz, 9.9x) | other channel (DB lists 437.485, outside our old scans; now covered, and a 2024-199 beacon spacecraft, #123, is heard there from 23 Dec: 11 frames, 437.478 to 437.494 MHz) | CSTP-2.1 |
| 2023-091 | AN | 57202 | `35` | CSTP-1.1 | - | confirmed (28 frames over 21 passes in one fit: 50 Hz against 424 Hz for Polytech Universe-3) | other channel (DB lists 436.075; frames on 435.050) | not checked |

The NORAD numbers were checked against the elements file (CelesTrak, fetched 14 Dec) on 16 Dec: all 23 rows match.

The SatNOGS DB column compares the frequency we hear each object on with the LoRa frequencies the [SatNOGS DB](https://db.satnogs.org) lists for the same NORAD number (`tools/satnogs_check.py`, 16 Dec). **Agrees**: the DB lists a LoRa transmitter within 60 kHz of our frequency. **Other channel**: the DB lists the object, but only on frequencies far from ours (the frequency is given); this says the DB has a different frequency on file, not that the identification is wrong. **Not in DB**: the DB has no LoRa entry under that NORAD number. The **TinyGS list** column says whether TinyGS tracks the NORAD number and under what name; the list holds names and catalogue numbers only, so no frequency can be compared. The 2026-257 rows were checked on 17 Dec.

Names come from TinyGS, apart from (a), which TA8WTF gave and the catalogue does not carry, and (b), which PE2BZ found in KeepTrack: D is "Germes 4" (KAIS); E to K are "CSTP x.01" to "x.06" (STTS), apparently placeholders, here in letter order (K is not in the table) with the number x unknown. We have not checked them, and the 2025-155 launch shows that the numbering need not follow the letters. Names for CSTP-4.1 and 4.2 are also used by PE2BZ. "Confirmed" means first on repeated separate passes; "two stations" means a second, independent station agrees. "Confirmed (PE2BZ)" means his fits are the evidence and we have not heard or fitted it ourselves (the two 400 MHz senders are outside our scans). "Likely" means the best fit leads (and the best joint assignment agrees, where we ran one), but the margins are too small or the passes too few to call it confirmed. "First byte only" means we have heard frames that start with that byte, but no Doppler fit has identified who sends them (each pass has 1 to 3 frames, too few to fit); the name comes from the unit-number run and the TinyGS list, and the row moves up once a pass with enough frames puts that object first.

## Launches and operators

All four launches are rideshares on a Roscosmos Soyuz-2.1b with a Fregat upper stage from Vostochny (site 1S), organised by Glavkosmos. Looked up on 17 Dec; a question mark marks an operator that is inferred from a series name, and a dash means none was found.

| launch | date (UTC) | main payload | rideshare | source |
|---|---|---|---|---|
| 2024-199 | 4 Nov 2024, 23:18 | Ionosfera-M 1 and 2 | about 50 small satellites (51 Russian, with the pair) | [2] [4] |
| 2025-155 | 25 Jul 2025, 05:54 | Ionosfera-M 3 and 4 | 18 small satellites, under Glavkosmos contracts | [3] [5] |
| 2025-313 | 28 Dec 2025, 13:18 | Aist-2T 1 and 2 (RKTs Progress/Roscosmos) | 50 small satellites, 48 under Glavkosmos contracts, including Iranian, Belarusian, Montenegrin and Kuwaiti ones | [3] [6] |
| 2026-257 | 14 Nov 2026 | "Soyuz Rideshare 17" (13 payloads; operator GKLS/FKA) | no payload list found | [7] |

Operator sources: [1] nanosats.eu, CSTP 4 (3U CubeSat built and operated by STC, Spetsialny Tekhnologichesky Center); [2] KeepTrack launch pages (CSTP-2.11 under STTS; Grifon-3 as 2025-313AL, NOVSU); [3] Glavkosmos news and launch pages (Polytech Universe-4 and -5 by Peter the Great St. Petersburg Polytechnic University, SPbPU; VM-3.1 named for Voyenmekh); [4] russianspaceweb.com/ionosfera-1-2.html; [5] russianspaceweb.com/ionosfera-3-4.html; [6] russianspaceweb.com/aist2t.html; [7] orbitalradar.com, Soyuz Rideshare 17.

Open: KeepTrack lists Grifon-3 as 2025-313AL, but the SatNOGS DB names 67280 (2025-313AJ) Grifon-3. One of the two is wrong. We take AJ as Grifon-3 (SatNOGS and TinyGS agree, PE2BZ hears it at 401.440 MHz, AK is Grifon-1 and AA is Grifon-2) and leave AL unnamed, with KeepTrack's name noted. First byte `44` is AL (confirmed on four Texas passes); nothing confirms the KeepTrack name.

**Beacon channels.** The 68-byte beacons have no first byte, so they are fitted by channel (`tools/passfit.py --mhz LO HI --min-frames 3`). Two 2026-257 beacons, heard only on 4 and 5 Dec, gave one usable pass each, so they stay leads:

| channel, MHz | clean pass (UTC) | frames | first | next best | reading |
|---|---|---|---|---|---|
| 437.57 | 4 Dec 05:07 to 05:10 | 3 | 2026-257H 133 Hz | 2026-257G 257 Hz (1.9x) | a 2026-257 object, H or G: siblings that three frames cannot separate |
| 437.88 | 4 Dec 05:15 to 05:19 | 5 | 2026-257D 68 Hz | 2026-257B 324 Hz, C 333 Hz (4.8x) | probably D, which would make it a second transmitter of D |
| 437.88 | 4 Dec 15:55 to 16:10 | 5 | no fit (every object over 1,200 Hz) | | unusable: 15 minutes of frames from a channel shared with another satellite |

One 2025-155 beacon is a lead of the same kind. On 16 Dec 09:52 to 10:01 UTC, station B heard 11 frames of the 68-byte beacon at 436.73 MHz (power-on 09:44, rebooted on 15 Dec at about 21:22 UTC) in the same pass as all four CSTP-4 first bytes. 2025-155G fits at 64 Hz, J 186 Hz, V 228 Hz, H 405 Hz, and the best Starlink 162 Hz: G is first by 2.9x in the family and 2.5x overall. All four were low (1 to 29 degrees) and close together, so this is one pass and a lean, not an identification. It does not support station A's lead that this beacon is CSTP-4.1 (V), which comes third; TinyGS's "CSTP-4.1" label at 436.734 MHz may name another satellite, or the channels rotate between satellites. On 16 Dec 21:55 to 22:04 UTC the same beacon (12 frames, carrier 436.726 MHz) fitted J 71 Hz, V 110 Hz, G 132 Hz and H 177 Hz, the best other object 3,538 Hz: a 2025-155 spacecraft again, but the four are within 2.5x of each other and the two passes disagree (G first on 16 Dec 09:52, J first on 16 Dec 21:55), so it stays a lead. H was last on both.

**Against the SatNOGS DB (16 Dec, `tools/satnogs_check.py`).** Nine of our 18 rows have a LoRa transmitter within 60 kHz of the channel we hear, under the same NORAD number: 2025-155G (`3e`, 435.575 MHz), 2025-313AF (`42`, 436.075), AG's beacon (435.416), Q (`45`, 435.735), AD (`40`, 435.840), AK and AJ (401.315 and 401.440 MHz, listed as Grifon-1 and Grifon-3), and 2024-199K (`3b`, 435.950) and N (`38`, 435.250). Not in the DB under that NORAD at all: 2025-313AA (our `46`, Grifon-2), V (`47`) and AE (`43` and its 435.141 MHz beacon). In the DB but on other frequencies: 2025-155V (CSTP-4.1) and J (CSTP-4.4) are listed at 436.725 and 436.723 MHz, the beacon channel (we hear 436.726 MHz), not at the 130-byte channels `3c` (435.330) and `3f` (435.655); H (CSTP-4.2) is listed at 437.162 MHz and 2024-199AU (CSTP-2.1) at 437.485 MHz, both outside our scans; AG's `41` (436.552 MHz) is not listed. 435.840 MHz is listed under both AD and AF; our fits put `40` there on AD (Confirmed at Texas, 19 Dec) and AF's `42` at 436.075 MHz, which the DB also lists. The DB's names are placeholders (Object AD, AF, AG, "OBJECT Q") where we use SM-3.1, VM-3.1 and ANSAT-1, names that come from TinyGS and TA8WTF. Units hop between channels, so a shared or neighbouring channel is a pointer, not an identification: the first byte and the Doppler fit decide.

**2026-257 against the DB and TinyGS (17 Dec).** Only D is in the DB: it lists "Object D" at 436.350 MHz, 10 kHz from our `4d` channel. E, F, G, H and J are absent from both the DB and the TinyGS list under those NORAD numbers. The reverse check shows two things worth a look: the DB lists Polytech Universe-5 (61745, inactive) at 436.350 MHz, the same channel as D, and lists 2025-313AF (67277) at 435.050 MHz, 10 kHz from our J `4b` channel (it also lists AF at 435.840, our AD channel). TinyGS names AF "Vladivostok-2" and lists N (Polytech Universe-4) under a survey name, "Surve-260827-K4KDR". Two more DB entries sit near our channels under other NORAD numbers: Vladivostok-1 (61751) at 436.805 MHz beside AA (`46`, 436.815) and HOD-HOD (61768) at 436.250 beside AE (`43`, 436.235).

**A 26-byte frame at 436.55 MHz.** On 16 Dec 16:40 to 16:50 UTC station B decoded 177 CRC-ok frames of 26 bytes in a single pass: one about every 3.1 seconds, drifting from 436.562 to 436.541 MHz through a closest approach near 16:45:40 UTC (21 kHz in all). They start with the header of the CSTP beacons (`00 02 7e`), and a counter byte rose from `b9` to `ba` in four minutes. Fitted without the 68-byte beacons that share the channel, the 174 frames of the main track fit 2026-257H at 84 Hz, G at 144 Hz and J at 581 Hz (elements 27 h old); no other object comes close. A 2026-257 unit, H or G by 1.7x: a lean. A few frames sit 25 kHz off the track and carry other counter values (`30`, `33`), so more than one unit may send this frame. A first fit of this pass, which used every frame inside the window, put O3b satellites first at 8,400 Hz because the 68-byte beacons were mixed in: `--byte` and `--len` on `fit_group.py` keep other transmitters out.

Both are on channels that went quiet after 5 Dec, so there is no second pass to repeat the fit on yet. G's first channel (436.987 MHz) is at the very top of the old 435 to 437 MHz coverage, where the radio's filter fades, so the silence after 5 Dec may be coverage, not G; the later `49` frames on 436.17 and 435.42 MHz were the same channel heard while the receiver was retuned (see "Why satellites seemed to change channel"). PE2BZ heard `49` on every day from 26 Nov to 2 Dec, including high midweek passes, and again on 9, 10, 11 and 14 Dec, so G does not transmit only after a reboot; why our two tracked passes heard nothing is open. Several other 2026-257 signals have not been heard by us since 5 Dec; whether they only transmit for a while after a reboot, or have stopped, is a guess that the log cannot settle.

**`48` (F) and `49` (G) after the 12 Dec reboot (Texas, 14 to 18 Dec).** Both were heard on the same three passes, so each fit can be set against the other. The MHz column is where the shifted receiver saw them, not the satellites' channels (see "Why satellites seemed to change channel"); the fits are not affected, because the fit solves for the carrier. `tools/passfit.py --byte`, elements nearest in time (3.7 to 21.6 h from the pass), rms in Hz:

```
pass (UTC)         byte  frames  MHz      first        next best                other candidates
14 Dec 15:46-15:51  49     6    436.17   G 45         H 107 (2.4x)             D, E, F, J beyond 300th
15 Dec 17:00-17:07  49     8    435.42   G 149        Starlink 193 (1.3x)      H 224
18 Dec 05:31-05:39  49     8    435.42   G 91         H 159 (1.7x)             D, E, F, J beyond 300th
14 Dec 15:47-15:53  48     8    436.64   F 173        Starlink 261 (1.5x)      G 39th at 859
15 Dec 17:00-17:07  48     8    435.90   F 89         LEGION 1 145 (1.6x)      G 118th at 1,874
18 Dec 05:31-05:38  48     7    435.90   F 110        Starlink 234 (2.1x)      G 50th at 2,062
```

F is first on all three `48` passes and G is first on all three `49` passes, and neither fits the other: that is a good sign, because F and G are in view together. But the margins are 1.3x to 2.4x, the fits are 45 to 173 Hz where confirmed ones are 1 to 7 Hz, and the 15 Dec `49` pass beats a Starlink by only 1.3x. Both were strong leads on the fits alone. What would have confirmed them: a pass with elements under 6 h old and a margin of several times. The 4 and 5 Dec frames (436.987 MHz, 4 frames) are 10 to 11 days from the nearest elements and give nothing. Bristol has not heard `48` or `49` at all; it hears these satellites about ten times less often than Texas (a different receive chain: filter and cable), so a silent Bristol pass says nothing. On 20 Dec at 04:53 to 05:04 UTC F and G were both over Texas at 45 degrees; the 2026-257 beacons and a frame on J's channel were heard but no `48` or `49` frame, so the transmissions are intermittent.

**2025-155 on 20 Dec (Texas).** All four first bytes `3c`, `3d`, `3e` and `3f` were heard on two good passes (09:29 to 09:35 UTC, peak 13 degrees, and 11:01 to 11:09 UTC, peak 24 degrees; 5 to 7 frames per byte per pass; elements 0.7 to 0.8 h from the pass). rms in Hz, best candidates:

```
byte  provisional  09:29 pass                  11:01 pass
3c    V            G 32, V 76, J 81            V 32, H 59, G 157, J 213
3d    H            COSMOS 81, J 112, G 119     H 112, V 138, J 216, G 266
3e    G            J 63, G 81                  G 27, J 73, V 207, H 228
3f    J            J 115, G 152                J 93, G 102, V 211
```

The fits separate the two pairs but not the members of each pair. On the better pass `3c` and `3d` fit the pair H and V and `3e` and `3f` the pair G and J, each 2 to 5 times better than the other pair. Inside a pair the provisional names fit best on the 11:01 pass (by 1.8x, 1.2x, 2.7x and 1.1x), but the 09:29 pass puts G ahead of V on `3c` and J ahead of G on `3e`. That is the geometry: H and V fly 8 km apart, and so do G and J, so their Doppler curves differ by under 100 Hz. Nothing here is upgraded; the G, J and H assignments stay as they were. `tools/separate.py` finds the passes that can tell a pair apart: the difference grows as the pair drifts, from under 60 Hz on 20 Dec to 236, 265 and 297 Hz (G against J) and 205, 243 and 288 Hz (H against V) on 23 Dec 21:34 to 21:46 UTC (62 degrees), 24 Dec 10:36 to 10:47 UTC (56 degrees) and 25 Dec 10:07 to 10:18 UTC (48 degrees). Those passes, with elements under 6 h old, are the ones to keep.

**2025-155 on 22 Dec (Texas) and the 2026-257 first bytes.** All four first bytes were heard again at 10:02 to 10:11 UTC (6 to 7 frames each; elements 0.2 h from the pass). rms in Hz, all passes so far and this pass:

```
byte  best fit       next              reading
3c    V   32 / 102   H   44 / 107     V by a little, H almost tied
3d    H   41 /  84   G   83 / 141     H clear (2x)
3e    J   22 / 122   G   59 / 141     J slightly ahead of G
3f    J    - /  70   G    - / 120     J ahead of G
```

The pair H and V is half separated: `3d` is H by a clear margin, which is consistent with `3c` as V. G and J are not separated: both `3e` and `3f` fit J better, and only one of them can be J, so `3e` as G drops from confirmed to likely. The next passes are 22 Dec 22:04 UTC and 23 Dec 21:34 UTC.

**2025-155 on 22 Dec, 22:05 to 22:13 UTC (Texas): all four separated.** 8 to 9 frames per byte, elements 0.1 h from the pass. rms in Hz, this pass:

```
byte  best fit       next              margin
3c    V   25         H  121            4.8x
3d    H   30         V  125 (G 149)    4.2x
3e    G   25         J  132            5.3x
3f    J   19         G  110            5.8x
```

Each byte has a different best satellite, so the four assignments are consistent with one another, and with the earlier pairs (H/V from `3c`/`3d`, G/J from `3e`/`3f`). The morning pass had left G and J unseparated; this pass told them apart. `3c` V, `3d` H, `3e` G and `3f` J are marked confirmed on this pass; the 23 Dec 21:34 UTC pass is the second look.

On 2026-257, `4a`, `4b`, `4c` and `4d` are H, J, E and D, which leaves `48` and `49` for F and G. The 22 Dec re-fit of `48` puts F at 89 to 110 Hz and the next 2026-257 object at 1,874 Hz or more (about 20x), so `48` is F, marked confirmed, and `49` is G. The fresh-elements pass came on 23 Dec (05:37 to 05:42 UTC, elements 0.6 h old, 4 frames): G 6 Hz against H 239 Hz, F 654 Hz and J 2,540 Hz (40x), so `49` is confirmed as G. The same pass heard `48`'s home channel (437.468 to 437.485 MHz) on 2 frames, which are too few to fit. Two later passes with `--min-frames 3` and current elements settle it: 28 Dec 16:17 to 16:19 UTC (3 frames, 10 to 26 degrees) F 3 Hz, next object 26 Hz (8.7x); 29 Dec (10 frames, 1 to 62 degrees, carrier 437.4752 MHz) F 10 Hz, next object 146 Hz (14.6x). The 28 Dec 05:43 UTC pass (3 frames, 9 to 24 degrees) ranked F eighth at 113 Hz, a low-elevation fit too loose to count either way. The criterion of elements under 6 h old was too strict for `48`'s 20x margin, but it stays right for 2025-155, where the margins are 1.1x to 2.7x.

**2025-155 second look (Texas, 23 Dec 21:36 to 21:44 UTC, elements 0.6 h old, 29 frames).** `3c`: V 5 Hz vs H 232 Hz (46x). `3d`: H 6 Hz vs V 133 Hz (22x). `3f`: J 6 Hz vs G 113 Hz (19x). `3e`: J 46 Hz vs G 77 Hz, not separated on this pass (8 frames, G and J close together). Because `3f` is J by 19x and a satellite has only one first byte, `3e` is G, which also matches the 22 Dec 22:05 UTC pass (G 25 Hz vs J 132 Hz, 5.3x). All four assignments are consistent with one another and with the earlier passes.

**Channels per satellite (Texas, 4 to 23 Dec, `tools/homechan.py`).** The middle of each cluster of CRC-ok frames, with the stretches where the radio was shifted left out (170 of 4,092 frames). Each 130-byte first byte has one channel; the satellites with two channels are the ones with a frame channel and a beacon channel. "(DB)" means the channel comes from the SatNOGS DB, not from our fit.

```
Sat          Byte  Frames (MHz)  Beacon (MHz)             Frames  Days
2026-257 D   4d    436.351       not matched              125     18
2026-257 E   4c    435.143       not matched              109     17
2026-257 F   48    437.483       436.898                  4       2
2026-257 G   49    436.987       -                        8       3
2026-257 H   4a    435.416       436.551                  185     19
2026-257 J   4b    435.055       not matched              87      17
2025-155 V   3c    435.332       436.727 (DB)             160     17
2025-155 H   3d    435.497       436.418                  162     17
2025-155 G   3e    435.577       436.278                  160     17
2025-155 J   3f    435.658       435.906                  176     18
2025-313 AD  40    435.838       436.175 (DB)             144     18
2025-313 AG  41    436.549       -                        112     18
2025-313 AF  42    436.074       436.073 / 435.050 (DB)   110     18
2025-313 AE  43    436.235       435.141                  144     18
2025-313 Q   45    435.733       -                        65      14
2025-313 AA  46    436.813       -                        66      17
2024-199 K   3b    435.949       -                        68      15
2024-199 N   38    435.252       -                        99      16
2024-199 AU  36    436.904       -                        50      14
2025-313?    44    437.482       -                        7       2
2025-313?    47    436.989       -                        3       2
2023-091AN   35    435.046       -                        10      8
```

`36` (AU) also has 13 frames at 436.085 MHz on 16 and 18 Dec: that is 436.904 minus 0.82 MHz, the receiver shift of those days, kept in the list only because no other first byte was off at the same time. `44` and `48` share 437.48 MHz, and `47` and `49` share 436.99 MHz. Three beacon channels do not match the earlier beacon fits (2025-155 V at 436.49 to 436.51, G at 436.31 to 436.35, and the unplaced 435.414 beacon with 141 frames); the DB's beacon channels for 2025-155 V and J (436.725 and 436.723) are one cluster here, 436.727.

**Why satellites seemed to change channel (Texas, 14 to 23 Dec).** What we believe now, and how sure we are:

- *Found.* The groundtrack flowgraphs (HADES-SA at 436.875 MHz, UMKA at 437.625, MONITOR-3 at 435.290, and others) tune the shared radio to their own centre when a pass starts. The old single-slice scanner told the radio its centre once, at start-up, so after a pass the radio could stay where the flowgraph left it while the scanner kept labelling frames as if it were at 436.000 MHz. Every frame then came out shifted by the same amount: about -0.82 MHz after HADES-SA, -1.58 MHz after UMKA, +0.77 MHz after MONITOR-3. `tools/shiftcheck.py` finds nine such stretches (14 Dec 15:22, 15 Dec 16:59, 16 Dec 15:25, 18 Dec 03:30, 04:20 and 05:31, 23 Dec 03:49 UTC, and others), each starting after a named groundtrack pass; the last one ended when the scanner was restarted. The pairs seen earlier (`48` at 436.65 and 435.90 MHz, `49` at 436.987, 436.17 and 435.42 MHz) are one channel each, 437.48 and 436.987 MHz, shifted by those amounts.
- *Not affected.* Orbit fits and identifications: `passfit.py` solves for the carrier, so a constant shift does not change them. PE2BZ's fits and our first-byte identifications stand.
- *Affected.* Anything that used the channel: channel-based hints, clusters, the beacon-by-channel fits, and statements that a satellite "moved" or "went quiet". Those need the shifted stretches left out (`shiftcheck.py` lists them) or re-reading.
- *Not yet known.* Why the scanner stayed shifted after the pass when it is meant to hold and re-tune (`investigate.py` yields the radio from AOS-60 s to LOS+30 s, and passes 20 to 23 Dec show the hold covering the flowgraph); candidates are a pass-end race or the earlier days having no hold. KOSAR was also heard on 436.905, 436.550 and 437.890 MHz, which the shift pattern does not explain.
- *Change made.* The scanner now sweeps two slices (`--band 435 437.7 --usable 1.7`, centres 435.850 and 436.850 MHz), which re-sends the tune every 20 s, so a shift left by a pass is corrected within about 20 s. Check it after the next passes with `shiftcheck.py --show DATE`. First result, 23 Dec: after the 04:34 UTC restart no shifted stretch appeared in six held passes (four under the one-slice scanner, one under the two-slice one), and the rare first bytes came in at their own channels (`49` 5 frames at 436.986 MHz, `48` 3 at 437.468, `47` 4 at 437.005, `44` 3 at 437.495 MHz). That supports the explanation but does not yet show the re-tune correcting a shift, because the one-slice scanner also stayed clean; the test is a pass that ends early, like the 03:28 UTC MONITOR-3 pass, followed by a shifted stretch that ends within about 20 s.

**When `49` is heard (Texas, log to 22 Dec; confirmed as G on 23 Dec, see above).** 26 CRC-ok frames in six passes on five days (4, 5, 14, 15 and 18 Dec; seen at 436.987, 436.17 and 435.42 MHz, which are one channel, 436.987, with the receiver 0.82 and 1.57 MHz low on the last four). When it is heard it is steady, one frame a minute for the whole pass; `48` is heard on the same passes. `4a` to `4d` were heard every day, so the silent days are not a receiver fault. Of 31 Texas passes of G above 20 degrees from 4 to 20 Dec, `49` was heard on 4 (plus two low passes), about 1 in 8, and the best passes (87, 80, 79 and 72 degrees) were silent. The likely reason is coverage: 436.987 MHz (and `48`'s 437.48 MHz) sat at or past the top edge of the old 435 to 437 MHz band, so they were heard only while the receiver happened to be parked high. The scanner now covers 435 to 437.7 MHz; the next F and G passes test this. Until then "on and off sender" is not established. `tools/sunlit.py` shows it is not sunlight (heard passes 50 % lit, silent passes 48 %; two heard passes were in Earth's shadow) and `tools/byteframes.py` shows no link to the Friday reboot window. Whether it is also an on and off sender is open; the plan is to keep the scanner on every F and G pass.

**2026-257 H draws a high current on most days (Texas, log to 22 Dec; open).** `tools/ibus.py` lists the CSTP telemetry frames of the 436.55 MHz channel by bus current. Until 10 Dec the current is a steady 0.15 to 0.2 A. From 11 Dec it rises to 1.5 to 2 A for runs of 5 to 10 minutes or more (as long as the pass lasts) on 8 of 11 days (11, 12, 16, 17, 18, 19, 21 and 22 Dec; 14, 15 and 20 Dec were heard and stayed normal), with Vbus down to about 8.0 V (7.57 V on 17 Dec). Most runs start between 16:20 and 16:50 UTC, two at 17:20 and 17:40; on 16, 18 and 19 Dec the frames earlier the same day are normal, so it is not a fixed clock time. Both sides of the Friday 23:40 UTC reboot show it, so it is not tied to the reboot. A 26-byte frame stream (first bytes `00027e0714`, 170 to 230 frames) appears on some of these days (16, 17 and 21 Dec) but also on days with normal current (5 to 10 Dec) and is absent on other high days (12, 18, 19 and 22 Dec), so it is not the cause. The cause is unknown; H's telemetry from other stations and the content of the 26-byte frames are the next things to compare.

**TinyGS survey entries matched to satellites (30 Dec).** Scott (K4KDR) and Ben (PE2BZ) first heard many of these signals and filed them on TinyGS as survey entries (`Surve-<date>-<callsign>`, `SURV-nnn`), placeholders for frames with no name. Matched by channel against what we have identified (channel matches, not Doppler fits; Scott's frames would confirm each). A survey entry dated before a launch cannot be that launch's satellite.

```
Survey entry (Joplin / TinyGS)                    MHz      Satellite                               Strength
SURV-251c = Surve-260827-K4KDR                    435.25   Polytech Universe-4 (61747, byte 38)    confirmed (SURV-251c packet of 21 Feb 2025 starts 38)
Surve-251228-K4KDR = Surve-251228C-K4KDR          436.08   2025-313AF Vladivostok-2 (67277)        likely (DB 436.075)
Surve-251228B-K4KDR                               436.175  not AD: power-on 16:56 UTC (15:56 if viewed in Bristol)  open (68-byte beacon; AD powered on 16:19)
Surve-251230-K4KDR                                436.995  2025-313V (67267, byte 47)              confirmed (packet of 2 Jan 2026 starts 47)
Surve-250803-K4KDR (SF9, 250 kHz)                 437.36   AstroLine-3 second TX (64886)           not heard by us (no SF9 frames at all near 437.36 MHz in the Texas log, 31 Dec 2026); first TX: 435.865 MHz, SF8, 125 kHz, packet of 14 Nov 2025
SURV-251b = Surve-260213                          436.35   2026-257D Germes 4 (101391)             confirmed (packets start 4d, TinyGS 30 Dec)
Surve-260422-PE2BZ                                430.91   COSMOS 2606 (67680)                     confirmed (PE2BZ fit; packets start 11)
Surv_CSTP_261114_A                                436.905  2026-257F (101393)                      strong (boots Sat 02:19, F's slot, fitted 18 of 19 passes)
Surv_CSTP_261114_C                                435.05   2025-313AF Vladivostok-2 (67277)        confirmed (power-on 28 Dec 2025 16:16:20 = the 435.05 beacon note's 16:16:27; boot Sun 27 Dec 16:31 fits 67277 at 8 Hz)
Surv_CSTP_261114_D                                435.14   2025-313AE VM-3.1 (67276)               likely (the 435.14 beacon fits 67276 on 3 passes, 111x; its Dec 27 boot is not in our log)
Surveillance-400                                  400.239  Tianqi constellation range              likely
Surve-260325-PE2BZ                                435.84   2025-313AD SM-3.1 first TX (67275)      confirmed (packets start 40; TinyGS tracks it as 67277)
SURV-251 (SF8 CR5, 62.5 kHz)                      437.4    none                                    open
Surv_CSTP_261114_B                                437.20   perhaps one of 2026-257 K to N (101397-101400)   open
Surve-260425-K4KDR                                430.63   COSMOS 2608 (67682, 2026-023J)          confirmed (packets start 0f; PE0SAT 430.632)
Surve-260423-K4KDR                                430.75   COSMOS 2605 (67679, 2026-023F)          confirmed (packets start 10; PE0SAT 430.772; TinyGS tracks it as 67680)
Surve-260427-K4KDR                                431.05   COSMOS 2607 (67681, 2026-023H)          confirmed (packets start 12; PE0SAT 431.052)
```

Where "confirmed" is given, the first byte of the packets on the entry's TinyGS page (app.tinygs.com/satellite/<name>, public, shows the raw hex; read 30-31 Dec) was matched to our table. The NORAD number and TLE on a TinyGS entry page is only the orbit TinyGS uses for Doppler tracking (all of 2025-313 share one plane), not an identification: it is 67277 on the 435.84 entry whose packets are AD's, 67282 on the 436.35 entry whose packets are 257D's, and 67680 on the 430.75 entry that is 67679. Retired entries show no packets. The Surv_CSTP_261114 entries are decoded beacons with no first byte; their uptime (packet time minus uptime = last boot) was matched to our boot groups with `tools/beaconfit.py`. C and D were taken for 2026-257 members because of the name's date (14 Nov); their power-on date and fits put them in 2025-313.

Duplicates: SURV-251c and Surve-260827 are one channel and one satellite; so are SURVE-251228 and Surve-251228C. `tools/joplin_alias.py` renames the Joplin survey notes to one common name.

**Which beacon belongs to which satellite (Texas, 21 Dec).** `tools/beaconfit.py` fits each beacon spacecraft (one boot-time group) against the orbits of its own launch, pass by pass, using only that spacecraft's frames. The result is a name for each beacon channel. Unlike the first-byte frames, beacons separate the members of a pair, because each beacon is fitted alone and fits its own satellite at 2 to 5 Hz.

```
2026-257 (launch 14 Nov)
beacon channel     reboots (UTC)     clock           satellite  wins    rms Hz (best)  margin
436.55 MHz         Fri 23:38-23:40   3 h behind UTC  H 101395   19/21   1-120          2x-33x
436.89-436.90      Sat 02:15-02:17   right (+-3 s)   F 101393   18/19   4-186          up to 87x

2025-155 (CSTP-4.x)
436.49-436.51      Sun ~20:46        3 h behind UTC  V 64895    4/5     4-27           24x
436.31-436.35      Sun 20:43-20:44   right           G 64882    4/6     2-36           47x, 2.6x
436.41-436.43      Tue 21:21         right           H 64883    3/4     2-36           27x, 2.2x
435.89-435.91      Tue 21:22-21:23   right           J 64884    4/6     3-25           2x-21x

2025-313 (launch 28 Dec 2025; Texas, 30 Dec, archive elements per pass)
436.90 MHz         Sun ~14:15        right           AL 67282   13 Dec to 20 Dec   4-145     5.8x-245x
435.05 MHz         Sun ~20:35        not set         AF 67277   6 to 13 Dec        11-139    3x-50x
435.41 MHz         Sun ~21:07        not set         AG 67278   6 to 13 Dec        8-415     8x-35x
435.14 MHz         Sun ~19:52        not set         AE 67276   6 to 13 Dec        5-340     5x-99x
436.17 MHz         Sun ~19:16        not set         AD 67275   13 to 20 Dec       2-246     9x-140x

2024-199 (launch 5 Nov 2024; Texas, 30 Dec, archive elements per pass)
437.48-437.49 MHz  Sun ~21:40 (08:41-08:44 power-on)  3 h behind UTC  CSTP-2.1 61777  22 to 28 Dec  3-17  4x-70x (nine passes, seven groups)
437.05 MHz         Sun ~14:31 (07:59-08:02 power-on)  3 h behind UTC  CSTP-2.2 61775  27 Dec; 14, 16 Dec at 436.22  4-8  109x; 4.0x; 3.3x (confirmed: three agreeing passes, a power-on of its own, and the SatNOGS DB lists 437.050 MHz; two passes were taken with the receiver shifted)
```

CSTP-2.1 therefore has two channels: its 130-byte frames (first byte `36`) on 436.904 MHz and its beacons on 437.485 MHz, which is where the SatNOGS DB lists it. CSTP-2.2's beacon is on 437.05 MHz (DB: 437.050); on 14 and 16 Dec the receiver was 0.82 MHz away, so it was heard at 436.22. The 2024-199 beacon groups near 436.65 MHz went to Polytech Universe-4 (61747, margins 1.7x to 4.5x, a lead only).

The earliest groups (29 Nov, 6 Dec on 436.90 MHz) fit poorly and are not used. An uptime of about 325 days on 18 Nov (clock right, 436.905 MHz) dates that beacon to the 2025-313 launch, and it is AL's.

Weaker, one pass each: 437.88 MHz went to D (130 Hz, 1.6x), and 437.57, 436.74 and 435.72 MHz went to H (1.4x to 1.8x). The channel 436.72 to 436.76 MHz carries at least two spacecraft and went to G, J and V on different passes with margins of 1.0x to 1.3x: it is not settled. A margin of `0.0x` means no second object of the launch was in the fit, so there was nothing to compare with. This names the beacons, not the first bytes: a first byte is tied to its beacon only when both are heard on one pass.

What would settle the rest: new first bytes or beacon channels, more strong passes, and the reboot batches ([reading the frames](example-collect.md)) (a beacon that reboots with a batch and has the batch's power-on time is a 2026-257 object, even
when its Doppler is too thin to name which). One more lesson: first byte `41` was first guessed as a 2026-257 object, then as another launch's, and each guess was **withdrawn** when the evidence changed (it is now 2025-313AG, see section 3).
Guesses are labelled `(guess)` in `known-sats.json` and are removed when contradicted.

---
← previous: [Chasing one object: 2026-257J](example-chase.md) · next: [Neighbours that fit alike](example-neighbours.md) →


## Identifying a CSTP beacon: the total-uptime counter

A 68-byte CSTP beacon carries, in little-endian: total uptime in seconds at byte 0x14 (it survives reboots), uptime since the last boot at 0x18, Vbus in mV at 0x1c and Ibus in mA at 0x1e. The packet time minus the total uptime is the spacecraft's power-on moment, a fixed fingerprint. Measured from the beacon CSVs in the Joplin notes (28 Dec 2025, UTC): 2025-313AL 16:00:55, AG 16:06:36, AF 16:16:27, AE 16:17:49, AD 16:19:39; TinyGS Surv_CSTP_261114_C 16:16:20 (= AF). The Surve-251228B packet (2 Jan 2026) gives 10:56:31 and the "Vladivostok-2" packet on 436.175 MHz (27 Mar 2026) gives 11:02:32: one spacecraft, none of the five above, so those two entries are open. The first byte and the sourceId do not separate spacecraft in a beacon (sourceId is 2 on every one).

Power-on table of the Texas log, 30 Dec 2026 (`python3 tools/poweron.py --log detections.jsonl --launch 2025-313`; UTC, 28 Dec 2025):

```
16:00:29  435.32  7 frames    not identified (beaconfit, one pass: best AL at 294 Hz, too loose to name)
16:00:54  436.90  139         AL
16:06:35  435.41  152 (+18)   AG
16:16:28  435.05  94          AF
16:17:54  435.14  193         AE (VM-3.1)
16:18:42  435.89  5 frames    not identified (one pass: best AL at 835 Hz, too loose to name)
16:19:39  436.17  278         AD (two channel buckets of one beacon)
```

AstroLine-3 (64886, 2025-155L), checked against TinyGS and the Texas log (31 Dec 2026). TinyGS lists it as supported under the same NORAD number. Its last packet on any station is 4 Dec 2026 18:09:29 UTC (page time 12:09 in Texas): LoRa 435.865 MHz, SF8, 125 kHz, CR 4/5, 212 bytes, header `03 00 00 10 CD`, 42,353 resets (u16 at byte 0x87), uptime 485 s (u32 at byte 0x8B), so it had restarted at about 18:01:24 UTC; nothing since. No Texas pass fell near that time (passes at 10:05, 11:37 and 21:56 UTC), so we could not have heard it. In 69 Texas passes above 10 degrees from 4 to 31 Dec (`tools/passlist.py`) the log holds no frame on 435.865 MHz or 437.36 MHz that fits it; the frames counted in those windows are CSTP 68-byte beacons (the 437.32 MHz beacon of CSTP-4.1 V, which flies with it) and Electra. Status: not confirmed by us, probably silent for everyone since 4 Dec.

One lead from the same search for 212-byte frames (any frequency, any CRC): 12 Dec 2026 22:21:47 UTC, 436.355 MHz, SF8, 125 kHz, CRC good, 212 bytes, header `02 00 00 10 CD`, reset counter 19,604, uptime 1,582 s (power-on 21:55:25 UTC). It has the same field layout as the AstroLine-3 packet, but AstroLine-3 was below the horizon then and its reset counter (42,353 on 4 Dec) rises with time, so the sender is another satellite of the same design. Above the horizon at Texas that minute: 2025-155N (64888, not named in our table), V, G, J, H, GEOSCAN 2 and IONOSFERA-M 4. The carrier is not known, so one frame cannot name it: 2025-155N fits if the carrier is near 436.364 MHz, V, G, J or H if it is near 436.348 MHz. A lead only; a second frame would settle it, and classify.py now flags SF8 / 125 kHz frames near 436.355 MHz.

The TinyGS screenshots show the viewer's local time, not UTC. It is not recorded whether they were taken in Texas (Chicago time) or Bristol (New York time, one hour ahead), so every power-on below is given for Texas and is one hour earlier if Bristol. For Texas: the 2 Jan 2026 packet (Surve-251228B, CST) powers on at 16:56:31 UTC and the 27 Mar 2026 packet (CDT) at 16:02:32 UTC. They are 54 minutes apart, so they are two spacecraft, and neither is AD (16:19:39). The 27 Mar one is near AL (16:00:55) but that is only a lead. How exact is a power-on? AL's beacon at 436.81 MHz (31 Dec 2026, 19 days of the Texas log, `payload[20:24]` as total uptime) gives a day-by-day median power-on between 15:59:42 and 16:01:28 on 28 Dec 2025, with no steady drift and 0 to 4 s of scatter within a pass (a few days up to 74 s), so a power-on identifies a spacecraft to about 1 minute, not to the second. Against that range the 27 Mar packet (16:02:32) is 64 s outside it and on another frequency (436.1747 MHz against 436.81), so it stays a lead (possibly AL's second transmitter, as AD has two). No beacon in the log has the 2 Jan packet's power-on (16:56:31, or 15:56:31 if Bristol's): that spacecraft has not been heard. The only beacon groups with a power-on between 14:55 and 17:10 UTC on 28 Dec 2025 are AL (436.81 MHz, 148 frames), AG (435.44 MHz, 176 frames) and AF, AE and AD (435.64 MHz, 573 frames together). Likewise the Polytech Universe-4 and Universe-5 beacons (page times 21:01 on 11 Nov and 07:39 on 12 Nov 2024, CST) power on at 04:59 and 04:43 UTC on 5 Nov 2024, after the launch and before CSTP-2.1 and CSTP-2.2; the 16-minute gap between the two is unchanged. The two unidentified groups are spacecraft of the 2025-313 launch (they power on in the same 16:00 to 16:19 window); more passes are needed to fit them.

SatNOGS DB (read 31 Dec 2026, `tools/satnogs_check.py`): 61775 CSTP-2.2 lists LoRa 437.050 MHz, which agrees with our beacon. 61745 Polytech Universe-5 lists LoRa 436.350 MHz (inactive) and 437.885 MHz (inactive). The 436.350 channel carries 2026-257D (first byte `4d`), so that DB transmitter is probably a mis-assignment; 437.885 is the channel of the Nov 2024 packet in the Joplin note. TinyGS has no entry for either satellite.

Polytech Universe-5 (61745), read from the Joplin note's TinyGS packet (12 Nov 2024, 437.885 MHz, 68-byte beacon): total uptime 636,989 s, so power-on about 4 Nov 2024 22:42 (the page time is the viewer's local time: add 6 hours (Texas) to get 04:43 UTC on 5 Nov 2024, or 5 hours (Bristol) for 03:43). The Polytech Universe-4 beacon (11 Nov 2024, 21:01; total uptime 597,749 s; first byte `38` on its 435.25 MHz frames) gives about 22:58. Two spacecraft with power-ons 16 minutes apart, hours before the CSTP-2.1 and CSTP-2.2 beacons (08:00 to 08:46 on 5 Nov), fit a sister pair deployed together. Together with the TinyGS name and the SatNOGS DB channel (437.885 MHz under 61745), Polytech Universe-5 at 437.885 MHz is likely. There are no elements for 61745, so there is no Doppler fit.

2024-199 beacons in the Texas log (`tools/poweron.py --launch 2024-199`, 31 Dec 2026). The 437.9915 MHz beacon (18 frames, power-on 5 Nov 2024 05:28:17) is 6.5 kHz from the second channel the SatNOGS DB lists for CSTP-2.11 (437.985 MHz), so it was thought likely to be CSTP-2.11 (61744); that is now ruled out (below). The 437.8804 MHz beacon (6 frames in two passes on 4 Dec 2026, Doppler centre about 437.887 MHz, power-on 5 Nov 2024 06:17:53) is on the 437.885 MHz channel the DB lists for Polytech Universe-5 (61745) as inactive: that transmitter is alive. Its power-on is 95 minutes from the Nov 2024 TinyGS packet read as Texas time (04:43), so the sister-pair argument above does not tie the two together; Searching the whole Texas log for any 68-byte beacon with a power-on between 03:20 and 05:10 UTC on 5 Nov 2024 (31 Dec 2026) finds none, so the Polytech Universe-5 of the Joplin packet has not been heard by us as a beacon, and the 437.8804 MHz beacon is another 2024-199 spacecraft that shares its channel (its power-on, 06:17:53, is 1.5 hours after Polytech Universe-5's). Polytech Universe-5 therefore rests on the Joplin note's TinyGS packet and the DB channel alone. The SatNOGS DB (31 Dec 2026) lists 61745 as re-entered on 7 Dec 2026, which is why there are no elements for it, and TinyGS's "active" is out of date. The 437.88 MHz frames fall in two groups by power-on (31 Dec, reset and frame counters read with `payload[12]` and bytes 10 and 11): group 1, a 2024-199 spacecraft with power-on 5 Nov 2024 about 06:18 (6 frames, 4 and 5 Dec; not Polytech Universe-5's 04:43), and group 2, with power-on 14 Nov 2026 02:16:30 (8 frames), the day 2026-257 launched, so a 2026-257 spacecraft. Its power-on is within 5 s of the 436.3188 MHz beacon (02:16:35, 6 frames), so the two are probably one satellite with two transmitters; which of D to J it is has not been fitted (the repo's lead was D). The other 2026-257 beacon groups in the log: F at 436.89 MHz (183 frames, 02:12:16) and H at 436.55 MHz (405 frames, 02:13:54).

CSTP-2.11 (61744), read from its TinyGS page (31 Dec 2026): packet of 29 Dec 16:29:10 (Texas time, 22:29:10 UTC), 437.9844 MHz, SF8, 62.5 kHz, 68 bytes, total uptime 67,798,511 s, so power-on 5 Nov 2024 05:33:59 UTC (04:33:59 if the page was Bristol's). The 437.9915 MHz beacon of our log has power-on 05:28:17, 5 minutes 42 seconds earlier, and a search of the whole log for any beacon with a power-on between 05:31 and 05:37 on that date finds none. All 18 frames of the 437.9915 MHz beacon (4 and 5 Dec) give power-on 05:28:12 to 05:28:21 with reset counter 2, the same reset counter as TinyGS's 29 Dec packet, so no reboot can explain the gap and the two are different spacecraft. So the CSTP-2.11 beacon has not been heard by us, and the 437.9915 MHz beacon is another 2024-199 spacecraft on the same channel. The scanner band now ends at 437.95 MHz, so this channel is no longer covered. TinyGS's page for CSTP-2.11 shows a template error instead of the decoded telemetry ("Cannot read properties of undefined (reading 'currentMa')").
