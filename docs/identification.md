# After a pass: reports and identification

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

1. Click **Report + identify** and paste the result, or run the same thing offline. The report opens with a plain-language SUMMARY and tables of the satellites that are not named yet (130-byte family by first byte, CSTP beacon spacecraft by boot time and frame counter, other formats); on a log of several days every time carries its date.
2. **Orbital elements.** Download from CelesTrak, for example all active satellites as OMM JSON:

   ```bash
   curl -o active.json "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json"
   ```

   NORAD IDs above 99999 need OMM (`.json`/`.csv`), not TLE. Elements go stale within days: see [Keeping elements fresh](elements.md#keeping-elements-fresh).
3. **When can I see it?** `python3 passes.py --elements active.json --lat 40.0 --lon -90.0 --alt 200 --name PROVES --hours 24 --min-el 5`
   prints rise / peak / set times in local time with the maximum elevation. `--name ""` lists everything.
4. **Who was it?**

   ```bash
   LAT=40.0 LON=-90.0 ALT=200 tools/ident.sh active.json detections.jsonl      # compact output
   python3 identify.py --detections detections.jsonl --elements active.json --lat 40.0 --lon -90.0 --alt 200 --crc-only
   ```

   Useful flags: `--top N`, `--crc-only` (use only CRC-valid detections), `--merge` (test whether separate groups fit one orbit),
   `--min-el`. `identify.py` groups detections into passes (a detection joins a pass when the frequency step fits 300 Hz/s of Doppler drift plus 300 Hz, within 15 minutes and the same SF/bandwidth), discards catalog objects that were below the horizon at any
   detection time, fits `f(t) = A - (f/c) * range_rate(t)` with one free constant, and ranks by residual rms. Stray detections (a noise detection, or another transmitter in the same pass) are left out of that fit when at least 70% of the points still agree, so one bad frequency estimate cannot hide the right satellite; a wrong candidate keeps all its points. `known-sats.json` (next to `identify.py`, edit freely) lists satellites known for a channel and optionally a frame layout: `mhz`, `tol_khz` (default 12), `prefix` (hex the frames start with), `norad` (list) and a `note`. A pass on that channel keeps those satellites among its candidates, and is named "resolved from close calls" when one fits within 300 Hz, or "one of A / B" when several do. The names are provisional and never uploaded to SatNOGS. An entry with a `prefix` wins over a channel-only one. `len` (frame length in bytes) and `prefix` can be used without `mhz`: the entry then applies on any channel, which is how the first byte of the 130-byte frames (one value per satellite so far, see `tools/firstbyte.py`) names a pass. A layout entry wins over a channel-only one. `--known FILE` reads another list. The scanner page's "Who (hint)" column uses the same first-byte entries for 130-byte frames (a `?` after the name marks a guess); it is a hint, and the real status comes from Identify. It prints
   the margin to the runner-up: **with only 1-3 detections, or satellites on near-identical orbits, the ranking means
   nothing.** The satellite's own frame counter and uptime are better for telling individual spacecraft apart.
5. **Are the decodes real?** `python3 tools/clockcheck.py detections.jsonl` compares each frame's own clock with the
   time it was received. Real CSTP frames land within a few seconds (a steady offset per satellite; a few satellites
   have clocks that are hours off, but steadily). Noise gives random values.

## PROVES satellites

PROVES frames are 252 bytes, LoRa SF8, 125 kHz, near 437.4 MHz. The first six bytes carry the spacecraft ID, and
`classify.py` labels them (shown in the "Who" column and the report):

| First 6 bytes | Spacecraft |
|---|---|
| `00 00 00 00 00 12` | Alcyone |
| `00 00 00 00 00 22` | Atlas |
| `00 00 00 00 00 32` | Electra |
| `00 00 00 00 00 42` | Taygeta |
| `00 00 00 00 00 52` | Maia |

The high nibble of byte 5 is the spacecraft ID (SCID 1-5), so **each PROVES satellite is identified by one valid frame**, unlike the short tags in the CSTP-family frames, which are not IDs. An unlisted SCID is shown as `SCID<n>?`. The packet ID is the reliable identifier; public catalogues disagree about which NORAD number is which. The PROVES
125 kHz decode path was confirmed on a real Electra pass on 2026-12-04 (one CRC-valid 252-byte frame).

**Frames whose CRC failed.** Several detections in a PROVES pass usually fail their CRC even when the ESP32 board decoded
them. lorascan gives each one the best ID it can, and says how it got it (report section "PROVES PASSES", and the live
"Who" column):

| Label | Meaning | How far to trust it |
|---|---|---|
| `[frame]` | CRC-valid frame, ID read from its first six bytes | certain |
| `[header]` | CRC failed but `00 00 00 00 00 <id>2` is intact | very likely right (random errors almost never leave that pattern) |
| `[pass]` | no usable header; the same pass has exactly one ID | probably, but wrong if two PROVES satellites are in view together; the report says "several IDs" in that case |
| none | nothing to go on, or a damaged header | not assigned |

A damaged header is deliberately *not* used: the IDs are one bit apart in places (Alcyone `0x12` and Electra `0x32`, Atlas `0x22`
and Electra), so a single bit error silently turns one satellite into another. Passes are separated by gaps of more than
15 minutes.

## Stopping and not repeating work

The Identify panel has a **Stop** button while a run is going. Each pass is saved to `identify-fits.json` (next to the detection log) as soon as it is fitted. The next run reuses every pass whose detections have not changed and fits only new ones, so a stopped run resumes where it stopped. The SatNOGS and TinyGS checks are always redone. Tick "fit every pass again" (CLI `--refit`) to redo everything, for example after a big catalog change. Frames already sent to SatNOGS are never sent twice: the upload ledger handles that, independent of the fits.

## Looking back at one satellite

`tools/satinfo.py` reads the files Identify leaves next to `detections.jsonl` and prints what the log holds on the satellites you name (any part of the name, or a NORAD number):

```
.venv/bin/python tools/satinfo.py CSTP 61747            # passes, frequencies, frames sent / not sent
.venv/bin/python tools/satinfo.py CSTP --frames         # plus every decoded frame in hex
.venv/bin/python tools/satinfo.py CSTP --detections     # plus every detection of each pass, CRC bad too
.venv/bin/python tools/satinfo.py 61747 --fits          # plus unnamed passes where it was a candidate
.venv/bin/python tools/satinfo.py CSTP --csv > cstp.csv # satellite,UTC,MHz,SNR,hex per frame
```

It lists only what the last Identify run named, so run Identify first. Passes recorded before update73 lack the start/end/SF/BW columns until the next run.

The same views are in the web page: open `http://<host>:8080/review` (or the "Review & submit" link in the Identify panel). It lists the satellites named by the last run, shows a satellite's passes and frames when you click it, and lets you tick satellites and send only those to the SatNOGS DB. Frames sent earlier are never sent again.

## Open items

- **First byte of the 130-byte frames as a satellite number.** Confirmed by Doppler fit on thirteen satellites: `36` CSTP-2.1, `3c` CSTP-4.1, `3d` CSTP-4.2, `3e` CSTP-4.3, `3f` CSTP-4.4, `40` SM-3.1, `43` VM-3.1, `4d` 2026-257D, `4c` 2026-257E, `4a` 2026-257H, `4b` 2026-257J (and `46` 2025-313AA, whose passes Identify marks as not fitting the Grifon layout). Still guesses in `known-sats.json`, marked "(guess)": `41` (shown as 2026-257?, no NORAD id: its frames share the 436.55 channel with the 2026-257 beacon, so the earlier 2025-313AG guess was withdrawn) and `49` (2026-257G, only PE2BZ's TinyGS fits). The first-byte names for 2026-257 E, H, J follow PE2BZ's sender table and agree with the Texas fits. A guess is confirmed when a pass with the byte also fits that satellite's Doppler curve (`tools/firstbyte.py` lists the pairs after an Identify run); a wrong one is deleted. `3b`, `42`, `44` and `47` have no candidate yet. The CSTP-4.x numbering followed the names (4.1 to 4.4 = `3c` to `3f`), but CSTP-2.x and the 2025-313 satellites do not count that way, so the rest cannot be guessed from names alone.
- **436.995 MHz** shows first bytes `47` and `49` on the same channel as 2025-313V: two satellites, or the byte is not a satellite number there.
- **Surve-260827-K4KDR / 61747 at 437.786 MHz** looks like a wrong TinyGS mapping (that object is a Polytech Universe).

- **The CSTP telemetry beacon (`cstp-tlm`, header `00027ec03e`, 436.72-436.73 MHz) is shared by the CSTP-4.x satellites and
  carries no satellite number that we have found.**  Doppler fits put the 12-03, 12-04 and 12-05 10:35 passes on
  CSTP-4.4 (2025-155J, 64884) and the 12-05 21:09-21:13 pass on CSTP-4.3 (2025-155G, 64882).  Byte 8 is a shared clock
  byte, bytes 10-11 and 14-15 are counters that do not run on across passes, and the rest is clock and sensor values.
  Only the last 8 bytes differ a little by satellite (155J ends `...0200040000`/`...0800040000`, earlier 155G passes
  `...0305030000`/`...0905030000`), too thin to name from.  So there is no channel or first-byte entry for it in
  `known-sats.json`: it is named from the Doppler fit alone, and the live "Who (hint)" shows `cstp-tlm`.

## To investigate: 2025-313AA and 2025-313AG

Two objects from the 28 Dec 2025 Soyuz launch (2025-313) are fitted well by Doppler and have no formal name in any list.

| Object | NORAD | Channel | Frames | Fit | What the lists say |
|---|---|---|---|---|---|
| 2025-313AA | 67272 | 436.815 MHz SF8/62.5k | 130 B, first byte `46`, tag Q34 | two passes, 7 and 17 Hz, identified | TinyGS tracks 67272 as Grifon-2, but the frames do not start with the Grifon header (they start `4602800CFFFF0000`). No SatNOGS entry; KeepTrack's alternate name SITRO-AIS-59 is unverified. |
| 2025-313AG | 67278 | 435.416 MHz SF8/62.5k (CSTP beacon, power-on 2025-12-28) | beacon; first byte `41` frames are on 436.55 and are not this satellite | Texas, 3 passes on 6 to 8 Dec: 6.8 Hz vs 113 Hz best | Not in the TinyGS satellite list; SatNOGS lists other modes only. |

Is either a TinyGS "surveillance" entry?  Not settled.  Surveillance entries have no NORAD id and are matched here by channel
only (the `TinyGS surveillance` rows in `classify.py`, copied from app.tinygs.com/satellitesSurv on 2026-12-05, frequencies
are last-packet values so Doppler is in them).  None of them is within Doppler range of 436.815 MHz; the nearest to 436.55 is
`Surve-260605` at 436.520.  But the list is a snapshot and only some entries of the 28 Dec 2025 batch are in it
(`Surve-251228C-K4KDR` at 436.080), so look at the live page for `251228A`, `251228B` and later letters before ruling it out.

To do:
- Check app.tinygs.com/satellitesSurv for 2025-12-28 entries and their frequencies.
- Collect more passes of `46` and `41`; confirm `41` on a second pass.
- Decode what the frames carry (the tags Q34 and Q40 and the bytes after them) to see whether they name the operator.
- If still unnamed, propose names to SatNOGS DB (the Doppler fit, the frame layout and the pass times are the evidence).

Also on the list, from the 14 Nov 2026 launch (2026-257, Soyuz Rideshare 17, no database entry for any of its objects):

| Object | NORAD | Channels | Frames | Fit | What the lists say |
|---|---|---|---|---|---|
| 2026-257D | 101391 | 436.350 MHz SF8/62.5k; 437.89 MHz SF8/62.5k | 436.35: 130 B, first byte `4d`, tag Q50 (12-05 17:04, SNR -10.1 dB). 437.89: 68 B CSTP telemetry (12-05 04:58, SNR -5.8 dB) | 436.35: 7 Hz (2 frames, one pass). 437.89: 18 Hz (resolved from a close call, beat 2026-257B) and 60 Hz (probable) | SatNOGS lists a LoRa transmitter at 436.350 for it. 437.89 is shared with Polytech Universe-5 (61745, 296 Hz fit), so the Doppler curve alone does not separate them there. |

Three entries claim 436.350 MHz: SatNOGS has it for 2026-257D and for Polytech Universe-6 (temporary 98421), and TinyGS lists a
`Surve-260213` surveillance entry there.  2025-313AL (Polytech Universe-6, 67282) did not fit that pass, which supports 257D.
Treated as the same transmitter: the scanner's live hint for that channel reads "TinyGS Surve-260213 (= 2026-257D?)", the `?` because TinyGS's name has no NORAD number behind it. A pass on 12-09 03:43-03:47 UTC gave four frames a minute apart (three CRC ok, one CRC bad) with the `4d` first byte and tag Q50 throughout. A CRC-bad frame is deliberately not named from its first byte (one flipped bit turns `3e` into `3f`), so the hint for it comes from the channel.
Needs more passes on 436.35 and on 437.89 (the 437.89 telemetry has no satellite number, see above).

## BRK MW frames (143 bytes, `8e ff ff ff ff 0a 06 01`, SF10/250k)

Seen near 436.50 MHz (Norby-2, 57179, Doppler fit 2 to 6 Hz on two passes) and near 436.70 MHz (three single-detection passes, firmware strings `12_01` and `05a_01`, so probably more than one satellite). `identify.FORMATS` calls this layout "Grifon"; Norby-2 sends it too, so it is a shared layout, not one satellite's. To narrow a lone detection: `tools/single.py` (see CHANGELOG). Confirm on a pass with several detections.

## 2026-257D and 2026-257F: who are they?

Launch 2026-257 (Soyuz-2.1b/Fregat, 2026-11-14) carried KOEN, Kinosputnik, Kaisant cubesats and CSTP 5.1 to 5.6 (Gunter's Space Page), all released into one orbit (97.46 deg, 499 x 514 km), so Doppler alone gives close calls. Both send CSTP-style frames; 257F on 436.905 MHz (TinyGS `Surv_CSTP_261114_A`), 257D on 436.350, 437.887 and 437.118 MHz (first byte `4d`). Probably CSTP 5.x cubesats; which number is unknown. TinyGS's `Surv_CSTP_261114_x` names carry the launch date (26-11-14), and 257J (435.050) and 257E (435.140) match `_C` and `_D`. Texas fits now put 257F at 436.8933 MHz (three days) and 257J and 257E on those two channels, so the TinyGS letters line up; see [open-questions.md](open-questions.md) for the table.

Ways to go further:
- **Frame counters across channels.** 257D is on three channels. If the frame counter (`frame#`) and uptime continue from one channel to the next, it is one satellite with several transmitters; if they run separately, it is two satellites. `tools/satinfo.py 101391 --frames` lists the frames; compare `frame#`, `resets` and `up` by time.
- **Counters as a fingerprint.** `frame#`, `resets` and `up` are per satellite and only grow: they tie frames from different passes and channels to one physical satellite without any orbit fit.
- **Many frames from one high pass.** A pass above 50 deg with a fixed beam gives dozens of detections and a fit of a few Hz, which separates objects minutes apart in the same orbit. Plan it on the Passes page (257D 10:50 and 257F next passes).
- **Fit any set of frames by hand:** `python3 fit_group.py --detections FILE --elements active.json --lat .. --lon .. --alt .. --mhz LO HI --utc START END` ranks every object for the frames in that window and ranks the 2026-257 family separately. `--dt SECONDS` also tries an along-track time offset (old elements), one extra free parameter: believe it only when the offset is small and the same on every pass.
- **Single detections:** `tools/single.py` rules objects out for a lone frame.
- **Wait for a name:** `tools/watch257.py` (after an Identify run) shows when active.json, TinyGS or SatNOGS name them.
- **Ask:** the TinyGS and SatNOGS communities, with a fingerprint table (first byte, channel, counters, passes).

## Boot-time check (CSTP beacons)

The CSTP telemetry beacon (`00 02 7e c0 3e ...`) carries no satellite number, so Doppler is the only name for it, and satellites in one orbit (CSTP-4.x, the 2026-257 launch) fit equally well. Every frame carries the uptime, so boot time = time received - uptime is a fingerprint: it stays the same for one satellite until it reboots. `beacons.group` uses it with two more tests (a frame number that only grows, and the same channel within 50 kHz, because the boot estimate wanders by tens of seconds and satellites rebooted in one batch sit minutes apart). First results (2026-12-06): two satellites each at 437.16 MHz (named CSTP-4.3 twice) and 437.32 MHz (CSTP-4.1 twice; libre.space lists 437.326 as CSTP-4.4); at least six on 436.9 MHz; CSTP-2.x satellites reboot daily and drift about a minute a day. Satellites that reboot in one batch (minutes apart) are probably siblings: 2026-257F rebooted at 12-05 02:15 UTC together with another 436.9 satellite and a 437.887 beacon.
