# Files

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

| file | role |
|---|---|
| `scan.py` | entry point, CLI |
| `engine.py` | reader/worker threads, sweep, dedupe, decode scheduling, log, heartbeat, events |
| `lora_detect.py` | channelizer, dechirp detector, SFD refine, alias handling |
| `lora_decode.py` | snippet to softlora, with the same-slope alias retry |
| `spyserver.py` | spyserver client (INT16 / FLOAT / UINT8) |
| `radios.py` | direct radio sources: native Airspy R2/Mini (libairspy via ctypes) and SoapySDR |
| `simsource.py` | simulator + fake spyserver (`python3 simsource.py 5555`) |
| `lora_tx.py` | synthetic modulator, adapted from softlora's test helpers |
| `webui.py`, `static/index.html` | web UI, standard library only |
| `classify.py` | frame decoders for a few known families, channel hints, report/CSV builders |
| `passes.py` | rise/peak/set times, with azimuth and elevation, of catalog objects (by name or `--norad`) for your location |
| `identify.py` | offline Doppler identification (needs `retune_scheduler.py` for its element loader) |
| `fit_group.py` | fit one group of frames (a frequency range and a time window; `--byte XX` and `--len N` keep one first byte and one frame length) against every object in an elements file; `tools/passfit.py` runs it once per pass |
| `tools/passfit.py` | fit every pass of one first byte, or of one channel (`--mhz LO HI`, any frame length, beacons too; `--len 68` or `--len 130` keeps one kind), on its own: is the same object first on separate passes? (`--list` only lists the passes) |
| `tools/passlist.py` | the passes of one satellite over your station (`--norad N --since DAY`) and how many frames the log holds in each, on the channels you give with `--mhz LO HI`: did a satellite that TinyGS or SatNOGS lists but we never matched pass overhead, and was anything logged |
| `tools/poolfit.py` | fit all passes of one first byte or channel together, one carrier constant for all, each pass with the elements nearest in time: for a satellite heard only once or twice per pass (`--family 2023-091,2025-313` or `--norad N` limits the candidates) |
| `tools/epochs.py` | keep dated copies of the elements (`elements-archive/`: `add`, `list`); `--elements-dir` on `passfit.py` and `assign.py` fits each pass with the set nearest in time |
| `tools/assign.py` | fit all the first bytes of a launch on each pass and pick the best one-to-one assignment of objects to bytes, per pass and summed: tells launch-mates apart when single-byte fits flip |
| `tools/separate.py` | which coming passes at your station can settle a Likely row: lists the passes where the target's predicted Doppler differs from each rival's by more than `--need` Hz, with the age of the elements at each pass |
| `tools/satnogs_check.py` | compare our table (object, NORAD number, first byte, channel) with the SatNOGS DB: names, status and LoRa transmitters per NORAD number, and which of our channels each DB transmitter is near (`--tol`, `--tol-rev`) |
| `investigate.py` | the Investigations page's logic: the list of targets, groundtrack passes, conflicts, and the radio and rotor controller |
| `summary.py` | the plain-language summary at the top of the report: the 130-byte family, CSTP beacons by boot time, launch labels from `launches.json` |
| `review.py` | the Review page's data: what the last Identify run named, every fitted pass, the log and the SatNOGS ledger |
| `display.py` | spectrum rows for the scanner page's waterfall |
| `elemage.py` | how old an elements file is (median epoch), for the stale-elements warning |
| `tools/ident.sh`, `tools/clockcheck.py` | compact identification output; decode reality check |
| `lora_ldro.py` | decode with low data rate optimisation forced on (a private copy of softlora's decoder; used for Tianqi-style SF10/125k) |
| `version.py` | the single version number (`scan.py --version`, web page title, report header) |
| `tools/slice.py` | cut a detection log by frequency and time (one pass of one channel) before fitting |
| `tools/dopcheck.py` | per-burst Doppler error against chosen satellites |
| `tools/iqlook.py`, `tools/iqedge.py`, `tools/iqalias.py` | look at saved IQ snippets: spectrum and decode offsets; band-edge power; retry at same-slope SF/BW pairs |
| `tinygs_list.py` | the satellites TinyGS tracks (LoRa/FSK), by name and catalogue number, as a second opinion for identify |
| `satnogs_db.py` | read-only SatNOGS DB lookups for identify: names, and whether a LoRa transmitter is listed near a frequency |
| `satnogs.py` | SatNOGS DB upload: what is offered, the request, the ledger of frames already sent |
| `tianqi_id.py` | names the Tianqi satellite behind a decoded frame (byte 7 + which TIANQI was above the horizon) |
| `docs/example.md` | worked example, an index of seven pages (`docs/example-collect.md`, `-fit`, `-cases`, `-chase`, `-results`, `-neighbours`, `-other-stations`): mapping the unknown LoRa satellites of one launch to NORAD ids |
| `data/pe2bz/` | PE2BZ's own files (the per-pass fit of first byte `49` and his evidence document of 29 Nov 2026, not under our licence), with a README on where they and the rest of his posts are; `test/test_pe2bz_data.py` checks the transcription |
| `shared_elements.py` | the one CelesTrak Active download shared with groundtrack through `~/satelements/` (file, state, lock; 2 h 5 min, 12 h for groundtrack, 24 h after a 403); standard library only, the same file is kept in groundtrack |
| `tools/poweron.py` | power-on moment of every CSTP beacon spacecraft in the log, by channel (fast, no Doppler fit) |
| `tools/beaconfit.py` | which satellite sends which beacon: fits each boot-time group against the orbits of its launch |
| `tools/byteframes.py` | every CRC-ok 130-byte frame with one first byte: time (UTC and Texas), pass, hours after the Friday 23:40 UTC reboot window, and per-day counts of first bytes 48 to 4d (`python3 tools/byteframes.py detections.jsonl 49`) |
| `tools/ibus.py` | runs of CRC-ok CSTP telemetry frames whose Ibus is above a limit (default 500 mA): time (UTC and local), frames, Ibus and Vbus range, reboot slot, runs by UTC hour, and per-day counts (`python3 tools/ibus.py detections.jsonl --mhz 436.45 436.65 --hours 15 18`; `--hours` also lists, per day, every frame heard in those UTC hours) |
| `tools/shiftcheck.py` | stretches where every satellite was heard off its usual channel by the same amount (the radio had moved), from the detection log |
| `tools/passhold.py` | each groundtrack beam pass's flowgraph times against the scanner's HELD minutes in the heartbeat log |
| `tools/homechan.py` | each satellite's channels (130-byte frames by first byte, beacons by channel) with the frames heard while the radio was shifted left out; a first byte with two channels is a real second channel |
| `tools/sunlit.py` | was a satellite in sunlight when a first byte was heard and when it was not: takes the `separate.py --all` pass list and the log, prints the sunlit share of each pass and whether the byte was heard (`python3 tools/sunlit.py --norad 101394 --passes passes.txt --byte 49`) |
| `tools/export_tle.py` | a three-line TLE file (Alpha-5 above 99999) from the shared CelesTrak list, for Gpredict; `docs/elements.md#a-tle-file-for-gpredict` |
| `elements_src.py` | configurable TLE/OMM sources for Update elements, with CelesTrak's download limits enforced (2 h 5 min per file, 10 min between requests, 60 MB/day, 6 h stop after 301/403/404/429); sources in `elements-sources.json`, state in `elements-sources-state.json`, copies in `elements-cache/` |
| `tools/single.py` | candidates for a single detection: objects above the horizon whose predicted Doppler fits the measured frequency (a lead, not an identification) |
| `tools/boots.py` | groups beacon frames by boot time (time received minus uptime): frames in one group are one physical satellite, across passes and channels |
| `beacons.py` | groups beacon frames into satellites by boot time (time received minus uptime), a frame number that only grows and the channel; used by `tools/boots.py` and the BOOT-TIME CHECK in the Identify summary |
| `tools/tianqi.py` | read Tianqi (400.265 MHz, SF10/125k, LDRO) frames: clock, counter, satellite-number byte, elevation check against the elements |
| `tools/unid.py` | the passes Identify could not name, grouped by frequency, with frame headers, recurring orbit candidates and the `known-sats.json` entry that applies to each pass (single-detection passes show no candidate: one point fits anything) |
| `tools/crctriage.py` | are the CRC-bad frames really bad? decodes saved snippets with LDRO, aliases and a clock grid, compares with the log, can mark rescued frames decoded (`--update-log`) |
| `tools/joplin_alias.py` | renames the Joplin survey notes (SURV-251c, Surve-...-K4KDR) that are the same satellite to one common name; shows the changes first, `--apply` does them |
| `tools/joplin_dupes.py` | finds Joplin notes that are the same satellite under different names and lists them in groups; `--merge` appends the shorter notes to the longest and moves them to the Joplin trash (original text saved to a backup file) |
| `tools/screen.py` | every object in an elements file against all the bursts of one transmitter heard only a frame or two per pass: up at every burst, one constant offset, ranked by rms |
| `tools/satnotes.py` | one note folder per identified satellite (first bytes, or `--beacons` for the 2025-313 beacons) for a notes program such as Joplin: name or NORAD title, LoRa settings, sample hex dumps, a KISS file of every CRC-ok frame, and the best IQ snippets; `--joplin-token T` puts them straight into the Joplin notebook Satellite Decodes (Joplin open, Tools > Options > Web Clipper enabled); `--append NOTE` adds a section to an existing note |
| `tools/iqrescue.py` | retry CRC-bad snippets with small timing (ppm) and fractional-bin frequency corrections; consensus of the rescued payloads |
| `band_sweep.py` | standalone sweep planner/coverage check (not needed by `scan.py`) |
| `tools/firstbyte.py` | first byte of the 130-byte frames per named satellite (is it a transmitter ID?) |
| `known.py` | reads known-sats.json and matches passes against it |
| `station.example.json` | copy to `station.json`: your radio, band, position and groundtrack settings, read by scan.py (command line overrides). Your file is not tracked by git |
| `lorascan.sh` | `start`, `stop`, `restart`, `status` for the scanner using station.json |
| `known-sats.example.json` | the format of your own `known-sats.json` (satellites known for a channel / frame layout, used by Identify; see identification.md). Your list is not tracked by git |
| `launches.example.json` | the format of your own `launches.json` (power-on times of launches, used to label beacons in the Identify summary) |
| `retune_scheduler.py` | watchlist-driven retune; only if you later follow known objects |
| `test/` | detector, pipeline, classifier, radio and protocol tests; run each file directly, e.g. `python3 test/test_classify.py` (`selftest_decode.py` needs softlora) |
- `identhint.py`: names a table row from the last Identify run (`identify-last.json`) when the frame has no satellite number; used for the scanner page's "Who (hint)" column.
- `static/passes.html`: the Passes page (`/passes`); `/api/passes` computes the passes with `passes.predict`.
