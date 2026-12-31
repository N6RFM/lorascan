# Changelog

## Unreleased
- tools/beaconfit.py `--mhz LO HI` fits only the spacecraft whose beacons sit in that channel range (a quick look at one channel instead of a full run).
- tools/joplin_alias.py also renames the Joplin notes Surve-260427-K4KDR, Surve-260425-K4KDR and Surve-260423-K4KDR to COSMOS 2607, 2608 and 2605 (identified by their packets).
- `tools/joplin_dupes.py --split TEXT --to NORAD [--apply]` moves a wrongly merged "Merged from" section out of the note it was put in, into the note for the right satellite (made if missing); originals saved to a backup file.
- TinyGS survey entries checked against their own packets (public pages at app.tinygs.com): Surve-260213 (436.35) is 2026-257D (first byte 4d), not Polytech Universe-5 (earlier lead withdrawn; the Joplin alias and hints are corrected); Surve-260325-PE2BZ (435.84) is 2025-313AD (byte 40; TinyGS tracks it with 67277); the COSMOS-2600-launch entries Surve-260425/260423/260422/260427 (430.63/.75/.91/431.05; bytes 0f/10/11/12) are COSMOS 2608/2605/2606/2607 (67682/67679/67680/67681), matching PE0SAT's channel list. `tools/joplin_dupes.py --show TEXT` prints what a note holds (size, "Merged from" headings, first lines); its tables carry the new aliases and designators.
- tools/joplin_dupes.py finds Joplin notes that are the same satellite under different names (NORAD number, designator, given name or TinyGS survey name in the title) and lists them in groups; `--merge all` (or `--merge 1,3`) appends the shorter notes to the one with the most text and moves them to Joplin's trash, with the original text saved to a backup file. The kept note is titled by the given name alone (Vladivostok-2; a satellite with no given name gets its designator); `--retitle --apply` renames notes that carry the longer title; `--ids --apply` (and every merge) puts `NORAD n, designator` on the first line of a satellite note that has neither, so a note titled by its given name still finds by number.
- tools/joplin_alias.py renames the Joplin survey notes that are the same satellite to one common name (`<satellite> (NORAD) = <survey names>, <MHz>`); shows the changes first, `--apply` does them. The TinyGS survey entries are matched to identified satellites by channel in docs/example-results.md (duplicates: SURV-251c = Surve-260827 = Polytech Universe-4; SURVE-251228 = Surve-251228C = AF; SURV-251b = Surve-260213), and the channel hints in classify.py carry the aliases.
- The 430.910 MHz channel hint is now COSMOS 2606 (NORAD 67680, 2026-023G), PE2BZ's Doppler fit (430.9104 MHz, 130-byte frames, 42 Hz over 5 passes); the TinyGS survey entry Surve-260422-PE2BZ is the same signal.
- 2024-199 beacons matched with tools/beaconfit.py: CSTP-2.1 (61777) is first on its 437.485 MHz beacon (nine passes, 4x to 70x), so it has two channels (frames on 436.904 MHz); CSTP-2.2 (61775) is likely on 437.05 MHz (109x on 27 Dec). tools/satnotes.py `--beacons cstp21,cstp22` makes their beacon notes (a power-on window separates them from other 2024-199 beacons on the same channel).
- `35` is likely Polytech Universe-3 (2023-091AB, NORAD 57191): all 26 frames screened with tools/screen.py, 0.6 kHz rms against 7 kHz for the rest; CSTP-1.1 (57202) fits as well but is registered on 436.075 MHz. 2023-091T and CSTP-2.2 are ruled out.
- tools/screen.py: screens every object in an elements file against all the frames of one transmitter heard only a frame or two per pass (too few for passfit): an object must have been above the horizon at every burst, and is ranked by how well one constant offset explains the measured frequencies.
- tools/satnotes.py: `--beacons al,af,ag,ae,ad` makes notes for the 68-byte beacons of the five 2025-313 satellites (frames, KISS file, IQ snippets, the fit), and with `--joplin-token` adds them to the satellite's note (found by its name, its designator such as `2025-313AF`, `NORAD 67282` or `67282`), or makes a new `... beacon` note.
- Docs: the five 2025-313 beacon channels are matched to their satellites by tools/beaconfit.py (Texas, 13 to 20 Dec passes): 436.90 MHz AL, 435.05 MHz AF, 435.41 MHz AG, 435.14 MHz AE, 436.17 MHz AD, each with margins of 3x to 245x.
- First byte `36` confirmed as 2024-199AU (CSTP-2.1): Texas 30 Dec 03:13 UTC, 4 frames at 7 to 13 degrees, 7 Hz vs 69 Hz (9.9x), after 4.2x on 29 Dec and 3.1x earlier.
- Docs: first byte `36` (2024-199AU, CSTP-2.1) is first again on a 6-frame Texas pass (29 Dec 15:52 UTC, 2 to 29 degrees): 68 Hz vs 284 Hz for Polytech Universe-4 (4.2x; `38` is Polytech Universe-4's own byte). Still Likely; a tighter fit would confirm it.
- First byte `48` confirmed as 2026-257F (Texas 29 Dec: 10 Hz vs 146 Hz, 14.6x; 28 Dec: 3 Hz vs 26 Hz, 8.7x).
- tools/satnotes.py: --append finds the note by scanning the notebook when search fails (titles with brackets); --append NOTE adds to an existing Joplin note; first byte 48 (257F, not confirmed) in the table; --joplin-token puts the notes straight into the Joplin notebook Satellite Decodes; note folders (note file named for the satellite, all files linked, frames as .csv so Joplin keeps them as attachments) (name or NORAD title, LoRa settings, hex dumps, KISS file, IQ snippets) for the satellites identified, ready to import into Joplin.

- Docs: first byte `44` is now confirmed as 2025-313AL: first of 17,001 objects on four Texas passes (23 Dec 7 Hz, 26 Dec 91 Hz, 27 Dec 2 Hz and 9 Hz), all on 437.485 MHz.
- Fix: when a groundtrack flowgraph left the spyserver radio on its own frequency and three retunes did not bring it back, the scanner gave up silently and recorded nothing until restarted (26 Dec: 3.5 hours). It now drops the connection and opens it again.
- `./lorascan.sh restart` now says what it is doing: what it stops, each start-up line as it appears, and a final check of the sample rate.
- New: `./lorascan.sh watch` restarts the scanner if it is gone or has received no samples for 5 minutes, and logs each restart in `watch.log`.
- New: a settings file. Put your station once in `station.json` (copy `station.example.json`); scan.py reads it by itself (or `--config FILE`), and anything on the command line overrides it. `./lorascan.sh start | stop | restart | status` replaces the long pkill/nohup commands.
- Docs: 2026-257J (`4b`) has two more clean Texas passes (25 Dec: 8 Hz vs 188 Hz, 23x; 26 Dec, 62 degree pass with the scanner holding the radio: 6 Hz vs 280 Hz, 47x). `docs/example-results.md`, `example-fit.md` and `example-chase.md` updated.
- Fix: the PROVES report called a corrupted Electra frame "Alcyone" (24 Dec 07:30 UTC: five bit errors in the first 13 bytes, the ID byte `32` read `12`, one bit off). A CRC-bad frame whose ID is one or two bits from an ID read from a valid frame in the same pass is now treated as a bit error (the frame takes the pass's ID, the live table says "ID bit error"); IDs further apart can still be a second satellite. Test added in `test/test_classify.py`. Alcyone has not been heard.

- `docs/example-results.md`: Texas fits of 23 to 24 Dec. First byte `47` is now confirmed as 2025-313V from our own data (V 10 Hz vs 230 Hz, 23x); first byte `44` fits 2025-313AL (7 Hz vs 121 Hz, 3 frames, one pass: Likely); the four 2025-155 bytes agree again (`3e` G is by elimination, today's pass could not split G and J). No shifted stretch since the restart.

## 0.9.1 (2026-12-24)

- Fix (issue #1, reported and diagnosed by nazarisb): the decoder no longer rejects every detection with "channel outside the slice" when the input rate equals the decoder rate (an RTL-SDR at 250 kS/s with a 125 kHz channel). With no decimation the spectral window was the whole spectrum, so any offset from the slice centre failed; `extract_channel` now mixes the channel to baseband, and refuses only a channel whose edges pass the edge of the sampled band. New `test/test_extract_channel.py`. nazarisb also contributed a real Tianqi IQ snippet (RTL-SDR, 250 kS/s, SNR -10 dB, 7 MB) and a test that decodes it to the expected payload with a valid CRC: `test/test_tianqi_rtlsdr.py`, data in `test/data/tianqi_rtlsdr/`.
- `docs/example-results.md`: first check of the receiver-shift explanation (23 Dec: no shifted stretch in six held passes after the restart; `44`, `47`, `48`, `49` heard at their own channels), AU's 437.485 MHz channel now covered (beacon #123 heard there), and the `49` paragraph points to the confirmation.
- `docs/example-results.md`: 2026-257 G (`49`) confirmed by the 23 Dec 05:37 UTC pass (G 6 Hz vs H 239 Hz, 40x, elements 0.6 h old); 2025-155 second look on 23 Dec 21:36 UTC: V, H and J each 19x to 46x, `3e` by elimination.
- `tools/shiftcheck.py` and `tools/homechan.py`: new `--show DATE` lists only the stretches or frames from that date on while each byte's usual channel still comes from the whole `--since` window (a short `--since` made the usual channel come from shifted frames and flagged normal ones).
- `docs/example-results.md`: table of channels per satellite from `tools/homechan.py`, shifted stretches left out.
- `tools/homechan.py`: lists each satellite's channels from the detection log (130-byte frames by first byte, beacons by channel), leaving out the stretches where every satellite was off its channel by the same amount; a byte with two channels outside those stretches is a real second channel.
- Two-slice setup for 435 to 437.7 MHz: use `--usable 1.7` (centres 435.85 and 436.85) so both ends of the band sit in the flat middle of each slice and not on the faded edge of the radio's filter (435.0 to 435.15 and 437.55 to 437.7 showed black with the default 2.0 MHz slices).
- Band map with two or more slices: each row paints only what the radio is watching at that moment; the rest of the row stays blank (no repeated old data, no faded slice edges)./
- Radio centre check (SpyServer source): the scanner reads the server's own ClientSync report (hardware centre, this client's centre, whether it controls the radio) after every tune. If the server says the stream is not at the centre we asked for (the hardware left tuned elsewhere by another program, e.g. a groundtrack flowgraph), `scan.err` says so and the scanner asks again, three tries 5 s apart. The heartbeat line gains `devc=` and `ctl=` once the server has answered a tune (the Airspy SpyServer on the Texas Orange Pi never does: its report stays at its resting 100 MHz, so there the check stays quiet and the heartbeat shows neither). Nothing is relabelled: the report is for finding out what the server really does. New `test/test_radiocheck.py`; the test server now sends ClientSync after each tune.
- `tools/shiftcheck.py`: lists the stretches where every satellite is heard off its usual channel by the same amount (the radio itself had moved), from the detection log, with a hand-set home channel for the first bytes mostly heard while shifted. Skips damaged lines.
- `tools/passhold.py`: for each groundtrack beam pass, when its flowgraph ran (from `pass_log.jsonl`) against when the scanner held the radio (the heartbeat log). Skips damaged lines.
- `tools/sunlit.py`: for an intermittent sender (2026-257G, first byte `49`), the share of each pass the satellite was in sunlight against whether the first byte was heard in it, from the `separate.py --all` pass list and the log.
- `docs/example-results.md`: new open item, 2026-257 H draws 1.5 to 2 A (normal 0.2 A) in runs of several minutes on 8 of 11 days from 11 Dec, mostly near 16:30 UTC, not tied to the Friday reboot; the 26-byte frame stream is not the cause.
- `docs/example-results.md`: 2025-155 `3c` V, `3d` H, `3e` G and `3f` J all separated on the 22 Dec 22:05 UTC Texas pass (elements 0.1 h old; margins 4.2x to 5.8x); `3d`, `3e` and `3f` move to Confirmed.
- `classify.py`: KOSAR 1.5 frames that start with the text `S01G01` (first seen 22 Dec 2026 on 436.10 MHz, same record stream as the `TINYGS` frames) are now counted as KOSAR 1.5 instead of an unnamed `hdr-5330` family.
- `tools/ibus.py`: lists the runs of CSTP telemetry frames with a high bus current (Ibus), with time, Vbus, reboot slot, runs by UTC hour and per-day counts, to see whether a high draw such as 2026-257 H's 1.5 to 1.9 A repeats at one hour.
- `tools/byteframes.py`: lists every CRC-ok 130-byte frame with one first byte (time, pass, hours after the Friday 23:40 UTC reboot window) and the per-day counts of first bytes 48 to 4d, to see when an intermittent sender such as `49` is heard.
- `docs/example-results.md`: 2026-257 `48` (F) moves to Confirmed (F about 20x ahead on three passes) and `49` (G) to Highly likely by elimination (`4a` to `4d` are H, J, E and D); a paragraph on when `49` is heard (6 passes, about 1 in 8, not sunlight, not the reboot window). 2025-155: `3d` is H by a clear margin on the 22 Dec pass; `3e` (G) drops from Confirmed to Likely because both `3e` and `3f` fit J and G/J are not separated.
- The detections timeline has a 48 h button. The 24 h and 48 h windows read the older detections back from the log (the live table keeps only the newest few hundred), refreshed every 5 minutes.
- `docs/example-results.md`: the beacon channel of 2026-257 F and H and of the four 2025-155 satellites, from `tools/beaconfit.py` (Texas, 21 Dec).
- `tools/beaconfit.py`: matches each CSTP beacon spacecraft (one boot-time group) to an object of its launch by a Doppler fit of only that spacecraft's frames, pass by pass; prints each spacecraft's boot time, channel, winning objects with rms and margin, and a MATCHES list. `test/test_beaconfit.py`.
- `tools/export_tle.py`: writes a three-line TLE file from the shared CelesTrak list for Gpredict (the 2026-257 and 2025-155 launches by default, or `--launch` and `--norad`), with Alpha-5 catalogue numbers above 99999 and a cron line; the old file stays when nothing is found. `test/test_export_tle.py`; `docs/elements.md` has the Gpredict steps. The README, cheatsheet and the cron bullet in `docs/elements.md` mention it; groundtrack's `docs/stations.md` links to it.
- `docs/example-results.md`: Texas fits of `48` (F first on three passes, 1.5x to 2.1x) and `49` (G first on three passes, 1.3x to 2.4x) after the 12 Dec reboot, kept as strong leads; the 20 Dec pass with F and G over Texas gave no `48` or `49` frame. The 2025-155 pairs (H and V, G and J) separate from each other on 20 Dec but not within a pair; the passes that can tell a pair apart are listed (23 to 25 Dec). Bristol's low frame count is explained by its receive chain, so a silent Bristol pass counts for nothing.
- `docs/example-fit.md`: a note on pairs of objects 8 km apart and `tools/separate.py --need`.

## 0.9.0 (2026-12-19)

- `shared_elements.py`: one CelesTrak Active download shared with groundtrack through `~/satelements/` (a file, a state file and a lock). Whichever program runs first downloads; the other reads the file. A refusal (24 h after a 403) holds both. Update elements and the 4-hourly cron go through it. `docs/elements.md` describes it, with links to groundtrack's matching guide; the README, `investigation.md` and `troubleshooting.md` point to it. The Element sources panel on the Passes page shows how old the shared file is and who fetched it.

## 0.8.6 (2026-12-19)

- `docs/example-results.md`: 2025-313AD (first byte `40`) moves from Likely to Confirmed on three Texas passes with elements under 6 h old (5.6x, 2.3x and 67x; a fourth pass 2.0x). Bristol's three frames of 18 Dec do not fit AD and are noted as unexplained.
- `docs/elements.md`: a cron line that presses the Update elements button every 4 hours (it keeps CelesTrak's limits and a dated copy of each set), so fits use elements close to every pass.
- `docs/example-results.md`: the names table has a TinyGS column and the 2026-257 rows are checked against the SatNOGS DB (only D is listed); a paragraph on what the reverse check shows.
- `tools/satnogs_check.py`: covers the 2026-257 launch as well (D, E, F, G, H, J) and prints, on each forward line, whether TinyGS lists the NORAD number and under what name (the TinyGS list holds names and catalogue numbers only).
- Docs: an operator column in the names table and a launches table (date, rocket, provider, main payload, sources, 17 Dec); Grifon-3 conflict between KeepTrack (AL) and the SatNOGS DB (AJ) marked open.
- Docs: the names table notes that its NORAD numbers were checked against the elements file on 16 Dec.
- Docs: a key under the names table says what agrees, other channel, not in DB and not checked mean.
- Docs: the names table in `example-results.md` has a SatNOGS DB column (agrees / other channel / not in DB, 16 Dec); `files.md` lists `tools/separate.py` and `tools/satnogs_check.py` and the `--byte`/`--len` options of `fit_group.py`; `satnogs.md` points to the check.
- `tools/satnogs_check.py`: the reverse check takes its own tolerance (`--tol-rev`, default 15 kHz, was 60), prints the distance in kHz, and lists a transmitter once however often the DB repeats it. Docs: the 16 Dec cross-check of our table against the SatNOGS DB (9 of 18 rows agree; AA, V and AE are absent; V, J, H and AU are listed on other frequencies; 435.840 MHz is under both AD and AF).
- New `tools/satnogs_check.py`: cross-checks our table of identifications for the 2024-199, 2025-155 and 2025-313 launches (2026-257 with `--launches`) against the SatNOGS DB, by NORAD number. Forward: what the DB holds for each of our objects (name, status, whether a LoRa transmitter is listed within 60 kHz of the channel we hear it on). Reverse: every LoRa transmitter the DB lists for the launches' NORAD numbers and which of our channels it sits on, so two objects swapped between the DB and us show as a mismatch (the case of a post that puts 2025-313AF at 435.840 MHz, which we fit as AD). Uses the same cached bulk download as the SatNOGS upload. `test/test_satnogs_check.py`.
- Docs: station B, 16 Dec. First byte `36` is probably 2024-199AU (Likely): on its own track N 58 Hz, AU 84 Hz, the best other object 420 Hz; `assign.py --bytes 36 38` puts AU on `36` and N on `38` on both passes with four frames of each (687 vs 1,030 Hz; 165 vs 507 Hz, 3.1x). `3d`/`3e`/`3f` assigned to H, G and J (V left out) over five passes: expected assignment first on each of the four latest and over the sum, 1,698 vs 2,436 Hz (1.43x); `3d` and `3f` stay Likely (one pass with elements under 12 h). The 436.73 beacon on 16 Dec 21:55: J 71, V 110, G 132, H 177 Hz, so the two passes disagree and it stays a lead. A new 26-byte frame at 436.55 MHz (177 frames in one pass, CSTP header start `00 02 7e`) fits 2026-257H at 84 Hz, G 144 Hz, J 581 Hz: a 2026-257 unit, a lean. Texas was down from about 18:44 CST to 18:53 CST on 16 Dec (both the computer and the Orange Pi SDR host stopped without a log entry): no recordings were due.
- `fit_group.py --byte XX --len N`, and `tools/passfit.py` / `tools/assign.py` now pass the first byte (and the frame length) on: a fit used every CRC-ok frame inside the pass's frequency window, so a second transmitter on the same frequencies (a beacon next to a 130-byte track, as for `36` on 16 Dec at Texas: 14 frames, two tracks) spoiled it. Only frames of the byte being fitted are used now. Earlier results on channels that held a single transmitter are unchanged; a pass whose window held two (for example `36`, and fits that used `--mhz` with `--len` unset) should be refitted. `test/test_fit_group_filter.py`.
- New `tools/separate.py`: lists the coming passes at your station where a target object's predicted Doppler differs from each rival's by at least `--need` Hz (default 150) once one constant is taken out, with the age of the elements at the pass; `--all-pairs` compares every pair (the four 2025-155 objects, 24 to 93 km apart on 16 Dec). For choosing the passes that can settle a Likely row. `test/test_separate.py`. Docs: cheatsheet and the neighbours page.
- Docs: first byte `43` (the 436.24 MHz channel) is 2025-313AE, confirmed at Texas: first on 4 of 5 fitted passes (53 Hz vs 79; 15 vs 124; 22 vs 87; 11 vs 459) and second on the fifth (304 vs 254), carrier steady at 436.2352-436.2353 MHz over nine days. First byte `40` (435.84 MHz) is probably 2025-313AD, likely: first on 10 Dec (53 Hz vs 184, 3.5x), second on 13 Dec behind FLOCK 4H-15 (765 vs 120 Hz), which fits both passes at the same carrier, so these two cannot be told apart; the third pass had old elements. The names SM-3.1 and VM-3.1 still come from TinyGS's channel labels, and the December Russian Space Web page agrees with them (its July page lists the same names after CSTP-4.2 to 4.4, which looks like the error). A post that puts 2025-313AF at 435.840 MHz does not match: that channel fits AD, and AF is `42` at 436.07 MHz.
- Docs: joint assignment of the four 2025-155 bytes over four Texas passes (adds 15 Dec 22:25 and 16 Dec 09:52 UTC): the expected assignment is first on three, fourth on the fourth (elements 21 h old), and first over the sum, 1,974 Hz against 2,466 Hz (1.25x). `3e` = G in every pass's best assignment; `3d` and `3f` stay Likely. The 68-byte beacon at 436.73 MHz on 16 Dec fits G first (64 Hz vs 186 Hz for J, 2.9x), a lean, not V as Bristol's lead had it. Two 2025-155 spacecraft (power-on 09:44 and 10:01) rebooted at about 21:22 UTC on 15 Dec, off the Sunday schedule.
- Docs: first byte `48` is probably 2026-257F (Texas, 15 Dec): first on both fitted passes, on two channels (436.65 MHz, 173 Hz vs 261 Hz; 435.90 MHz, 89 Hz vs 145 Hz), 8 frames each at low elevation. G fits far worse on the same frames (957 and 1,874 Hz), and the numbering runs 48 F, 49 G, 4a H, 4b J, 4c E, 4d D. Likely, margins 1.5x and 1.6x. First byte `47` on 435.42 MHz (6 frames) fits nothing (best 1,628 Hz): no information.
- Docs: 2025-313Q (`45`) rechecked on 15 Dec. Texas: first on 5 of 7 fitted passes, margins 3.4x (5 frames, 11 Dec) and 3.0x (7 frames, 15 Dec), carrier steady at 435.735 MHz over eight days; two passes tie and one is too low to tell. Bristol's first two frames (two passes, one free carrier) do not fit Q (4.8 kHz rms); a two-frame test, inconclusive. Status unchanged.
- `--min-el DEG` on `fit_group.py`, `tools/passfit.py` and `tools/assign.py`: leave out objects that were below DEG degrees at any frame (0 = visible only). The fitters used to rank every object in the file, so a pooled multi-pass fit could be won by an object that was below the horizon. Default unchanged. `test/test_fit_group_minel.py`.
- New `data/pe2bz/`: PE2BZ's own files, unchanged, the per-pass fit of first byte `49` (G) and his evidence document of 29 Nov 2026 (not under our licence), and a README listing where each of his posts is (the LibreSpace thread post numbers and his Google Doc); `test/test_pe2bz_data.py` checks the CSV. His evidence adds four rows to the Names table (2025-313V `47`, the 2025-313AE beacon, and AK and AJ in the 400 MHz band, all confirmed by his fits) and makes 2025-313Q confirmed at two stations.
- Docs: the worked example is split into seven pages under an index (`docs/example.md`): collecting and reading frames, Doppler-fitting, case files, chasing one object, results, neighbours (joint assignment, nearest elements) and other stations' data. Nothing removed; cross references and the link from the Investigations page updated.
- Nearest-epoch fitting: the Update elements button keeps a dated, gzipped copy of every merged set in `elements-archive/` (newest 60); new `tools/epochs.py` (`add`, `list`) archives a set by hand; `--elements-dir elements-archive` on `tools/passfit.py` and `tools/assign.py` fits each pass with the set nearest in time and prints which. `test/test_epochs.py`.
- Docs: KeepTrack's names (via PE2BZ) in the Names table: 2026-257D is Germes 4 (KAIS); E to J are "CSTP x.01" to "x.05" in letter order, marked as unchecked placeholders.
- Docs: PE2BZ's refit of `49` (G): first on 14 of 18 passes, all six Airspy passes at 11 to 59 Hz against 43 to 492 Hz for H, so 2026-257G moves from weak to likely, and `3d` (CSTP-4.2) from confirmed to likely, as he asked. He heard G on every day of the week, so G does not transmit only after a reboot. KeepTrack's names for 2026-257 are noted.
- New `tools/assign.py`: fits all the first bytes of a launch on every pass and picks the best one-to-one assignment of objects to bytes (each object can match only one byte), per pass and summed over passes. Tells launch-mates apart when single-byte fits flip. `test/test_assign.py`.
- Docs: 2025-155G (`3e`, CSTP-4.3) is confirmed by repetition (first on two passes, and in the best joint assignment); 2025-155J (`3f`, CSTP-4.4) is likely; the joint-assignment section; Polytech Universe-4 (`38`) is first again on 15 Dec (167 Hz vs 482 Hz), a repeat pass.
- Docs: the Names table says what "First byte only" means.
- Docs: byte 12 of the status frames is not a unit number. PE2BZ's `01`/`02` for `3c`/`3d` is real, but `3d`, `3e` and `3f` all read `02 51 33` in the Texas log, and D, E, H share `0e 51 35` and J, G share `10 47 39`; the paragraph now says so, and the `3d` status row no longer cites byte 12.
- Docs: first byte `38` is Polytech Universe-4 (2024-199N, NORAD 61747): confirmed on the Doppler fit plus the published 435.250 MHz LoRa 62.5 kHz transmitter (SatNOGS), the TinyGS listing and the unit-number run. Was "lead only".
- AUTHORS.md: Ben (PE2BZ) and TA8WTF are listed as contributors.
- Docs: a "Names" table in the worked example (designation, NORAD, first byte, name, who supplied the name, status). Names are only those an operator or TinyGS gives; none are guessed.
- Docs: confirmed identifications are stated plainly, without "thin margins" hedges (the numbers stay in the tables); J is confirmed at two stations. Leads and the weak G keep their qualifiers.
- Docs: 2025-155V (`3c`, CSTP-4.1) is confirmed at two stations (PE2BZ's pass-by-pass fits, first on 14 of 19 passes, plus Texas); `3d` is CSTP-4.2, likely (PE2BZ's station: first on 8 of 16 passes, mostly single frames, overall rms 380 Hz against 386 Hz for 4.4, as he rates it); `3e` and `3f` are first byte only. Adds the lesson that old elements cannot separate the four CSTP-4 objects, and PE2BZ's status-frame ID fields. known-sats.json notes for 3c to 3f corrected.
- Docs: credit and weight for other stations' data. PE2BZ's fits (D, E, H, J, the weak G, and 161 packets of first byte `3c`) and TA8WTF's first bytes and unit-number idea now appear by callsign in the worked example (new "Other stations' data" section and status rows) and in the README credits. J is "confirmed at two stations"; 2025-155V (`3c`) is "likely, two stations agree".

## 0.8.5 (2026-12-14)

- Docs: first byte `41` (2025-313AG) is confirmed at two stations: station A adds three passes (first on two, 3.3x ahead each); it cannot add to D or H (too few frames). The 436.55 beacons fitted with `--len 68` give J first on one of three passes, a thin lead.
- `tools/passfit.py --len BYTES` keeps only frames of one length, so the 68-byte beacons and the 130-byte frames that share a channel (436.55 carries both) can be fitted separately. Test extended.
- Docs: first byte `3b` is 2024-199K (first on three passes, 11 Hz vs 340 Hz at best); `38` is a lead for Polytech Universe-4; the first-byte runs table gains 2024-199 and says a run's edge can mislead (`3b` was first guessed to belong to 2025-155).

## 0.8.4 (2026-12-14)

- Docs: 2026-257G stays weak: tracked on two high passes (one at each station) it gave nothing, while H was heard on the same pass.
- Docs: the two unplaced 2026-257 beacons (437.57 and 437.88 MHz) are fitted with `passfit --mhz` and written up as leads (one clean pass each); M is added to the unknown list.
- `tools/passfit.py --mhz LO HI` fits the passes of a channel instead of a first byte, so 68-byte beacons can be fitted too (`--byte` narrows it; on a channel shared by several satellites the passes mix and the fit means little). Test extended.
- Docs: first byte `42` is 2025-313AF (first on 5 of 6 passes, with the per-pass table), so the 2025-313 run now has one unnamed byte (`44`); the letter table gains B 101389 and M 101399, and AF is 67277.
- Docs: first byte `45` is 2025-313Q (first on three passes, with the per-pass table); the first byte looks like a unit number within a launch (runs 49-4d, 40-47, 3c-3f); the letter-to-NORAD table gains A, C, L, N, P and says the numbers are not strictly consecutive (P is 101414).

## 0.8.3 (2026-12-13)

- Docs: the cheatsheet has a stand-alone "Stop the scanner" command.

## 0.8.2 (2026-12-12)

- Fix: the antenna rotor could be steered by two controllers at once. The scanner builds its radio and rotor controller at start-up, and a web page request arriving at the same moment could build a second one; both then ran for the life of the scanner, each with its own idea of which pass came next, so one parked the antenna while the other was tracking a satellite (every `rotor:` line in `scan.err` appeared twice). It is now built once, behind a lock. `test/test_investigations.py` asks for it from 16 threads at once. Restart the scanner after updating.
- Docs: the worked example says where the two stations are (Bristol, Rhode Island and Southlake, Texas, about 2,470 km apart) and why that makes them independent looks. Exact coordinates stay out of the repository.
- Docs: the worked example gains "When two signals arrive together" with a figure (`docs/img/transmitter-pairs.svg`): two satellites sending in step, one satellite with two transmitters, two neighbours.
- New `tools/passfit.py`: fits every pass of one first byte on its own, because one good Doppler fit is a lead and the same object first on separate passes is an identification (`--list` only lists the passes). `test/test_passfit.py`.
- Docs: the worked example now follows one object (2026-257J) through predicting its passes, the Investigations list, the rotor and the per-pass fit, with two figures from the real log (`docs/img`), the two weekly reboot batches and a channel column; Investigations gains "From a shell", the other-radio passes and what decides whether the rotor is on; `docs/files.md` lists the files it was missing; cheatsheet and troubleshooting have the chase commands.

- Docs: the worked example's first byte `41` is now 2025-313AG (a second transmitter besides its 435.41 MHz beacon), with the pass-by-pass table behind it.

- Docs: 2026-257J is now confirmed by repetition (first on two bursts on two days); the worked example gains the two-burst table and its confidence rows are updated.

- Docs: the worked example explains the letter shorthand (D, E, J ...): what 2026-257 means, how the letters run, and which NORAD id each letter maps to.

## 0.8.1 (2026-12-11)

- Passes page: a satellite that is already on the Investigations page shows "✓ investigating" (a link to that page) instead of "+investigate"; the labels taken from known-sats.json stop at the name and no longer carry the evidence in brackets.
- Fix: the "To investigate" list of the Passes page and the Pass times card on the scanner page were a fixed set of three objects, so satellites you added on the Investigations page never showed up there. Both now follow the Investigations page (the Passes page's Objects menu says "On the Investigations page"); with nothing on it they say so. The card's rows are no longer clipped. Names are chosen carefully: a real catalogue name wins, then a label specific to that one satellite in known-sats.json, then the name on the Investigations page. Placeholder names ("OBJECT D", a bare designator) never override a real name, and a channel shared by several satellites no longer labels any one of them.
- `test/test_passes.py` no longer depends on the time of day (its synthetic orbit follows the sidereal time).

## 0.8.0 (2026-12-11)

**Upgrading:** `known-sats.json` is no longer tracked by git. Your own list stays where it is if you copy it aside before pulling (`cp known-sats.json known-sats.keep`) and put it back if git removed it; without one, `known-sats.example.json` (placeholders) is used. Launch labels in the Identify summary now come from your own `launches.json` (copy `launches.example.json`). `tools/watch257.py` is gone.

- Station details out of the repo: the cheatsheet is generic (placeholders for position, radio serial and host), tests and examples use made-up coordinates, serials and callsign, and the example page says station A and B. Your own station commands are not in the repo.
- Satellite-specific parts out of the repo: your list of known satellites is now your own `known-sats.json` (not tracked by git; `known-sats.example.json` shows the format and is used when you have none), and the launch labels in the Identify summary come from your own `launches.json` (`launches.example.json`). `tools/watch257.py` is removed. The Investigations "Add the 2026-257 family" button is now an "Add launch" box that takes any launch designator. The tests use fixed lists in `test/`. **Before pulling this update, keep a copy of your own list: `cp known-sats.json known-sats.keep`, and put it back afterwards if git removed it.**
- Docs recast: the repository now describes the tools. Findings about specific satellites (open questions, example result, status notes, first-byte and boot-time results) moved out of the repo; new `docs/example.md` is a worked example (the 2026-257 launch: frames, boot times, Doppler fits, confidence), written as an illustration of the tools. README, AUTHORS and the general docs no longer name particular satellites. No code behaviour changed. The Tianqi page is gone too: its settings, frame layout and labels are now a section of `how-it-works.md`, and the session results are outside the repo.
- Investigations: while a groundtrack pass on the other radio (the 2 m RTL-SDR at Bristol) has the shared beam, your pass in that window goes to groundtrack, the rotor is not moved, and the scanner keeps sweeping (it does not release the R2, since the 2 m flowgraph does not use it).
- Investigations page: the groundtrack list also shows passes on the other radio that shares the antenna (e.g. the 2 m RTL-SDR at Bristol), marked "other radio"; they count as overlaps too, because the shared beam is then pointed at the other radio's satellite.
- Investigations page: when several groundtrack satellites share one NORAD (ASRTU-1 TELEM / SSDV / HYBRID), the pass list now names the first enabled one instead of the last.
- Investigations page: a list of every approved groundtrack pass on this radio in the chosen window (station, satellite, times, length, running or not, and whether it overlaps a pass of yours), with a count, so "no conflicts" can be checked against the list itself. Passes of a station whose run_passes.py is not running are marked.
- Docs: open-questions.md now lists D, E, F, H and J as identified (Texas Doppler fits plus PE2BZ), drops the stale 257H/435.983 lead and the "guess by counting" rows, and adds G, the seven unseen objects and first byte 41; identification.md and cheatsheet.md follow (first-byte list, 2025-313AG now the 435.41 beacon, 257H on 435.415).
- known-sats.json: D, E and H notes now cite the Texas Doppler fits (H 1.3 Hz vs 253 Hz for G; also heard at Bristol on 435.41 MHz). First byte 41 is no longer guessed as 2025-313AG: its frames share the 436.55 channel with the 2026-257 beacon, so it is shown as "2026-257?" with no NORAD id.
- Scanner page, "Detections over time": hover a dot to see its time, frequency, SF/BW, the provisional name and, for CRC-ok 130-byte frames, the NORAD id from the first-byte list (known-sats.json). Drag a box on the plot to zoom to that time and frequency range (down to seconds), double-click or press "Reset zoom" to go back; a plain click still opens the detection. Detections now carry a `norad` list (`classify.norad_hint`).
- Report SUMMARY, beacon table: one row per spacecraft. A track that starts a whole number of weeks (1 to 4) after an earlier one on the same channel is the same spacecraft after a reboot (never joined when the two overlap in time). Each row shows the power-on time from the total-uptime field (bytes 20-23) and the launch it names (2026-257 or 2025-313). "Booted together" now measures from the first boot of a batch instead of chaining, so a long run of boots is no longer one batch. On the 6-day Texas log this turns 67 tracks into one row per spacecraft.
- known-sats.json: first bytes 4A, 4B, 4C and 49 now follow the PE2BZ sender table (257H, 257J, 257E, 257G), replacing the "G / H / J" and the two guesses.
- docs/open-questions.md: 2026-257H and FossaSat-2E24 leads from the 2026-12-10 Identify run, and the backwards frame number at 436.55 MHz.
- Report SUMMARY: tables now say "no confirmed name" (a name shown is a provisional guess); a beacon track whose frame number goes backwards while the uptime goes forward is marked `!` (two spacecraft with one boot time, or a counter that restarts); beacon frames seen only once are listed instead of dropped.
- docs/open-questions.md: Tianqi filler frames (`eb 00 00 4e` then `cc` bytes) noted as not recoverable data.
- The report now starts with a plain-language SUMMARY and a list of the satellites that are not named yet: the 130-byte family (one row per first byte), the CSTP beacon spacecraft (told apart by frame counter and boot time, with which ones booted together and whether their clocks are right), and other unnamed formats. Named ones (PROVES, Tianqi, KOSAR) get one line. On a log that spans more than one UTC day every time in the report now carries its date (MM-DD).
- `docs/cheatsheet.md` brought up to date: update and restart commands for both stations, health and overflow checks, groundtrack tools, the CRC-bad rescue tools, Identify and `fit_group.py` with their caveats.

## 0.7.4 (2026-12-09)

- The live decoder retries a frame whose header decoded but whose CRC failed with eight steady Doppler rates removed (+-50 to +-200 Hz/s), after the clock grid and before the LDRO retries. On the saved snippets 9 of 76 frames (four of them 257D) only decoded this way. A rescued frame reports `drift_hz_s`. The clock-correction retry now uses one sync algorithm and gives up after 6 s per frame (it took 46 s on a hopeless frame, the likely cause of the scanner falling behind). The retries now also run for a frame detected at one SF/BW but decoded as its same-slope alias (SF10/125k seen as SF8/62.5k): before, those skipped them.
- `tools/iqrescue.py --drift` also tries removing a steady Doppler rate (+-50 to +-300 Hz/s) from a CRC-bad snippet: a satellite near overhead drifts during a long frame. Offline only; the live decoder is unchanged.
- The rotor controller writes a `rotor:` line to scan.err each time it points at a pass, starts tracking, or parks, so what the antenna did overnight can be read back.
- Fix: the report's TIANQI section no longer warns "N CRC-ok frame(s) failed the Tianqi layout check" on logs with no Tianqi frames; the restart seeding fed it every CRC-ok frame of any channel, now only SF10 near 400.25 MHz.
- New page `docs/open-questions.md`: where the 2026-257 identification stands (a three-pass Doppler fit did not separate the satellites) and what would settle each open item.
- Fix: the red error banner on the scanner page stayed up after the scanner had recovered (for example after a failed radio reopen that succeeded 5 s later); it now clears.

## 0.7.3 (2026-12-08)

- The live hint for 436.350 MHz now reads `TinyGS Surve-260213 (= 2026-257D?)`: same channel, modem settings and frame layout as 257D's decoded frames, and no NORAD number behind TinyGS's name.
- Hide / Show buttons on the Band map (waterfall and its sliders) and on the Detections over time plot; remembered per browser.
- **Detections over time** plot on the scanner page: every detection as a dot by time and frequency, coloured by SF (hollow = CRC bad), with 15 min / 1 h / 6 h / 24 h and Fit frequency; click a dot to open it.
- **Park position for the antenna rotor.** After a pass (the scanner's or groundtrack's) the rotor goes once to a park az/el when nothing else is due. Set on the Investigations page (`Park at az / el`, Save, Park now) or start with `--park AZ EL`; blank turns it off.
- `requirements.txt` lists `pyyaml`, which `--groundtrack` needs (without it the page showed `No module named 'yaml'`).

## 0.7.2 (2026-12-08)

- `fit_group.py --dt SECONDS` and `identify.best_offset`: also fit an along-track time offset, for elements that are a few seconds off. `docs/cheatsheet.md` added.
- **Fix: the radio/beam controller now starts with the scanner.** It used to start only when the Investigations page was first opened, so after a restart nothing yielded the radio to groundtrack or steered the rotor until someone visited that page.
- The scanner page shows a **BEAM control ON / off** pill (with what the controller is doing) when a groundtrack checkout is configured; new `/api/beam`.
- Investigations: each chip now reads `name  NORAD n  [channel] MHz`, or `SatNOGS ID ...` when that is how you added it, so a number is never mistaken for a frequency; a target with no name shows "unnamed".
- Investigations: the add box now says what it understood: whether you gave a NORAD number or a SatNOGS ID, which satellite that is (and where the name came from), and the channel in MHz that was set (from the new MHz box, from SatNOGS, or none). A frequency typed into the ID box is explained instead of searched, a bad MHz value is refused, and changing a channel on a chip is acknowledged the same way.
- Investigations: a target the SatNOGS DB does not know (a new object) now shows its name from the orbital elements (for example 2025-313AA) instead of the bare NORAD number.
- **Fix: identification named KOSAR's frames as a Starlink.** A pass whose frames carry a layout only one satellite sends (KOSAR 1.5's `TINYGS` text) now keeps that name when the Doppler winner is a constellation that cannot transmit LoRa; the Doppler fit to it is a coincidence, and the summary says so.

## 0.7.1 (2026-12-08)

- **Waterfall controls.** Three sliders under the band map: Smooth (how many short spectra make a row), Contrast and Brightness, with Reset. The old row averaged about 5000 FFT bins per pixel, which flattened the noise to a 0.06 dB ripple, so the floor looked unreal; the default now ripples by about 1 dB. Display only: detection is unchanged. The floor level is smoothed from row to row so it no longer flickers.
- `known-sats.json`: the `4A` first byte is now listed for 2026-257G / H / J, not A. 257A is below the horizon while `4A` frames are heard, and a two-pass fit with one shared carrier fits G, H and J (267 / 331 / 565 Hz). `fit_group.py` can fit several passes together (`--utc` repeated) and use CRC-failed detections (`--include-bad`).
- **Fix: identification could bury the right satellite.** An object with no valid position at the detection times (decayed or bad elements) gave a NaN fit, and a single NaN scrambles Python's sort, so the best matches could end up far down the ranking and a real satellite lose to a worse one. Such objects are now skipped. Run identification again with "Fit every pass again" ticked to pick up the fix.
- New `fit_group.py`: fits one frequency range and time window of frames against every object in an elements file and shows where a chosen family ranks.
- The scanner logs radio release and reopen events to `scan.err` (lines starting `radio:`).
- **Fix: the Investigations code could slow the scanner.** It re-read and re-parsed groundtrack's schedule files every second (about 0.4 s of CPU each time with a long schedule), starving the radio and decoder threads, which showed as late detections, slow decoding and a high CPU load. The files are now parsed only when they change (about 1 ms per tick), the "heard" counts are refreshed at most every 30 s, and each tick reads groundtrack once.

## 0.7.0 (2026-12-07)

- **Investigations page** (button on the scanner page, `/investigate`; see `docs/investigation.md`):
  - Pick satellites by NORAD number or SatNOGS id, with "Add the 2026-257 family", or "+investigate" on the scanner's next-passes list, the pass-times page and the review page.
  - Passes of your satellites, one row per group of overlapping passes, with "ignore passes below N°" and a "Recent passes" table of bursts heard (and CRC ok) per pass.
  - With `--groundtrack DIR` (and `--groundtrack-stations NAME...`): the scanner lets go of the radio for groundtrack's passes and takes it back, overlapping passes are flagged and go to groundtrack unless you give them to the scanner, and a "Test radio handover" button checks the handover in about 15 s.
  - A checkbox points the antenna rotor at passes the scanner owns, using groundtrack's own rotor code and settings (`--rotor` starts it ticked), and a "Test rotor" button checks it moves.
- The scanner can let go of the radio and take it back (a lease the Investigations page uses). Sources gained `release()`. The heartbeat log marks held minutes `HELD`.

- **`tools/dopcheck.py --hdr HEX`**: fit only the frames whose payload starts with HEX (for example `--hdr 4a` or `--hdr 00027ec03e`). Several satellites can share a channel (435.41 MHz carries 2025-313AG's 68-byte frames and a 0x4A 130-byte frame in the same passes), and Identify then fits them as one transmitter and names nothing; this fits one frame family at a time.

## 0.6.4 (2026-12-06)

- **`tools/boots.py`, `tools/dopcheck.py`: identical log lines are counted once.** Overlapping archive files (`cat detections*.jsonl`) repeat every detection; duplicates inflated frame counts and let one burst repeated three times win dopcheck's "best-fitting object" with a spread of 0 Hz. Lines are now deduplicated on (time, frequency, payload).

## 0.6.3 (2026-12-06)

- **Identify summary: BOOT-TIME CHECK.** The CSTP telemetry beacon has no satellite number, but time received minus uptime (the boot time) tells frames of one physical satellite from another (`beacons.py`, shared with `tools/boots.py`). The new section lists (1) a name given to passes that are different satellites (e.g. CSTP-4.3 on two satellites at 437.16 MHz), (2) one satellite named two ways, (3) passes with no name whose beacon has the boot time of a named pass (probably the same satellite). Provisional: grades do not change and nothing here is offered for the SatNOGS upload.

- **`tools/boots.py`**: which CSTP telemetry frames come from the same physical satellite? The beacon has no satellite number but carries the uptime, so time received minus uptime (the boot time) is the same for one satellite across passes, days and channels; frames are grouped by it (boot time within 5 s plus 120 ppm of the uptime, a frame number that only grows unless the boots agree within 10 s, and the same channel within 50 kHz; frames in another layout, such as Polytech Universe-3's, are left out: the boot estimate wanders by tens of seconds, and the frame counter keeps two satellites that booted close together apart). Several satellites on one channel (436.9, 437.89) show as separate groups, and each group lists what the last Identify run called the passes it was heard in (identify-last.json), so a name carries over to the other frames of that satellite. `tools/watch257.py` also treats a catalog name equal to the designation (`2026-257D`) as not yet named.

- **`tools/watch257.py`**: has anyone named the satellites of launch 2026-257 (2026-257D, 2026-257F ... probably CSTP 5.x cubesats)? Reads the copies lorascan already keeps (active.json catalog names, the TinyGS list, the SatNOGS DB), downloads nothing, and says "Nothing named yet" until a CSTP 5 / 2026-257 name shows up.

- The 436.703 MHz SF10/250k channel hint names Norby (46494), the satellite SatNOGS lists there (Identify's SatNOGS check showed it); still not Doppler-fitted, so the label says so.

## 0.6.2 (2026-12-05)

- Review page, SatNOGS upload: when an upload finishes the old "N new frame(s) ready" text and Upload button are cleared at once, the satellite table is reloaded, satellites with nothing left are unticked, and the preview is re-run; it said stale numbers for the seconds the preview took.
- The scanner page's Pass times box no longer has its own Update elements button (the Passes page has it); its "elements N days old" line links there.
- **`tools/single.py`**: a pass with one detection cannot be Doppler-fitted, so this lists the objects above the horizon at that moment whose predicted Doppler lands within a tolerance (default 3 kHz) of the measured frequency. It rules satellites out and picks candidates for the next pass; it does not name one. Example: `tools/single.py --time 2026-12-06T01:19:09Z --mhz 436.7006 --nominal 436.703 --elements active.json --lat 32.94 --lon -97.13 --alt 210`.
- **BRK MW frames (SF10/250k).** Frames starting `8e ff ff ff ff` carry a firmware string (`BRK MW VER:07_01`, `12_01`, `05a_01` seen): the live label now shows it (`BRK-05a_01`). 436.500 MHz is hinted as Norby-2 (57179, Doppler-fit confirmed on three passes); 436.703 MHz is hinted as unfitted (three single-detection passes, different firmware strings, so probably several satellites).
- **Elements sources, kept to CelesTrak's rules.** Update elements now reads a list of sources (Passes page, Sources…): CelesTrak Active by default, plus any URL (CelesTrak/other TLE, OMM JSON or CSV, SatNOGS DB, TinyGS). CelesTrak limits are built in and cannot be loosened from the page: never within 2 h 5 min of the last good download, one request per 10 min, 60 MB a day, one User-Agent that names lorascan. HTTP 301/403/404/429 stops the CelesTrak source for 6 h and no more requests go to the site in that run; other errors wait 30 min; failed tries count. Active cannot be enabled beside its subsets. Nothing downloads in the background. Each source keeps a copy in elements-cache/ and falls back to it.
- Elements can be loaded from the Passes page and the scanner's Pass times box (**Update elements** downloads the CelesTrak catalog on this computer; **Upload elements…** takes a file). If the scanner was started without `--elements`, the file becomes `active.json` next to the log and the Passes page and Identify use it from then on (the live scan itself still takes `--elements` at start). The pages show the file's age.
- Scanner page: a **Pass times** box above Identify & SatNOGS lists the next five passes of the satellites still to be named, with a link to the Passes page.
- **Passes page** (`/passes`, linked from the scanner and Review pages): upcoming passes of chosen objects (the satellites still to be named, everything in the known list, those the last Identify run named, or NORAD numbers or a name of your own) with local and UTC times, a countdown, ASC/DESC, azimuth at rise, peak and set, maximum elevation, and a sky plot of the selected pass. An optional **fixed beam** (azimuth, elevation, width) shows when each pass is inside it and for how long, and the best fixed pointing for each pass; no rotor is involved. Uses the elements file the scanner was started with, and needs `--lat` and `--lon`.
- passes.py: `--norad 67272,67278,101391` picks objects by NORAD number (unnamed objects such as 2025-313AA have no name to search for), and each pass shows its track in the style of N6RFM/groundtrack's pass listing (`DESC  NNE 32 > E 97 > SSE 161`: heading south, rises north-north-east, peaks east, sets south-south-east) plus the maximum elevation (elevation at rise and set is the `--min-el` threshold by definition).
- known-sats.json: first byte `41` (tag Q40) is 2025-313AG (67278), a guess from one pass (Doppler fit 14 Hz); the scanner page shows `2025-313AG?`.
- Scanner page: a row whose frame carries no satellite number (the CSTP telemetry beacon `cstp-tlm`, for one) takes the name Identify gave its pass, e.g. `CSTP-4.3 (2025-155G)? (Doppler, cstp-tlm)`; "?" marks a pass that was only probable or resolved from the lists. It reads `identify-last.json` (new `identhint.py`), so it shows for rows loaded from the log or arriving after an Identify run, and rows named by their first byte are left alone.

## 0.6.1 (2026-12-05)

- Scanner page: Copy report and Load are styled like the other buttons (they stayed green).
- Scanner page: clicking a row scrolls the detail pane (with the hex) into view and the selected row is highlighted more clearly; this was the cause of rows "not responding" when the pane opened below the visible part of the page.
- Scanner page: the chosen quick range (last 1 h / 6 h / 24 h / today) in "Load from log" is highlighted until you press Load (or edit the times by hand), then it reverts; the Load button is now styled like the other buttons.
- Review page: a **Clear** button next to Copy CSV empties the satellite pane and unselects the satellite.
- Scanner page: the "Who (hint)" column names the satellite from the first byte of a 130-byte frame (`known-sats.json`), e.g. `CSTP-4.2 (2025-155H) (tag-Q32)` instead of `tag-Q32`; a first byte still marked "(guess)" shows a `?`. A hint only: Identify gives the real status. The list is re-read when the file changes.
- known-sats.json: the first-byte guesses for CSTP-4.1, 4.2 and 4.4 (`3c`, `3d`, `3f`) are confirmed by Doppler fits from the focused 435-437 MHz scan; only 2026-257A/B/C stay guesses.

## 0.6.0 (2026-12-05)

- known-sats.json: six first-byte entries marked "(guess)" (CSTP-4.1/4.2/4.4 as `3c`/`3d`/`3f`, 2026-257A/B/C as `4a`/`4b`/`4c`), to be confirmed or deleted; see the open items in docs/identification.md.
- Identify: detections are chained into one pass when the frequency step fits 300 Hz/s of Doppler drift (was 200). A transmitter that beacons once a minute drifts about 213 Hz/s at closest approach, so passes like VM-3.1's 17:24-17:31 track were cut in two and the tail could not be fitted.
- known-sats.json entries can name a frame layout without a channel (`len` = frame length, `prefix` = first bytes): the first byte of the 130-byte frames identifies the transmitter on the six satellites seen so far (CSTP-2.1, CSTP-4.3, SM-3.1, VM-3.1, 2026-257D, 2025-313AA). Identify keeps those satellites among a pass's candidates and names the pass when one fits; `tools/unid.py` prints the list's entry under each unnamed pass, and no longer shows chance "best candidates" (LES-5 at 0 Hz and the like) for single-detection passes. The list code moved to `known.py`.
- tools/firstbyte.py: lists the first byte of the 130-byte frames per satellite Identify named, to test whether that byte identifies the transmitter.
- Identify: `known-sats.json` lists satellites known for a channel (and optionally a frame layout), e.g. KOSAR 1.5's `TINYGS` frames the CSTP pairs seen on 436.905, 436.550 and 437.890 MHz, and 2026-257D's 130-byte `4D` frames on 436.36 MHz. A pass on such a channel keeps those satellites among its candidates even when others fit a short arc better, and is named "resolved from close calls" when one fits within 300 Hz ("one of A / B" when several do). Provisional names, never offered for SatNOGS upload. `--known FILE` picks another list. Editing the list refits only the passes on the channels it names.

- TinyGS names follow the band: a satellite TinyGS lists once per band (KOSAR 1.5 433 and KOSAR 1.5 868 share NORAD 67264) is now named after the band it was heard on. Identify and the Review page showed the last entry, "KOSAR 1.5 868", for a 436.1 MHz signal.

- Identify: the Doppler fit now leaves out stray detections (a point more than three robust sigmas, at least 300 Hz, off the median-offset curve) as long as 70% of the pass still agrees. One noise detection or a second transmitter inside a pass used to push the right satellite's rms from about 100 Hz to several kHz; found with KOSAR 1.5 (67264), whose pass followed the predicted Doppler to within 150 Hz of a constant -2.6 kHz transmit offset yet ranked 5th. Saved fits from earlier runs are redone once (fit cache version 2).

- KOSAR 1.5 (NORAD 67264, 2025-313S): its `TINYGS`-prefixed frames at 436.1 MHz SF8/125k get the family `kosar`, a channel hint "KOSAR 1.5 433 (67264, 2025-313S)" (from TinyGS) and, in the report, the battery cell voltages read from the frame (`01 03 <id> <3 x mV>`, matching what TinyGS shows). The other records are described in `docs/how-it-works.md` but not decoded.

- `tools/unid.py` leaves Starlink out of the orbit candidates (chance matches); `--starlink` keeps them.

- Channel hints now include TinyGS's surveillance entries (app.tinygs.com/satellitesSurv and the Surv_CSTP_261114_A to D satellites), named "TinyGS Surve-…" / "TinyGS Surv_…", matched by frequency until a formal id exists. They show in the report's cluster hints, in the detection labels and in `tools/unid.py` (new "channel hints" line per group). Bandwidth may be unknown for them, so they match at any bandwidth; the Surv_CSTP ones only at 62.5 kHz.

- New `tools/unid.py`: lists the passes Identify could not name, grouped by frequency (`--mhz 435 438`), with settings, frame lengths and first bytes, and the orbit candidates that keep coming up across passes. Passes the last Identify run named (including database-resolved ones) are left out.

## 0.5.0 (2026-12-05)

- Docs: how-it-works describes the LDRO and clock retries; files lists crctriage.

- Live decoder, more rescues: LDRO forced on is now tried with both sync algorithms (it used only one, which lost an SF10/250k 143-byte frame that gr-lora-sdr decodes), at any SF once a header decoded (it was SF10 and up only), and together with the clock grid (a 130-byte SF8 frame needed LDRO and +40 ppm). The note says what worked.

- `tools/crctriage.py --update-log`: marks the frames it rescued as decoded in the detection log (matched by time and carrier, old log kept as `.bak`; stop the scanner first), so they show on the scanner and Review pages.

- Live decoder: a frame whose header decodes but whose CRC fails is now retried with small clock corrections (up to ±80 ppm, both sync algorithms). It is kept only if the CRC then checks out, and the note says "CRC ok after a -10 ppm clock correction". Found with crctriage: a genuine packet at 437.0044 MHz was lost to a transmitter clock 10 ppm off. Switch off with the `ppm: False` decode option.

- `tools/crctriage.py` reworked: it reads the detection log (`--log`) and by default triages only the snippets the scanner failed on (`--all` for the rest), tries the clock grid by default (`--no-ppm` to skip), prints two lines per snippet plus a summary table (`--verbose` for every variant), flags headers that claim no CRC as likely false, and `--out FILE` writes the rescued frames in log format. Fixed the "as as detected" wording.

- New `tools/crctriage.py`: are the CRC-bad frames really bad? For each saved IQ snippet (selected by carrier with `--mhz`, or by time with `--since`/`--until`) it decodes with LDRO off and forced on, as the detected SF/BW and as narrower same-slope aliases, with both sync algorithms and a clock-error grid, and prints a verdict: RESCUED (and by which setting), HEADER OK BUT CRC BAD EVERYWHERE (with the header's length/CR and the CRC sent against the CRC computed) or NO HEADER. The live decoder only tried LDRO for SF10 and up.

- Scanner page: **Load from log…** (Detections header) brings back detections for a time range, after a restart or any time. Pick From / To in UTC (or last 1 h, 6 h, 24 h, today), optionally CRC ok only, and Load: the table is replaced by what the log holds for that time, including the archives made by "Reset log". Loaded rows have a blue edge; counters and live detections are unaffected. A restart never deleted the log, only the on-screen table and counters. Behind it: `/api/log/range`.

- Scanner page: "Report + identify" no longer just turns into "…" for a minute. The button shows "Working… N s" while it runs, both report buttons are disabled meanwhile, and it reuses the passes fitted earlier (the same saved fits as the Review page), so it is quick after the first run. If the browser refuses to copy once the wait is over (it only allows copying right after a click), the text now opens in a box with a Copy button instead of being lost.

- Review page: drag the divider between the satellite table and the detail pane to make either side wider or narrower (double-click resets; the width is remembered). Scroll bars are dark.

- Review page: the satellite table has a MHz column (the frequency of each pass, a range when it was heard on several; hover for every pass), and a MHz from/to filter, which also applies to the All passes tab. The name box also matches frequencies, e.g. 437.7.

## 0.4.1 (2026-12-05)

- README and the scan.py / band_sweep.py descriptions no longer imply the scanner is limited to 430-440 MHz: that is only the default; `--band` takes any range the SDR can receive.

## 0.4.0 (2026-12-05)

- Review page: the "unsent" count (and the "only with unsent frames" filter and tick buttons) counted frames of passes that can never be uploaded (graded probable or resolved from close calls), so they stayed on the list after everything sendable had been sent. The table now has "To send" (frames of identified passes not yet sent) and "Not sendable" (frames of the other passes); the filter and tick buttons use "To send", and the frame list says why a frame is not sendable.

- Review page: the Upload button is always visible. It reads "Upload (press Preview first)" until a preview is current, "Upload N frames" when there is something to send and "Nothing to upload" otherwise. Typing a SatNOGS id in a held-back satellite's box marks the preview out of date, and leaving the box (or pressing "Use <id>") refreshes the preview by itself.

- Review page, SatNOGS section: a satellite the DB will not take under its NORAD number (for example 2025-313AE, PROVES-ELECTRA) now has a "send as id" box. Type the SatNOGS id it is filed under (the DB's own suggestion has a "Use <id>" button) and press Preview: the preview shows which DB entry that id is and how many frames would go there, then Upload sends them under that id. An id the DB does not have, or lists as decayed, is refused. Replaces the earlier tick box, which only worked when the DB offered exactly one candidate.

- Review page: each named satellite is now cross-checked live against the SatNOGS DB and the TinyGS list and shown by the name people know it by (TinyGS or SatNOGS name; the catalogue designation such as 2025-155G is a separate column). A "cross-check" column says why it is or is not trusted: SatNOGS lists LoRa at the heard frequency and/or TinyGS tracks it (green); SatNOGS lists other modes only, files it under another id, lists no transmitter, or lists it as decayed (amber); not in the SatNOGS DB (red). "Tick cross-checked OK with unsent frames" ticks only the green ones.

- The scanner page is lighter: the Identify and SatNOGS panels moved to the Review page, which now also holds Update/Upload elements, the identification output (summary, per-group detail, Copy, Clear) and the SatNOGS Copy/Clear buttons. The scanner page keeps a single "Open Review & submit" button. Links no longer turn purple when visited.

- New page **/review** ("Review & submit" link in the Identify panel): every satellite the last Identify run named, with passes, detections, frames, sent and unsent counts; click one for its passes, frames (hex, sent or not), optionally every detection and the passes where it was only a candidate; copy or download its frames as CSV; an "All passes" tab with every fitted pass and its best candidates; Identify with Stop; and SatNOGS preview and upload for just the satellites you tick. Behind it: `review.py`, `/api/review/*`, and `only` on the SatNOGS preview/upload calls.

- New `tools/satinfo.py`: look back at what the log holds on one or more satellites, by name (any part) or NORAD number: passes, frequencies, detections, decoded frames, which went to SatNOGS (`--frames`, `--detections`, `--fits` for passes where it was only a candidate, `--csv`). identify-last.json now also records each pass's start, end, SF and BW.

- Identify: a **Stop** button ends a run. Every fitted pass is saved to `identify-fits.json` (next to the detection log), so a pass whose detections are unchanged is not fitted again: a stopped run resumes where it stopped and a new run only fits new passes. The SatNOGS/TinyGS checks are always redone. The tick box "fit every pass again" (CLI `--refit`) ignores the saved fits. CLI: `identify.py --reuse FILE`.

- The live Tianqi label for a frame that cannot be named read "Tianqi sat #29", which looked like TIANQI-29 although 29 is the byte-7 value. It now reads "Tianqi byte 7=29 (unnamed)". tools/tianqi_sat.py takes `--byte7 N` to list the frames behind such a label, with the elevation of each candidate satellite.

- tools/tianqi_sat.py: every logged frame of named Tianqi satellites with receive time, frequency, SNR, the clock and the satellite's elevation, azimuth and range at that moment, and the whole frame in hex; `--csv` gives one satellite,UTC,MHz,SNR,hex line per frame.

## 0.3.2 (2026-12-05)

- SatNOGS upload panel: after an upload the preview refreshes itself (it used to keep showing the old "new" counts), the columns are "to send" and "uploaded" instead of "new" and "sent before", and when every frame has already gone it says "Nothing new to send: all N frames ... were uploaded earlier" instead of the unrelated "no positively identified satellites" message.

## 0.3.1 (2026-12-05)

- SatNOGS DB upload panel: Copy and Clear buttons. A satellite the DB files under a different id than its NORAD number (a temporary entry that follows no NORAD number, found by name) is held back as before, but the preview now offers a checkbox to upload it there; it only goes when you tick it. Entries that follow another NORAD number or several matches are never offered.

## 0.3.0 (2026-12-04)

- Identify also checks the satellites TinyGS tracks (`tinygs_list.py`, from the list TinyGS publishes at api.tinygs.com/v1/tinygs_supported.txt, cached for a day). A candidate counts as a known LoRa/FSK satellite when the SatNOGS DB lists LoRa near the frequency **or** TinyGS tracks it, so a satellite only TinyGS knows is no longer marked doubtful, and the summary shows the TinyGS name beside the SatNOGS one. The list holds names and catalogue numbers only: TinyGS's per-satellite modem settings are not available to scripts, so no frequency is checked from TinyGS. `--no-tinygs` skips it; if the list cannot be fetched the summary says so.
- The Identify summary is now an ID list: CONFIRMED, FIT IS GOOD BUT NOT LISTED, PROBABLE NOT LISTED, RESOLVED FROM CLOSE CALLS, then WORTH A LOOK and NOT USABLE. Each row leads with the name TinyGS (else SatNOGS) knows the satellite by (2025-155G is CSTP-4.3), then the catalogue designation, NORAD, MHz, passes, frames and which list vouches for it; constellations such as Starlink and Kuiper are flagged "not a LoRa satellite" and 'Object AG' style SatNOGS placeholders are not shown as names.
- Identify no longer trusts a name from the lists on frequency and Doppler alone. Frame layout: the Grifon satellites all send 143-byte frames starting 8E FF FF FF FF 0A 06 01, so a Grifon winner whose frames lack that header goes to LISTED, BUT THE FRAMES DO NOT FIT (identified, probable and resolved groups alike). Modem settings: when SatNOGS lists a LoRa transmitter near the frequency with a spreading factor or bandwidth (read from the baud field or an 'SF=10 BW=125 kHz' description), a group heard with other settings goes to the same section. Neither is offered for the SatNOGS upload. Add layouts for other satellite families in `identify.FORMATS`.
- The SatNOGS upload's "Nothing to upload" message now says why: no saved Identify result yet (press Identify first), or the last run found nothing confirmed; Tianqi is added once confirmed on 2+ passes. It used to say "or wait for Tianqi frames".
- A PROBABLE fit on a satellite that TinyGS tracks or SatNOGS lists as LoRa there now counts as verified: it moves to CONFIRMED (noted as a looser fit, "verified by the list") and is offered for the SatNOGS upload. PROBABLE, LISTED is gone; PROBABLE, NOT LISTED stays.
- A satellite that TinyGS lists but whose SatNOGS transmitters are on other frequencies (Grifon-2: 401.315 MHz listed, heard at 436.815) stays CONFIRMED on its Doppler fit; the notes column says which frequencies SatNOGS has, since satellites do use downlinks nobody has entered yet.
- Identify cross-checks every candidate against the SatNOGS DB (`satnogs_db.py`: two bulk downloads, cached for a day next to the log, so there are no per-object requests). The summary shows each object's SatNOGS name (2025-155G is CSTP-4.3, for example) and whether the DB lists a LoRa transmitter near the frequency. IDENTIFIED now also needs a LoRa transmitter listed there; a good Doppler fit whose DB entry lists only other modes or no LoRa on that frequency goes to DOUBTFUL; when Doppler cannot separate the candidates but exactly one of them (fit within 300 Hz) is listed with LoRa there, it is shown under FOUND BY THE DB (not offered for upload). `--no-satnogs` skips the check; if the DB cannot be reached the summary says so and behaves as before.
- SatNOGS DB upload (`satnogs.py`, `docs/satnogs.md`): a panel in the web UI sends the decoded frames of positively identified satellites (Doppler fit graded IDENTIFIED, or a Tianqi satellite named on two or more passes) to db.satnogs.org with your callsign and station position. It shows a preview first, uploads only after you press the button, records every frame in `satnogs-sent.jsonl` so none goes twice, and stops after five failures in a row. Each satellite is first looked up in the SatNOGS DB so the id sent is the one the DB files frames under (a temporary id that follows the real NORAD number, or the real one when it has its own entry); satellites the DB cannot place, decayed ones and Tianqi entries not named Tianqi are held back with the reason shown in the preview. New `--callsign` option pre-fills the box; `identify.py --json` writes the identified groups with their frames.
- Identify gives a summary instead of a wall of text: IDENTIFIED (3+ frames, tight fit, clear winner), PROBABLE, WORTH A LOOK (3+ frames but several objects fit equally) and NOT USABLE (single frames, Tianqi). The same object heard on several passes is one row. The per-group detail is behind a "Show per-group detail" button, and "Report + identify" uses the summary.
- Elements buttons in the Identify panel: "Update elements" downloads the CelesTrak active catalog (JSON, CSV or TLE to match the file the scanner was started with) and "Upload elements…" installs a file from your computer. Either is checked first, the old file is kept as `.bak`, and the Tianqi naming and the age banner pick the new elements up without a restart (a new Identify run reads them fresh).
- Identify panel shows progress: the run happens in the background, the button greys out while it runs, and the panel shows elapsed time, "group k of N" and each group's result as it finishes (before, the page said "running…" with no sign of life until the very end). `identify.py` prints the group count.
- Live Tianqi naming (`tianqi_id.py`): the "who" column and the report name the satellite behind each CRC-ok Tianqi frame, from byte 7 and the orbital elements (`TIANQI-18` confirmed over two or more passes, `TIANQI-18?` one pass, `TIANQI-27|35` neighbours that cannot be separated). Frames that fail the Tianqi layout check are marked "odd layout (CRC may be false)". The report gets a TIANQI section; what was learnt is rebuilt from the log at start-up.
## 0.2.0 (2026-12-04)

- `docs/tianqi.md`: Tianqi satellites decoded and the LoRa settings (SF10/125k, LDRO on) that decode them.
- `tools/tianqi.py`: reads the Tianqi frames (clock in seconds, frame counter, byte 7 = satellite number?), checks each named TIANQI-n against its elevation from your station and lists which TIANQI was above the horizon at every frame of each byte-7 value.
- `tools/iqrescue.py --out` writes detection-format records (time from the snippet name, refined frequency, SNR) so rescued frames can go straight into `tools/ident.sh`.
- Web UI: the Detail panel has a Close button; Esc or clicking the selected row again also closes it.
- LDRO decode: when an SF10 or higher packet fails its CRC the decoder retries with low data rate optimisation forced on (`lora_ldro.py`; softlora has the pieces but never enables them). Tianqi satellites send SF10/125k at 400.265 MHz this way. `tools/iqrescue.py --ldro` does the same offline; the detection note reads "LDRO on". Hint added for the Tianqi channel.
- `tools/iqrescue.py` (one sync algorithm by default, `--jobs`, `--verbose`, `--limit`, `--ldro`; prints what the header says and the CRC sent versus computed): retries CRC-bad snippets with a timing (ppm) and fractional-bin grid to rescue frames from transmitters with a clock error; prints the timing that worked and a payload consensus.

## 0.1.2 (2026-12-04)

- Version control: `version.py` is the single version number; `scan.py --version`, the web page, the report header and the status feed show it. `docs/releasing.md` describes the release steps; `test/test_version.py` checks the version against the changelog.
- Every source file now carries an author and licence header (checked by `test/test_version.py`).
- Web UI: the locked slice's button turns amber and reads "locked"; clicking it again resumes the sweep.
- Web UI: the band map shows only the ranges being scanned (union of the slice windows) with a break between them, so `--band 400 402 --band 430 440` is not drawn as 40 MHz of mostly nothing.
- `scan.py --band` can be repeated (`--band 400 402 --band 430 440`); each range is planned separately and the band map spans the lot.
- Web UI: "Hide CRC bad" toggle hides CRC-bad / no-decode / truncated rows on screen (remembered in the browser; log and CSV unchanged).
- Docs: troubleshooting rows for spyserver stalls, buffered `scan.out` and the grey skip mark; `--band` tradeoffs in usage.
- `classify.family` labels the 130-byte tagged frame format (`tag-XXX`); results notes: per-pass 436.90 fits, SF10/250k Doppler and horizon check, two transmitters at the 03:45 pass.

## 0.1.1 (2026-12-04)

- Documentation split: the README is now a short overview and the detail lives in `docs/` (radios, usage, elements, identification, troubleshooting, how it works, results, verified, files).
- New SoapySDR how-to; `--bias-t` also passes `biastee` in the device string (works with the N6RFM SoapyAirspy fork).
- Orbital-element age warnings (3 d warn, 7 d stale) at start, in the UI, in the heartbeat and in `identify.py`.
- UI: a detection is marked on the waterfall only once its frequency is refined, and a page reload no longer replays old dots.
- Tools: `slice.py` (cut a log by channel and pass), `dopcheck.py`, `iqlook.py`, `iqedge.py`, `iqalias.py` (offline same-slope retry of saved snippets).
- The same-slope alias retry is now verified on real signals: live on a 15:44 UTC burst, and offline with `iqalias.py` on a second snippet (SF10/125k detections that are SF8/62.5k frames).
- Results: per-pass fits of 436.90, 437.89 split into two satellites, PROVES-Electra sequence byte.

## 0.1.0 (2026-12-04)

First public release. Blind LoRa band scanner for 430-440 MHz, with offline satellite identification.

**Scanning**
- Wideband blind detection by dechirping, in sweep or locked-on-one-slice mode, with a live web UI (waterfall, detections, report).
- Radio sources: Airspy R2 through a spyserver, native Airspy R2 / Mini (libairspy), and any SoapySDR device (`--radio`).
- Decoding through [softlora](https://pypi.org/project/softlora/) (LibreCube and Hamza Hassan, MIT): see THIRD_PARTY.md.
- Same-slope alias retry: when the CRC fails, the frame is retried at the SF/BW pairs that share the detected chirp slope.

**Identification**
- Frame families recognised: CSTP 68-byte telemetry (with clock and uptime checks) and PROVES 252-byte frames.
- PROVES spacecraft are named from the leading ID bytes (Alcyone, Atlas, Electra, Taygeta, Maia). CRC-failed frames get an ID
  from an intact header or from the other frames of the same pass, with the method shown.
- Doppler identification (`identify.py`) against orbital elements, with confidence rules and a SatNOGS / TinyGS cross-check in the README.
- Stale orbital elements are flagged at scanner start, in the UI, in the heartbeat log and in `identify.py`; `elemage.py` checks a file by hand.

**Tools and docs**
- `tools/ident.sh`, `tools/clockcheck.py`, `passes.py`, `elemage.py`.
- README with radio choice, everyday commands, troubleshooting, a worked example and a "What is verified" section.

**Known limits**
- Native Airspy and SoapySDR sources, and the alias retry on a real alias signal, are not yet tested on real hardware or signals.
- `test/selftest_decode.py` fails with numpy 2.5.3 (synthetic packets decode to garbage), so simulator decode results need care.
- Elements are not downloaded automatically; see "Keeping elements fresh".
