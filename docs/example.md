# Worked example: who are the unknown LoRa satellites of launch 2026-257?

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

A real case, as an illustration of how the tools fit together. On 14 Nov 2026 a Soyuz rideshare (international designator
**2026-257**) put 14 small objects (A to P) into one orbit. Several of them send LoRa in the 70 cm amateur band. Nobody published which
signal belongs to which object, and nobody expected the sponsor to. The goal is modest and well defined: **map each signal to a NORAD
catalogue number**, with a stated confidence. Names, missions and what the frames mean are out of reach unless the operator publishes them.

This page is a snapshot (12 Dec 2026) from two home stations, each with an Airspy R2 and an antenna rotor: **A in Bristol, Rhode Island** (it shares its radio and rotor with
[groundtrack](https://github.com/N6RFM/groundtrack)) and **B in Southlake, Texas** (behind a spyserver). They are **about 2,470 km (1,540 miles) apart**, far enough that a satellite is
usually over one of them at a time, so each station gives an independent look. Commands use made-up station values (40.0 N, 90.0 W, 200 m): put in your own.
The live status is kept outside this repository.

```mermaid
flowchart LR
    A[1 Collect: blind scan, log every burst] --> B[2 Read the frames: first byte, boot time]
    B --> C[3 Doppler-fit against the catalogue]
    C --> D{margin big and<br/>repeated on other passes?}
    D -- yes --> E[confirmed]
    D -- no --> F[4 Chase one object: predict its passes,<br/>point the antenna, fit each pass alone]
    F --> C
    E --> G[5 Say what is confirmed, probable, open]
```

## 1. Collect without knowing where to look

The scanner ran over 435 to 437 MHz and logged every LoRa detection, CRC good or bad, with the IQ snippet (`--save-iq`). Nothing was
tuned to a known channel. In a few days that gave SF8 / 62.5 kHz LoRa on about a dozen channels (435.05, 435.14, 435.41,
436.35, 436.55, 436.89, 436.99, 437.57, 437.88 MHz and others).

## 2. Read what the frames say

Two frame families turned up, and each says something different:

- **130-byte frames.** One layout shared by all transmitters, but the **first byte differs per satellite** (`4d`, `4c`, `4a`, `4b`, `49`, ...) with a
  small counter and a three-letter tag. `tools/firstbyte.py` lists which first bytes went with which Doppler fits. A first byte is a name
  only once a fit agrees; frames with a bad CRC are never named from their first byte (one flipped bit turns `3e` into `3f`).
- **68-byte beacons** carry the satellite's own clock, a frame number and its uptime. They carry **no satellite number**, but receive time minus
  uptime is the **boot time**, which stays fixed for one spacecraft until it reboots (`tools/boots.py`). Receive time minus *total* uptime is the
  **power-on time**, which names the launch: every 2026-257 beacon powers on within minutes of 14 Nov 02:15 UTC, other launches on other dates
  (give the dates in `launches.json`, see `launches.example.json`).

**The first byte looks like a unit number within a launch.** The first bytes named so far fall into runs, one run per launch:

| launch | first bytes and objects |
|---|---|
| 2026-257 | `49` G, `4a` H, `4b` J, `4c` E, `4d` D |
| 2025-313 | `40` AD, `41` AG, `43` AE, `42` AF, `45` Q, `46` AA, `47` V (`44` unnamed) |
| 2025-155 | `3c` to `3f`, CSTP-4.1 to 4.4 |
| 2024-199 | `36` CSTP-2.1, `38` Polytech Universe-4 (2024-199N), `3b` K (CSTP-2.11); `35` unnamed |

(The idea came from TA8WTF, a station operator in Turkey, comparing his own frames.) If it holds, an unnamed first byte inside a run belongs to that launch, which narrows the Doppler search; it is a pattern in the named bytes so far, not a rule, and a fit still decides. The edge of a run is where it goes wrong: `3b` sits right next to the 2025-155 bytes `3c` to `3f`, and was first guessed to belong to them, but the fit put it in 2024-199.

The 2026-257 beacons reboot in **two weekly batches**: one on **Saturday at about 02:15 UTC** and one on **Friday at about 23:39 UTC**, 2 h 36 min apart. Both repeated
over two weeks, so a boot time can be joined to the next week's, which is how a beacon is followed across reboots. The clock in a beacon is sometimes right and
sometimes three hours behind UTC or not set at all; that does not matter for the boot time. `tools/clockcheck.py` confirms a decode is real: the frame's own clock tracks the
receive time, whereas noise gives random values.

## 3. Doppler-fit each signal against the catalogue

Download elements for 2026-257 (OMM JSON, since the ids are above 99999) and run Identify. For a pass it fits the observed frequency against the predicted
curve of every object that was above the horizon, and ranks them by residual rms. **The margin matters more than the winner.**

**How the names work.** `2026-257` is the launch (the international designator: year 2026, 257th launch of the year). Every object released on it gets a letter, in the order the catalogue
listed them: A, B, C, ... (the sequence skips I and O, which is why J follows H), then AA, AB and so on. So "D", "J" or "257J" in this page and in the reports is shorthand for
**2026-257D**, **2026-257J**, and each letter is one catalogue number (NORAD id). The letter is the catalogue's and says nothing about which satellite it is physically; our
job is to match each radio signal to one letter. The ids mostly run in letter order, but not always, so read them from your element file. These are the ones that showed up in our fits:

| shorthand | full designator | NORAD id |
|---|---|---|
| A | 2026-257A | 101388 |
| B | 2026-257B | 101389 |
| C | 2026-257C | 101390 |
| D | 2026-257D | 101391 |
| E | 2026-257E | 101392 |
| F | 2026-257F | 101393 |
| G | 2026-257G | 101394 |
| H | 2026-257H | 101395 |
| J | 2026-257J | 101396 |
| K | 2026-257K | 101397 |
| L | 2026-257L | 101398 |
| M | 2026-257M | 101399 |
| N | 2026-257N | 101400 |
| P | 2026-257P | 101414 |

Every letter from A to N is simply one more than the one before; P is 101414, not 101401: the numbers are not strictly consecutive. Other launches use the same scheme:
**2025-313Q** is NORAD 67262, **2025-313AF** is 67277, **2025-313AA** is 67272, **2025-313AG** is 67278, **2025-313V** is 67267. The catalogue changes as objects are tracked, so check the letter against your own element file.

| object | NORAD | signal (SF8, 62.5 kHz) | channel, MHz | fit (best vs runner-up) |
|---|---|---|---|---|
| 2026-257D | 101391 | first byte `4d` | 436.350 | 4.6 Hz vs 121 Hz on the best of 4 passes |
| 2026-257E | 101392 | first byte `4c` | 435.143 | 3 Hz vs 123 Hz |
| 2026-257F | 101393 | beacon (68 bytes) | 436.89 | 40 vs 1877, 1.4 vs 40, 24 vs 172 Hz on three days |
| 2026-257H | 101395 | first byte `4a` | 435.417 | 1.3 Hz vs 253 Hz (G) |
| 2026-257J | 101396 | first byte `4b` | 435.053 | first of about 16,960 on two bursts on two days (95 Hz vs 186 Hz, then 122 Hz vs 169 Hz): **confirmed at two stations** (PE2BZ's fit: J 20 Hz, next 123 Hz), see section 4 |

The channel is the middle of the frequencies received; the Doppler shift moves it by about 7 kHz either way during a pass, so a receiver set to the channel with a bandwidth
of 62.5 kHz hears the whole pass. Objects released into one orbit are hard to separate. Short passes with few detections gave "close calls". The long passes at station B (several frames at
20 to 70 degrees) separated objects that station A's short passes could not. What helped:

- **Many detections in one high pass** (a fit of a few Hz separates objects minutes apart; `fit_group.py` ranks any chosen window of frames).
- **Rule-outs.** `tools/single.py` shows which objects a lone frame cannot be.
- **Independent confirmation.** A second station's fits agreeing with ours counts for more than a third pass of the same station: our two stations 2,470 km apart, or an outside operator's (here, a TinyGS operator's).
- **Honesty about failures.** Combining three days of passes with one shared carrier constant did not fit anything: the transmitter's
  carrier moves by kHz from day to day. That is a reason not to pool, not evidence against an identification.

### When two signals arrive together

Some channels carry frames at the same moments. "Together" does not mean "one satellite": what tells them apart is where each Doppler curve sits **in time**. Curves in the same place belong to the same object (or two objects almost on top of each other); curves shifted by minutes are separate satellites. Three cases from 12 Dec:

![Three ways two transmitters can be heard at the same time](img/transmitter-pairs.svg)

| signals | what the fits say | reading |
|---|---|---|
| first bytes `4d` (436.35) and `4c` (435.14) | D and E fit different objects, and E's curve is about 2 minutes ahead of D's; both send once a minute within a second of each other, with the counter byte in lockstep | two satellites, clocks in step |
| the 2025-313 beacon (435.41) and first byte `41` (436.55) | both fit 2025-313AG first: beacon 12 Hz vs 197 Hz, `41` 83 Hz vs 128 Hz; the two Doppler curves agree to under 1 kHz | one satellite with two transmitters (confirmed at both stations; tables below) |
| first bytes `45` (435.74) and `46` (436.82) | `46` fits 2025-313AA, 23 Hz vs 124 Hz; `45` fits 2025-313Q first on three passes (table below) | two satellites of one launch, about 24 s apart |

First byte `3b` (435.95 MHz) was fitted pass by pass too. 2024-199K (NORAD 61744, listed by TinyGS as CSTP-2.11) is first on all three passes that had enough frames, at 26 Hz (next 45 Hz), 11 Hz (next 340 Hz) and 489 Hz (next 1,233 Hz), with the fitted carrier at 435.9494, 435.9494 and 435.9489 MHz. The objects behind it are different each time (a Flock, then Starlinks). Confirmed by repetition.

First byte `38` (435.25 MHz) is Polytech Universe-4 (2024-199N, NORAD 61747). Four things agree. The Doppler fit: on 11 Dec, six frames, it was first at 29 Hz against 139 Hz (4.8x); a 14 Dec low pass with four frames left three objects tied within 5 Hz, which says nothing. The channel: SatNOGS lists a LoRa 62.5 kHz transmitter for it at 435.250 MHz. The name: TinyGS carries it as Polytech_Universe-4 with the same NORAD number. The unit-number run: `38` sits between `36` and `3b`, inside the 2024-199 group. A second pass has added the repeat: on 15 Dec (8 frames) Polytech Universe-4 was first again, at 167 Hz against 482 Hz for 2024-199AU (2.9x).

First byte `42` (436.07 MHz) was a prediction that the fit then tested: it sits inside the 2025-313 run, so a 2025-313 object should win. 2025-313AF (NORAD 67277) is first on 5 of the 6 passes that had enough frames, with the same fitted carrier (436.0752 or 436.0753 MHz) every time:

| pass | frames | first | next best | margin |
|---|---|---|---|---|
| 7 Dec 16:55 | 4 | **AF** 45 Hz | 2026-134G 75 Hz | 1.7x |
| 10 Dec 04:17 | 6 | **AF** 111 Hz | Starlink-3534 409 Hz | 3.7x |
| 10 Dec 17:23 | 5 | **AF** 12 Hz | Kowsar 1.5 57 Hz | 4.8x |
| 11 Dec 17:03 | 5 | **AF** 9 Hz | Starlink-35258 28 Hz | 3.1x |
| 12 Dec 03:36 | 4 | Yunhai-2 01A 18 Hz | Hulianwang Digui-88 21 Hz | AF not in the top three |
| 12 Dec 05:05 | 5 | **AF** 48 Hz | Starlink-33798 85 Hz | 1.8x |

The miss is a pass with two high-elevation satellites in view and only four frames, where several objects fit about equally. The runner-up changes on every pass while AF stays first, and the 2026-257 objects fit thousands of Hz worse. Confirmed by repetition.

First byte `45` was fitted pass by pass the same way (`tools/passfit.py --byte 45`, station B, UTC). 2025-313Q (NORAD 67262) is first on all three passes that had enough frames, while what follows it changes each time:

| pass | frames | first | next best | elevation of Q |
|---|---|---|---|---|
| 9 Dec 03:46 | 4 | **2025-313Q** 189 Hz | 2025-313AA 394 Hz | 8 to 16 degrees |
| 11 Dec 04:32 | 5 | **2025-313Q** 295 Hz | Global-34 417 Hz, Flock 4H-19 418 Hz (both below the horizon for part of the burst) | 12 to 67 degrees |
| 12 Dec 17:10 | 4 | **2025-313Q** 24 Hz | 2026-134F 31 Hz, 2026-195G 45 Hz | 15 to 69 degrees |

The fitted carrier is 435.7352 or 435.7353 MHz on all three, and the 2026-257 objects fit far worse. Confirmed by repetition: first on three separate passes. An amateur station's TinyGS log (TA8WTF) calls these frames ANSAT-1, a name the catalogue does not carry: 2025-313Q is listed without a name.

One fit is a lead, so the `41` frames were fitted pass by pass (`tools/passfit.py --byte 41`, station B, UTC). AG is first on 3 of 7 passes and in the top three on 6 of 7, while what beats it changes every time:

| pass | frames | first | 2025-313AG |
|---|---|---|---|
| 8 Dec 16:45 | 4 | **AG** 62 Hz | first (Starlink-5070 105 Hz) |
| 10 Dec 04:29 | 6 | Starlink-3673 434 Hz | not in top 3 (mixed frames, poor fit) |
| 10 Dec 17:36 | 5 | Starlink-32851 29 Hz | second, 37 Hz |
| 11 Dec 17:11 | 6 | Transporter-15 107 Hz | third, 115 Hz |
| 12 Dec 03:44 | 7 | Starlink-30827 106 Hz | second, 108 Hz |
| 12 Dec 05:16 | 6 | **AG** 102 Hz | first (Starlink-36131 131 Hz) |
| 12 Dec 16:47 | 9 | **AG** 105 Hz | first (281 Hz for the next) |

Chance winners wander; AG keeps coming back, on six separate passes over five days.

Station A (Bristol) fitted the same frames as a second, independent look (UTC):

| pass | frames | first | 2025-313AG |
|---|---|---|---|
| 10 Dec 15:56 | 4 | **AG** 25 Hz | first (Starlink-5074 83 Hz) |
| 11 Dec 02:34 | 4 | **AG** 36 Hz | first (Flock 4H-21 117 Hz) |
| 12 Dec 15:12 | 5 | Flock 4H-34 195 Hz | not in top 2 (loose fit) |

AG is first on 2 of 3 passes there, 3.3x ahead each time, with the fitted carrier at 436.5496 to 436.5499 MHz. Over both stations it is first on 5 of 10 passes. That is why it counts as confirmed at two stations.

Station A cannot add the same check for D (`4d`) or H (`4a`): its passes carry only 3 or 4 frames, and D's launch-mates B and C fit within 100 to 330 Hz of it, so four frames cannot tell them apart. Those two stay confirmed from station B alone.

The `41` result also corrects an earlier guess: its frames share the 436.55 MHz channel with the 2026-257 beacons, but they belong to a 2025-313 object. Cut each channel to the one pass first, because `fit_group.py --utc` matches the time of day on **every** day in the log, and then fit each side on its own:

```
python3 tools/slice.py detections.jsonl --mhz 436.538 436.562 --from 2026-12-12T16:47 --to 2026-12-12T16:56 > pass.jsonl
python3 fit_group.py --detections pass.jsonl --elements active.json --lat 40.0 --lon -90.0 --alt 200 --mhz 436.538 436.562 --utc 16:47:00 16:57:00
```

If the same object comes first on both channels with a clear margin, it is one satellite.

## 4. Chasing one object: 2026-257J

J's fit was the thinnest, so it got a closer look. This is the loop to use for any object you cannot yet name.

**Why one good fit is not enough.** On 12 Dec station B logged a burst of six CRC-ok `4b` frames over five minutes. Identify ranked J first of 16,963 catalogue objects, at 96 Hz.
The runner-up was a Starlink at 155 Hz, with four more Starlinks at up to 320 Hz. Starlink does not transmit at 435 MHz: those are chance fits, because a short, nearly straight
stretch of Doppler curve matches many objects in a dense shell. Compared only with J's own launch mates the margin looks large (829 Hz for H), but that is the wrong comparison.
A second burst, of four frames earlier the same day, was "won" by an object that the fit itself showed below the horizon for part of the burst (elevation -79 to 38 degrees): impossible, so a fit alone is a lead and not a name.

![The Doppler curve of the 12 Dec 05:46 burst](img/j-burst-doppler.svg)

**What would settle it:** the same object first on a *separate* pass, ideally on another day. Chance fits change from pass to pass; a real match repeats.

**It repeated.** On 13 Dec, 05:30 to 05:35 UTC, station B logged a second burst of six `4b` frames, on the pass that had been predicted for 05:28 at 55 degrees. `tools/passfit.py --byte 4b` ranked J first again:

| burst (UTC) | frames | J | best other object | margin | elevation during the burst |
|---|---|---|---|---|---|
| 12 Dec 05:46 to 05:51 | 6 | **first, 95 Hz** | Starlink-35558, 186 Hz | 2.0x | 6 to 30 degrees |
| 13 Dec 05:30 to 05:35 | 6 | **first, 122 Hz** | Flock 4G-6, 169 Hz | 1.4x | 13 to 55 degrees |

The object behind J changed (a Starlink, then a Flock) while J stayed first, the other 2026-257 objects fit far worse (805 to 4,073 Hz), and the fitted pass peaks at the elevation the prediction gave. It is confirmed by repetition at two stations, not by a single fit.
`tools/passfit.py` does that check: it splits the frames of one first byte into passes and fits each pass alone.

```
python3 tools/passfit.py --byte 4b --elements active.json --lat 40.0 --lon -90.0 --alt 200        # fit every pass with 4 or more frames
python3 tools/passfit.py --byte 4b --list                                                          # just list the passes
```

**Only one burst of J had five or more frames, so it has to be heard again.** Here is when station B heard `4b` over eight days:

![When station B heard 2026-257J](img/j-when-heard.svg)

J is heard on most days, in two time windows that are its two groups of daily passes, but never more than a few frames at a time and unpredictably. So the rest is patience, made efficient:

1. **Predict J's passes** for each station (the elements must be a day or two old):
   ```
   python3 passes.py --elements active.json --lat 40.0 --lon -90.0 --alt 200 --norad 101396 --hours 72 --min-el 20
   ```
2. **Put J on the Investigations page** (type `101396` and press Add, or from a shell: `curl -s -X POST localhost:8080/api/investigate/add -H 'Content-Type: application/json' -d '{"id":"101396","f_mhz":435.053}'`).
   Its passes are then planned: the scanner owns them unless one overlaps a groundtrack pass, and the page lists each overlap.
3. **Tick "Point the antenna rotor"** (or start with `--rotor`) so the antenna follows J instead of sitting at its park position. Remove the other objects from the list for the chase, so that
   no other pass takes the rotor.
4. **Check that the plan really ran.** `grep "rotor:" scan.err | grep 257J` shows "pointed at the rise of 2026-257J", then "tracking 2026-257J", before and during each pass. A pass without those lines was not followed.
5. **After each pass** run `tools/passfit.py` again. Closing J needs one more burst of five or more frames with J first. If a few high passes in J's busy window give nothing, say so: **probable**, with the frame list as the evidence. (Here the night pass of 13 Dec gave the second burst.)

A pass at station B on 12 Dec, planned and tracked at 53 degrees, gave no `4b` frame at all. A tracked pass is not a guaranteed pass: the object has to transmit.

## 5. State the confidence, and what is still open

| status | objects | basis |
|---|---|---|
| Confirmed | D, E, F, H | Doppler margin of several times, usually two or more passes or two stations; D, E and H are also fitted independently by PE2BZ (see below) |
| Confirmed at two stations | J | station B: first of about 16,960 on two bursts on two days, margins 2.0x and 1.4x over chance Starlink and Flock fits; PE2BZ's station: J at 20 Hz with 2026-257F second at 123 Hz |
| Confirmed, other launches | 2025-313AA (first byte `46`), 2025-313Q (first byte `45`) and 2025-313AF (first byte `42`), both by repetition, 2025-313AG (beacon at 435.41), 2024-199K (first byte `3b`, by repetition) | Doppler margin of 5x and 16x; first byte `41` is AG too: first on 5 of 10 passes over two stations (confirmed at both stations) |
| Likely | G | PE2BZ's refit of `49`, pass by pass with the elements nearest in time (10 Airspy frames, 22 Nov to 14 Dec; 36 TTGO frames on 436.990 MHz, 26 Nov to 2 Dec): G first on 14 of 18 passes and on 8 of 10 multi-frame passes; all six Airspy passes fit G at 11 to 59 Hz against 43 to 492 Hz for H; TTGO overall rms G 115 Hz, H 179 Hz, J 611 Hz. His table compares G, H and J; a check against 2025-313V, which shares this channel (436.995 MHz), is asked. Our two stations heard 4 frames on 4 and 5 Dec, then nothing on two tracked high passes (13 and 14 Dec) |
| Confirmed at two stations, other launch | 2025-155V (first byte `3c`, CSTP-4.1, NORAD 64895) | PE2BZ, pass by pass with the nearest-epoch elements: first on 14 of 19 passes with 2 or more frames (4.3 on 3, 4.2 and 4.4 on 1 each), decisive on his Airspy passes (21 Hz vs 1,429 Hz and 41 Hz vs 699 Hz for the next object); station B: first or second on 4 of 5 usable passes, 62x ahead of 2025-155G on 10 Dec (3 frames per pass, thin) |
| Likely, other launch | 2025-155H (first byte `3d`, CSTP-4.2, NORAD 64883) | PE2BZ's station: first on 8 of 16 passes, including all six passes from 9 Dec 12:59 to 11 Dec 06:05 UTC where the elements are under a day old (16 to 92 Hz vs 113 Hz or more); 4.4 first on 4, 4.3 on 3. The overall rms is close (4.2 at 380 Hz, 4.4 at 386 Hz) and the deciding passes are mostly single frames, so he rates it likely, and so do we. Station B: the best joint assignment puts H on `3d` on both passes (see below). More multi-frame passes on 435.50 MHz are wanted; station B gets only 1 to 3 frames per pass |
| Confirmed by repetition, other launch | 2025-155G (first byte `3e`, CSTP-4.3, NORAD 64882) | station B: first on both good passes (180 Hz vs 304 Hz on 14 Dec, 104 Hz vs 150 Hz on 15 Dec, 1.7x and 1.4x), and in every best joint assignment (see below) |
| Likely, other launch | 2025-155J (first byte `3f`, CSTP-4.4, NORAD 64884) | station B: first on 14 Dec (126 Hz vs 140 Hz), second on 15 Dec (81 Hz vs 72 Hz); the best joint assignment over both passes puts it on `3f`. Margins of 1.1x, so one more good pass is wanted |
| Confirmed, other launch | 2024-199N (first byte `38`, Polytech Universe-4, NORAD 61747) | Doppler fit first on two separate passes (29 Hz vs 139 Hz, 4.8x, on 11 Dec; 167 Hz vs 482 Hz, 2.9x, on 15 Dec); the 435.250 MHz channel and 62.5 kHz bandwidth match SatNOGS's listed transmitter; TinyGS carries it by name and NORAD number; sits in the `36` to `3b` run |
| Lead only | two 2026-257 beacons at 437.57 MHz (H or G) and 437.88 MHz (probably D) | one clean pass each, see below; the 436.55 beacons (68 bytes) fit J on one of three passes (2.8x), a thin lead |
| Unknown | A, B, C, K, L, M, N, P | no signal found yet |

### Names

Each object has a catalogue designation (launch plus letter) and NORAD number. A name appears only where an operator, TinyGS or KeepTrack lists one; a dash means nobody has given us one.

| launch | object | NORAD | first byte | name | status |
|---|---|---|---|---|---|
| 2026-257 | D | 101391 | `4d` | Germes 4 (KAIS) (b) | confirmed |
| 2026-257 | E | 101392 | `4c` | CSTP x.01 (b) | confirmed |
| 2026-257 | F | 101393 | beacon | CSTP x.02 (b) | confirmed |
| 2026-257 | G | 101394 | `49` | CSTP x.03 (b) | likely |
| 2026-257 | H | 101395 | `4a` | CSTP x.04 (b) | confirmed |
| 2026-257 | J | 101396 | `4b` | CSTP x.05 (b) | confirmed, two stations |
| 2025-313 | AA | 67272 | `46` | Grifon-2 | confirmed |
| 2025-313 | AF | 67277 | `42` | - | confirmed |
| 2025-313 | AG | 67278 | `41`, beacon | - | confirmed, two stations |
| 2025-313 | Q | 67262 | `45` | ANSAT-1 (a) | confirmed |
| 2025-313 | AD | 67275 | `40` | SM-3.1 | first byte only |
| 2025-313 | AE | 67276 | `43` | VM-3.1 | first byte only |
| 2025-155 | V | 64895 | `3c` | CSTP-4.1 | confirmed, two stations |
| 2025-155 | H | 64883 | `3d` | CSTP-4.2 | likely |
| 2025-155 | G | 64882 | `3e` | CSTP-4.3 | confirmed |
| 2025-155 | J | 64884 | `3f` | CSTP-4.4 | likely |
| 2024-199 | K | 61744 | `3b` | CSTP-2.11 | confirmed |
| 2024-199 | N | 61747 | `38` | Polytech Universe-4 | confirmed |

Names come from TinyGS, apart from (a), which TA8WTF gave and the catalogue does not carry, and (b), which PE2BZ found in KeepTrack: D is "Germes 4" (KAIS); E to K are "CSTP x.01" to "x.06" (STTS), apparently placeholders, here in letter order (K is not in the table) with the number x unknown. We have not checked them, and the 2025-155 launch shows that the numbering need not follow the letters. Names for CSTP-4.1 and 4.2 are also used by PE2BZ. "Confirmed" means first on repeated separate passes; "two stations" means a second, independent station agrees. "Likely" means the best fit leads (and the best joint assignment agrees, where we ran one), but the margins are too small or the passes too few to call it confirmed. "First byte only" means we have heard frames that start with that byte, but no Doppler fit has identified who sends them (each pass has 1 to 3 frames, too few to fit); the name comes from the unit-number run and the TinyGS list, and the row moves up once a pass with enough frames puts that object first.

**Beacon channels.** The 68-byte beacons have no first byte, so they are fitted by channel (`tools/passfit.py --mhz LO HI --min-frames 3`). Two 2026-257 beacons, heard only on 4 and 5 Dec, gave one usable pass each, so they stay leads:

| channel, MHz | clean pass (UTC) | frames | first | next best | reading |
|---|---|---|---|---|---|
| 437.57 | 4 Dec 05:07 to 05:10 | 3 | 2026-257H 133 Hz | 2026-257G 257 Hz (1.9x) | a 2026-257 object, H or G: siblings that three frames cannot separate |
| 437.88 | 4 Dec 05:15 to 05:19 | 5 | 2026-257D 68 Hz | 2026-257B 324 Hz, C 333 Hz (4.8x) | probably D, which would make it a second transmitter of D |
| 437.88 | 4 Dec 15:55 to 16:10 | 5 | no fit (every object over 1,200 Hz) | | unusable: 15 minutes of frames from a channel shared with another satellite |

Both are on channels that went quiet after 5 Dec, so there is no second pass to repeat the fit on yet. G's own channel went quiet the same way at our two stations. PE2BZ heard `49` on every day from 26 Nov to 2 Dec, including high midweek passes, and again on 9, 10, 11 and 14 Dec, so G does not transmit only after a reboot; why our two tracked passes heard nothing is open. Several other 2026-257 signals have not been heard by us since 5 Dec; whether they only transmit for a while after a reboot, or have stopped, is a guess that the log cannot settle.

What would settle the rest: new first bytes or beacon channels, more strong passes, and the reboot batches above (a beacon that reboots with a batch and has the batch's power-on time is a 2026-257 object, even
when its Doppler is too thin to name which). One more lesson: first byte `41` was first guessed as a 2026-257 object, then as another launch's, and each guess was **withdrawn** when the evidence changed (it is now 2025-313AG, see section 3).
Guesses are labelled `(guess)` in `known-sats.json` and are removed when contradicted.

### Neighbours that fit alike: the joint assignment

Satellites of one launch fly within a few hundred Hz of each other, so fitting one first byte at a time often cannot tell them apart. The four 2025-155 bytes show it. On 15 Dec 10:21 UTC (a pass of 86 degrees, 9 to 10 frames per byte) the single-byte fits put 2025-155G first for `3c`, H for `3d`, G for `3e` and V for `3f`: G twice, because each byte was fitted alone.

But the first bytes are different satellites, so each object can match only one byte. `tools/assign.py` fits all the bytes of a pass, then adds up the rms of every one-to-one assignment and prints the lowest totals:

```
python3 tools/assign.py --bytes 3c 3d 3e 3f --norad 64895 64883 64882 64884 --elements active.json --lat 40.0 --lon -90.0 --alt 200
```

The bytes and the objects are in the same order, so the first object is the one expected for the first byte. Station B, rms in Hz, lower is better:

| pass | best assignment | total | expected assignment (`3c` V, `3d` H, `3e` G, `3f` J) |
|---|---|---|---|
| 14 Dec 21:21 UTC (37 degrees) | the expected one | 565 | first, next best 691 |
| 15 Dec 10:21 UTC (86 degrees) | `3c` J and `3f` V swapped | 422 | second, 425 (V and J cannot be told apart) |
| both added | the expected one | 990 | first, next best 1,231 |

`3d` is H and `3e` is G on both passes. `3c` is V and `3f` is J on the first, and tied on the second; the sum favors them. Elements matter: use the set nearest the pass (see "Use the elements nearest in time" below).

### Other stations' data

Two of the stations that matter here are not ours, and their data counts the same as ours. A fit from another station is an independent look from another place, which is the strongest check there is.

| who | what | where it is used |
|---|---|---|
| PE2BZ (Ben) | a table of which first byte belongs to which 2026-257 object, built from his own TinyGS logs and fits; fits of D, E, H and J (J 20 Hz vs 123 Hz for F; E 17 Hz on 17 frames; H 17 to 18 Hz); a fit of G (see the Names table); pass-by-pass fits of `3c` (435.334 MHz) and `3d` (435.500 MHz) against the four CSTP-4 objects, each pass with the elements nearest in time, from TinyGS and his own Airspy scan; the ID fields of the status frames (`3c` carries `01 50 32 32`, "P22"; `3d` carries `02 51 33 32`, "Q32"); a note that SatNOGS's CSTP-4.1 signal at 436.725 MHz is probably CSTP-4.4's 436.723 MHz | KeepTrack's names for 2026-257 (D is "Germes 4" from KAIS; E, F, G, H, J and K are placeholders "CSTP x.01" to "x.06" from STTS); the first-byte names in `known-sats.json`, the J row above, the 2025-155 rows above |
| TA8WTF | the first-byte-as-unit-number idea; first bytes `4b`, `4c`, `4d` and `45` from his own frames; the name ANSAT-1 for first byte `45` | the first-byte table in section 2 |

**Use the elements nearest in time.** At about 500 km, drag makes old elements useless for telling apart four satellites of one launch. PE2BZ first got CSTP-4.3 and 4.4 for `3d` with one 13 Dec element set applied to passes back to November; with the element set nearest each pass, CSTP-4.2 comes first on every pass whose elements are under a day old. With one elements file for all passes, `passfit.py` can only separate close neighbours on recent passes. So the Update elements button now keeps a dated copy of every merged set (`elements-archive/`, the newest 60), `python3 tools/epochs.py add FILE --when 2026-12-11T21:05:00Z` adds one by hand (a CelesTrak download too), and `--elements-dir elements-archive` on `tools/passfit.py` and `tools/assign.py` fits each pass with the set nearest in time, before or after it, and prints which one. Sets from before the archive started are not there, so earlier passes keep the single file; add what you have kept.

**Byte 12 is not a unit number.** PE2BZ noticed that byte 12 of the status frames reads `01` for `3c` and `02` for `3d`, which matches CSTP-4.1 and 4.2, and rightly called it a pointer, not proof. Our Texas log (CRC-good 130-byte frames, bytes 12 to 15) shows why it cannot be more: `3d`, `3e` and `3f` all read `02 51 33`, so it does not separate them; 2026-257 D, E and H (`4d`, `4c`, `4a`) all read `0e 51 35`, and J and G (`4b`, `49`) both read `10 47 39`. The field is a frame-type tag and a counter shared inside a group, not a satellite number. It does not help to confirm `3e` or `3f`.

A note for anyone reading TinyGS exports: the "frequency error" column is the set frequency minus the received one, and the 9-byte "Error_CRC" packets are TinyGS placeholders, not frames.

## 6. What to do with the result

Frames of a positively identified satellite can be uploaded to the SatNOGS DB (`docs/satnogs.md`); provisional names from `known-sats.json` are never uploaded.
