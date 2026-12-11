# lorascan cheatsheet

Dev/run folder: `~/lorascan` · UI: http://localhost:8080 · Bristol RI (41.68, -71.27, 20 m, Airspy R2) · Texas (32.94, -97.13, 210 m, spyserver 10.10.10.3:5555)

## Update
Bundle (Bristol, from a downloaded file):
```
cd ~/lorascan && git commit --no-edit 2>/dev/null; B=$(ls -t ~/Downloads/lorascan-updateNNN*.bundle | head -1) && git pull --no-rebase "$B" main
```
Texas, from GitHub (after Bristol has pushed; if it says "Already up to date" wait a minute, GitHub can lag):
```
cd ~/lorascan && git commit --no-edit 2>/dev/null; git pull --no-rebase origin main && git log --oneline -1
```

## Restart
Bristol (Airspy R2, rotor on, parks at az 270 el 45):
```
pkill -f "scan.py --radio soapy"; for i in 1 2 3 4 5 6 7 8 9 10; do ss -ltn | grep -q ":8080 " || break; sleep 1; done; cd ~/lorascan && nohup .venv/bin/python -u scan.py --radio soapy --soapy-args "driver=airspy,serial=466c64c8323184c7,soapy=0" --fs 2.5 --gain 21 --band 435 437 --elements active.json --lat 41.68 --lon -71.27 --alt 20 --callsign N6RFM --save-iq iq --groundtrack ~/Desktop/groundtrack --groundtrack-stations BEAM --rotor --park 270 45 >> scan.out 2>> scan.err < /dev/null &
```
Texas (spyserver, no rotor box, parks at az 5 el 45):
```
pkill -f "scan.py --spy"; for i in 1 2 3 4 5 6 7 8 9 10; do ss -ltn | grep -q ":8080 " || break; sleep 1; done; cd ~/lorascan && nohup .venv/bin/python -u scan.py --spy 10.10.10.3:5555 --gain 21 --band 435 437 --elements active.json --lat 32.94 --lon -97.13 --alt 210 --callsign N6RFM/5 --save-iq iq --groundtrack ~/groundtrack --groundtrack-stations beam --park 5 45 >> scan.out 2>> scan.err < /dev/null &
```
The `for` loop waits for port 8080 to free up, so the new scanner never fails with "Address already in use".

## Is it healthy?
```
sleep 20; pgrep -af "scan.py" | cut -c1-60; ss -ltnp 2>/dev/null | grep 8080; tail -3 ~/lorascan/scan.err
pgrep -af run_passes | cut -c1-80          # groundtrack runners (Bristol: BEAM and HELIX)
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
"reopen failed, retrying in 5 s: RadioError" at Bristol is normal after a groundtrack pass; it recovers on the next try.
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
Bristol's groundtrack stations are BEAM and HELIX (HELIX has its own Airspy Mini, no scanner interaction). Texas: beam, helix.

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
LAT=41.68 LON=-71.27 ALT=20 tools/ident.sh active.json detections.jsonl 2>&1 | tail -60
```
Fresh elements without touching the running scanner's file:
```
curl -s -o /tmp/active-new.json "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json"
```
Fit one group against every object, with the 2026-257 family ranked on its own:
```
.venv/bin/python fit_group.py --detections detections.jsonl --elements /tmp/active-new.json --lat 41.68 --lon -71.27 --alt 20 \
  --mhz 436.30 436.40 --utc 14:22:00 14:26:30 --dt 30 --family 2026-257 --top 12
```
`--utc` takes times of day only and matches every day in the log. `--dt 30` allows a time offset up to +-30 s: believe it
only when the offset is small and the same on every pass. A few frames fit some Starlink by chance: with only 1 to 4
detections the ranking means nothing. Several days' passes sharing one carrier constant did not work (the carrier moves).

## Targets and where the 2026-257 work stands
Bristol keeps 257D 101391 (436.35), 257H 101395 (435.415) and Object AG 67278 (435.416); 257F (436.8933) was never heard
there. Identified so far: D, E, F, H, J (see open-questions.md); G is weak and A, B, C, K, L, N, P have no signal yet. The
beacon frame counters and uptimes (436.55 and 435.41 MHz) are the better discriminator for the rest. Everything open, and what would settle it, is in [open-questions.md](open-questions.md).

## Release (you do this, not Claude)
Tests, then `git push`, `git tag -a vX.Y.Z`, push the tag, `gh release create`. See [releasing.md](releasing.md).
