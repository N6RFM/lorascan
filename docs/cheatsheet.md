# lorascan cheatsheet

Run folder: `~/lorascan` · UI: http://localhost:8080 · your position as `LAT LON ALT` (decimal degrees, metres)

## Update
From a downloaded bundle:
```
cd ~/lorascan && git commit --no-edit 2>/dev/null; B=$(ls -t ~/Downloads/lorascan-updateNNN*.bundle | head -1) && git pull --no-rebase "$B" main
```
From GitHub:
```
cd ~/lorascan && git pull --no-rebase origin main && git log --oneline -1
```
Your own `known-sats.json` and `launches.json` are not tracked by git; copy `known-sats.example.json` and `launches.example.json` to start them.

## Stop the scanner
Stops only the scanner (the groundtrack runners are separate programs and keep running), waits for port 8080 to free up:
```
cd ~/lorascan && ./lorascan.sh stop
```
An antenna rotor keeps its last position when the scanner stops; park it from the page first if that matters.

## Start, stop, restart
Put your station in `station.json` once (copy `station.example.json`; every scan.py option goes in it, written without the dashes). Then:
```
cd ~/lorascan && ./lorascan.sh restart      # stop, start, and show that it is healthy
./lorascan.sh stop
./lorascan.sh status
```
Keep it running by itself: `./lorascan.sh watch` checks every minute and restarts the scanner if it is gone or has received no samples for 5 minutes (a pass handed to groundtrack does not count). Each restart is written to `watch.log`. To start it at every boot, add this line with `crontab -e` (use your own folder):
```
@reboot cd /home/USER/lorascan && ./lorascan.sh restart && ./lorascan.sh watch
```

Anything you add after `start` or `restart` overrides the file for that run, for example `./lorascan.sh restart --gain 18`. scan.py reads `station.json` by itself too, so `python3 scan.py` alone starts your station; `--config FILE` picks another file (one per radio or station).

## Is it healthy?
```
sleep 20; pgrep -af "scan.py" | cut -c1-60; ss -ltnp 2>/dev/null | grep 8080; tail -3 ~/lorascan/scan.err
pgrep -af run_passes | cut -c1-80          # groundtrack runners
```
Overflows (`O` in scan.err; a burst at startup is normal, steady ones are not):
```
A=$(tr -cd 'O' < ~/lorascan/scan.err | wc -c); sleep 120; B=$(tr -cd 'O' < ~/lorascan/scan.err | wc -c); echo "overflows in 2 min: $((B-A))"
top -b -n 2 -d 10 -p $(pgrep -f "scan.py" | head -1) | tail -1       # CPU now (about 150 % is normal)
```
The report's "dropped by driver" line is the same thing in samples (2.5 M samples = 1 s).

## Look at what happened
```
tail -f ~/lorascan/scan.err          # radio: handover/reopen lines and rotor: moves, local time
grep "rotor:" ~/lorascan/scan.err | tail    # what the antenna did overnight
curl -s localhost:8080/api/beam      # rotor state
```
"reopen failed, retrying in 5 s: RadioError" is normal after a groundtrack pass; it recovers on the next try.
Heartbeat log times are UTC; `radio:` and `rotor:` lines are local; the Review page and the report are UTC.
The report prints only the time of day: on a log spanning several days, the same time can be a different day.

## Groundtrack
```
python3 show_queue.py --radio beam        # upcoming passes (run from the groundtrack folder)
python3 show_pass_log.py --radio beam     # what ran, and failures
python3 plan_passes.py --radio beam --hours 24 --interactive      # plan; also --ask-overlaps, --min-elev D, --add-satellite
python3 status.py
python3 update_tle.py
```
Groundtrack stations are the folders under your groundtrack checkout (one per radio).

## CRC-bad frames
The live decoder retries a frame whose header decoded but whose CRC failed: first with a steady Doppler rate removed
(+-50 to +-200 Hz/s, cheap), then with small clock corrections (capped at 6 s a frame). A rescued frame is noted
"CRC ok after removing a ... Hz/s carrier drift" or "... ppm clock correction". Count them:
```
grep -c "carrier drift" ~/lorascan/detections.jsonl
```
Offline, on the snippets saved with `--save-iq`:
```
.venv/bin/python tools/iqrescue.py iq/ --mhz 435 437 --quick --drift --out rescued_drift.jsonl   # nice -n 10 and --jobs 1 keep the scanner undisturbed
.venv/bin/python tools/crctriage.py iq/ --mhz 436.3 436.4          # which decode variants work, and why not
```
A snippet is named for the SF/BW it was detected as (`SF10_BW125000` can be an SF8/62.5k frame). A header that claims 120 to 250 bytes with no CRC flag is noise, not a frame.

## Who was it? (Doppler)
```
LAT=40.0 LON=-90.0 ALT=200 tools/ident.sh active.json detections.jsonl 2>&1 | tail -60
```
Which satellite sends which beacon (fits each boot-time group against its launch; one dot per spacecraft, a few minutes; use made-up coordinates here, your own on the command line):

```
.venv/bin/python tools/poweron.py --log detections.jsonl --launch 2025-313   # fast: which beacons power on together
.venv/bin/python tools/beaconfit.py --elements-dir elements-archive --lat 40.0 --lon -90.0 --alt 200 --launch 2026-257
```
A TLE file for Gpredict from the shared list (`~/satelements/gpredict.tle`; 2026-257 and 2025-155 by default, `--launch` and `--norad` add more):

```
python3 tools/export_tle.py
```

Fresh elements without touching the running scanner's file:
```
curl -s -o /tmp/active-new.json "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json"
```
Fit one group against every object, with one launch's objects (here designators starting 2026-257) ranked on their own:
```
.venv/bin/python fit_group.py --detections detections.jsonl --elements /tmp/active-new.json --lat 40.0 --lon -90.0 --alt 200 \
  --mhz 436.30 436.40 --utc 14:22:00 14:26:30 --dt 30 --family 2026-257 --top 12
```
Fit every pass of one first byte on its own (the same object should be first on separate passes):
```
.venv/bin/python tools/passfit.py --byte 4b --elements /tmp/active-new.json --lat 40.0 --lon -90.0 --alt 200
.venv/bin/python tools/passfit.py --mhz 437.55 437.60 --elements /tmp/active-new.json --lat 40.0 --lon -90.0 --alt 200   # a channel, beacons too
.venv/bin/python tools/passfit.py --mhz 436.54 436.57 --len 68 --elements /tmp/active-new.json --lat 40.0 --lon -90.0 --alt 200   # only the 68-byte beacons on a shared channel
.venv/bin/python tools/passlist.py --norad 64886 --since 2026-12-04 --mhz 435.80 435.93 --mhz 437.30 437.42 --elements-dir elements-archive --lat 40.0 --lon -90.0 --alt 200   # passes of one satellite and the frames logged in each
.venv/bin/python tools/poolfit.py --byte 35 --family 2023-091,2024-199,2025-155,2025-313 --elements-dir elements-archive --lat 40.0 --lon -90.0 --alt 200   # a satellite heard once or twice per pass: all passes in one fit
.venv/bin/python tools/poolfit.py --mhz 436.50 436.60 --clock 2023-03-15 2023-07-13 --family 2023-091 --elements-dir elements-archive --lat 40.0 --lon -90.0 --alt 200   # 68-byte beacons with a 2023 clock (Polytech Universe-3 shows May 2023)
```
Each pass with the elements nearest in time (the Update elements button keeps dated copies in `elements-archive/`; add others with `tools/epochs.py add FILE --when 2026-12-11T21:05:00Z`): add `--elements-dir elements-archive` to `passfit.py` or `assign.py`.

Do our NORAD numbers agree with the SatNOGS DB (and does TinyGS list them)? `python3 tools/satnogs_check.py` lists, for each object of our table, what the DB holds (name, status, LoRa transmitters) and flags a transmitter that the DB puts on the channel of a different object of ours (`--launches 2026-257` adds that launch, `--tol 30` narrows the channel match; the table is `OURS` at the top of the tool).

Which coming passes can settle a Likely row? `tools/separate.py` lists the passes at your station where the target's predicted Doppler differs from each rival's by more than `--need` Hz (default 150) after one constant is taken out, and the age of the elements at the pass. Record those; skip the rest.

```
.venv/bin/python tools/separate.py --norad 64883 64895 64882 64884 --all-pairs --elements active.json --lat 40.0 --lon -90.0 --alt 200 --mhz 435.5 --hours 72
```

`--byte XX` and `--len N` on `fit_group.py` keep frames of other transmitters that share the frequency window out of a fit (`passfit.py` and `assign.py` pass them on for you).

`--min-el 0` on `fit_group.py`, `passfit.py` and `assign.py` leaves out objects that were below the horizon at some frame (they cannot be the transmitter). Use it when several passes or days are fitted together.

Satellites of one launch that fit alike (several first bytes, each its own satellite): fit them together, one object to one byte:
```
.venv/bin/python tools/assign.py --bytes 3c 3d 3e 3f --norad 64895 64883 64882 64884 --elements /tmp/active-new.json --lat 40.0 --lon -90.0 --alt 200
```
`--utc` takes times of day only and matches every day in the log. `--dt 30` allows a time offset up to +-30 s: believe it
only when the offset is small and the same on every pass. A few frames fit some Starlink by chance: with only 1 to 4
detections the ranking means nothing. Several days' passes sharing one carrier constant did not work (the carrier moves).

## Chase one satellite
```
python3 passes.py --elements /tmp/active-new.json --lat 40.0 --lon -90.0 --alt 200 --norad 101396 --hours 72 --min-el 20   # its passes
curl -s -X POST localhost:8080/api/investigate/add -H 'Content-Type: application/json' -d '{"id":"101396","f_mhz":435.053}'   # put it on the list
curl -s -X POST localhost:8080/api/investigate/rotor -H 'Content-Type: application/json' -d '{"on":true}'                     # follow it with the rotor
grep "rotor:" ~/lorascan/scan.err | grep 257J                                                                         # did the antenna follow
```
More on [Investigations](investigation.md#from-a-shell).

## Worked example
The method for an unknown LoRa satellite is on [example.md](example.md).

## Release (you do this, not Claude)
Tests, then `git push`, `git tag -a vX.Y.Z`, push the tag, `gh release create`. See [releasing.md](releasing.md).

## Add identified satellites to the Joplin log

Joplin open, Web Clipper enabled (Tools > Options > Web Clipper, copy the token):

```
python3 tools/satnotes.py --log detections.jsonl --iq iq --out ~/satnotes --bytes 4c,49,4a,4b,47,44,3f --joplin-token TOKEN
```

The 68-byte beacons of the 2025-313 satellites (AL, AF, AG, AE, AD) and of CSTP-2.1 and CSTP-2.2 go in the same way; each section is added to that satellite's note, or becomes a new note called `... beacon`:

```
python3 tools/satnotes.py --beacons al,af,ag,ae,ad,cstp21,cstp22 --joplin-token TOKEN
```

Joplin's TinyGS survey notes (SURV-251c, Surve-...-K4KDR) that are the same satellite get one common name; the first command shows the renames, the second does them:

```
python3 tools/joplin_alias.py --joplin-token TOKEN
python3 tools/joplin_alias.py --joplin-token TOKEN --apply
python3 tools/joplin_dupes.py --joplin-token TOKEN              # list Joplin notes that are the same satellite
python3 tools/joplin_dupes.py --joplin-token TOKEN --merge all  # merge them (shorter notes go to the Joplin trash); the kept note is titled by its given name
python3 tools/joplin_dupes.py --joplin-token TOKEN --ids       # first line 'NORAD n, designator' on notes that have neither; add --apply
python3 tools/joplin_dupes.py --joplin-token TOKEN --retitle    # long titles (designator name (NORAD)) -> given name alone; add --apply
```

One note per satellite goes into the notebook Satellite Decodes (name or NORAD number as title, LoRa settings, hex frames, KISS file, IQ snippets). A title already in the notebook is skipped. To add a section to an existing note instead, add `--append "NOTE TITLE"` (for example `--bytes 48 --append "CSTP x.02"`). Add new satellites to the `SATS` table in `tools/satnotes.py`.
