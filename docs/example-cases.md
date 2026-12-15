# Case files: signals fitted one first byte at a time

[← worked example](example.md) · [lorascan README](../README.md)

Step 3 continued: the signals of launches 2026-257, 2025-313, 2025-155 and 2024-199 that were fitted pass by pass, with the numbers. The method is in [Doppler-fitting](example-fit.md); the verdicts are collected in [the results](example-results.md).

## When two signals arrive together

Some channels carry frames at the same moments. "Together" does not mean "one satellite": what tells them apart is where each Doppler curve sits **in time**. Curves in the same place belong to the same object (or two objects almost on top of each other); curves shifted by minutes are separate satellites. Three cases from 12 Dec:

![Three ways two transmitters can be heard at the same time](img/transmitter-pairs.svg)

| signals | what the fits say | reading |
|---|---|---|
| first bytes `4d` (436.35) and `4c` (435.14) | D and E fit different objects, and E's curve is about 2 minutes ahead of D's; both send once a minute within a second of each other, with the counter byte in lockstep | two satellites, clocks in step |
| the 2025-313 beacon (435.41) and first byte `41` (436.55) | both fit 2025-313AG first: beacon 12 Hz vs 197 Hz, `41` 83 Hz vs 128 Hz; the two Doppler curves agree to under 1 kHz | one satellite with two transmitters (confirmed at both stations; tables below) |
| first bytes `45` (435.74) and `46` (436.82) | `46` fits 2025-313AA, 23 Hz vs 124 Hz; `45` fits 2025-313Q first on three passes (table below) | two satellites of one launch, about 24 s apart |

## First byte `3b`: 2024-199K

First byte `3b` (435.95 MHz) was fitted pass by pass too. 2024-199K (NORAD 61744, listed by TinyGS as CSTP-2.11) is first on all three passes that had enough frames, at 26 Hz (next 45 Hz), 11 Hz (next 340 Hz) and 489 Hz (next 1,233 Hz), with the fitted carrier at 435.9494, 435.9494 and 435.9489 MHz. The objects behind it are different each time (a Flock, then Starlinks). Confirmed by repetition.

## First byte `38`: Polytech Universe-4

First byte `38` (435.25 MHz) is Polytech Universe-4 (2024-199N, NORAD 61747). Four things agree. The Doppler fit: on 11 Dec, six frames, it was first at 29 Hz against 139 Hz (4.8x); a 14 Dec low pass with four frames left three objects tied within 5 Hz, which says nothing. The channel: SatNOGS lists a LoRa 62.5 kHz transmitter for it at 435.250 MHz. The name: TinyGS carries it as Polytech_Universe-4 with the same NORAD number. The unit-number run: `38` sits between `36` and `3b`, inside the 2024-199 group. A second pass has added the repeat: on 15 Dec (8 frames) Polytech Universe-4 was first again, at 167 Hz against 482 Hz for 2024-199AU (2.9x).

## First byte `42`: 2025-313AF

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

## First byte `45`: 2025-313Q

First byte `45` was fitted pass by pass the same way (`tools/passfit.py --byte 45`, station B, UTC). 2025-313Q (NORAD 67262) is first on all three passes that had enough frames, while what follows it changes each time:

| pass | frames | first | next best | elevation of Q |
|---|---|---|---|---|
| 9 Dec 03:46 | 4 | **2025-313Q** 189 Hz | 2025-313AA 394 Hz | 8 to 16 degrees |
| 11 Dec 04:32 | 5 | **2025-313Q** 295 Hz | Global-34 417 Hz, Flock 4H-19 418 Hz (both below the horizon for part of the burst) | 12 to 67 degrees |
| 12 Dec 17:10 | 4 | **2025-313Q** 24 Hz | 2026-134F 31 Hz, 2026-195G 45 Hz | 15 to 69 degrees |

The fitted carrier is 435.7352 or 435.7353 MHz on all three, and the 2026-257 objects fit far worse. Confirmed by repetition: first on three separate passes. An amateur station's TinyGS log (TA8WTF) calls these frames ANSAT-1, a name the catalogue does not carry: 2025-313Q is listed without a name.

## First byte `41` and the 436.55 MHz beacon: 2025-313AG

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

---
← previous: [Doppler-fitting against the catalogue](example-fit.md) · next: [Chasing one object: 2026-257J](example-chase.md) →
