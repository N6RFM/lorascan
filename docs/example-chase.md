# Chasing one object: 2026-257J

[← worked example](example.md) · [lorascan README](../README.md)

Step 4 of the [worked example](example.md): the loop to use for an object you cannot yet name, followed through for 2026-257J.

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

The object behind J changed (a Starlink, then a Flock) while J stayed first, the other 2026-257 objects fit far worse (805 to 4,073 Hz), and the fitted pass peaks at the elevation the prediction gave. It is confirmed by repetition at two stations, not by a single fit. Texas added two clean passes later: 25 Dec 17:04 UTC (6 frames, J 8 Hz vs 188 Hz, 23x) and 26 Dec 16:46 UTC (9 frames, 62 degrees at the top, J 6 Hz vs 280 Hz, 47x), with the other 2026-257 objects 4,245 Hz or worse.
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

---
← previous: [Case files: signals fitted one first byte at a time](https://github.com/N6RFM/lora-sat-survey-435-438mhz/blob/main/docs/cases.md) · next: [Confidence, names and what is still open](https://github.com/N6RFM/lora-sat-survey-435-438mhz/blob/main/docs/results.md) →
