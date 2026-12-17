# Neighbours that fit alike

[← worked example](example.md) · [lorascan README](../README.md)

Two methods for satellites of one launch that fit alike: fit all their first bytes together, one object to one byte, and fit each pass with the elements nearest in time.

## The joint assignment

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
| 15 Dec 22:25 UTC | the expected one | 334 | first, next best 362 |
| 16 Dec 09:52 UTC (elements 21 h old) | `3c` J and `3f` V swapped | 589 | fourth, 650 (the other three are 589, 637 and 648) |
| all four passes added | the expected one | 1,974 | first, next best 2,466 (1.25x) |

`3e` is G in the best assignment of every pass. `3d` is H on three of the four; on the fourth, the pass with the oldest elements, `3d` fits J (17 Hz) and V (39 Hz) better than H (216 Hz). `3c` is V and `3f` is J on two passes, tied on one and swapped on the last; the sum over the four favors them by 1.25x, which keeps `3d` and `3f` at Likely. Elements matter: use the set nearest the pass (see "Use the elements nearest in time" below).

**Leave out what is already settled.** `3c` is V (confirmed at two stations) and `3e` is G in every pass's best assignment, so what is left for `3d` and `3f` is H against J, which are 365 to 493 Hz apart on the passes ahead (`tools/separate.py` lists them). Assigning only `3d 3e 3f` to H, G and J (`--bytes 3d 3e 3f --norad 64883 64882 64884`) over the five passes with all three bytes puts the expected assignment first on each of the four latest passes and over the sum: 1,698 Hz against 2,436 Hz for the next (1.43x). On the two passes with the best elements `3d` fits H at 91 Hz (J 209 Hz) on 15 Dec 22:25 UTC and 121 Hz (J 320 Hz) on 16 Dec 21:55 UTC (33 h old); on 16 Dec 09:52 (21 h old) J fits better, as before. `3e` against `3f`, G against J, is the close pair (98 and 114 Hz on 16 Dec). `3d` and `3f` stay Likely: one pass had elements under 12 hours old.

**Two bytes of one launch: `36` and `38`.** `38` is N (Polytech Universe-4, confirmed). On its own track, `36` (16 Dec 15:25 UTC, 7 frames) fits the 2024-199 objects: N 58 Hz, AU 84 Hz, the best other object 420 Hz. Since N is `38`, `36` is another unit, and `tools/assign.py --bytes 36 38 --norad 61777 61747` puts AU on `36` and N on `38` on both passes that had four frames of each: 687 against 1,030 Hz (15 Dec 04:19 UTC, elements 9 h old) and 165 against 507 Hz (15 Dec 14:42 UTC, elements 1.4 h old, 3.1x); summed 852 against 1,537 Hz (1.8x). Likely. The first fit of the 16 Dec pass used every frame inside the window, a second transmitter's frames among them, and put Qianfan satellites first at 642 Hz; with `--byte` it fits as above.

## Use the elements nearest in time

At about 500 km, drag makes old elements useless for telling apart four satellites of one launch. PE2BZ first got CSTP-4.3 and 4.4 for `3d` with one 13 Dec element set applied to passes back to November; with the element set nearest each pass, CSTP-4.2 comes first on every pass whose elements are under a day old. With one elements file for all passes, `passfit.py` can only separate close neighbours on recent passes. So the Update elements button now keeps a dated copy of every merged set (`elements-archive/`, the newest 60), `python3 tools/epochs.py add FILE --when 2026-12-11T21:05:00Z` adds one by hand (a CelesTrak download too), and `--elements-dir elements-archive` on `tools/passfit.py` and `tools/assign.py` fits each pass with the set nearest in time, before or after it, and prints which one. Sets from before the archive started are not there, so earlier passes keep the single file; add what you have kept.

**Choosing the passes.** Neighbours that are tens of kilometres apart (the four 2025-155 objects are 24 to 93 km apart on 16 Dec, about 3 to 12 seconds of flight) give curves that differ by less than the along-track error of day-old elements. `tools/separate.py` predicts, for the passes of the next days, how far apart the Doppler curves of a target and its rivals are, so the recording time goes to the passes that can decide: `python3 tools/separate.py --norad 64883 64895 64882 64884 --all-pairs --elements active.json --lat 40.0 --lon -90.0 --alt 200 --mhz 435.5`. It also prints the age of the elements at each pass; refresh them within about 12 hours of a pass chosen this way. A rival that is below the horizon while the target is up cannot be heard, so it counts as separated. Two launches 12,000 km apart (2024-199 K and N) need none of this.

---
← previous: [Confidence, names and what is still open](example-results.md) · next: [Other stations' data](example-other-stations.md) →
