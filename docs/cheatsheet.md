# lorascan cheatsheet

Dev/run folder: `~/lorascan` · UI: http://localhost:8080 · Station: N6RFM, Bristol RI (41.68, -71.27, 20 m)

## Pull an update bundle
```
cd ~/lorascan && git commit --no-edit 2>/dev/null; B=$(ls -t ~/Downloads/lorascan-updateNNN*.bundle | head -1) && git pull --no-rebase "$B" main
```

## Restart (Airspy R2, rotor on)
```
pkill -f "scan.py --radio soapy"; sleep 3; cd ~/lorascan && nohup .venv/bin/python -u scan.py --radio soapy --soapy-args "driver=airspy,serial=466c64c8323184c7,soapy=0" --fs 2.5 --gain 21 --band 435 437 --elements active.json --lat 41.68 --lon -71.27 --alt 20 --callsign N6RFM --save-iq iq --groundtrack ~/Desktop/groundtrack --groundtrack-stations BEAM --rotor >> scan.out 2>> scan.err < /dev/null &
```
Add `--park 270 45` (Bristol) or `--park 5 45` (Texas, with `--groundtrack`) to park the antenna after passes.
The header should then show **BEAM control ON**. Investigations page: Test rotor, Test radio handover.

## Look at what happened
```
tail -f ~/lorascan/scan.err          # radio: handover / reopen lines (local time)
curl -s localhost:8080/api/beam      # rotor state
```
Heartbeat log times are UTC; `radio:` lines in scan.err are local; Review page is UTC.

## Fit a group of detections to every object
```
python3 fit_group.py --detections DETS.jsonl --elements active.json --lat 41.68 --lon -71.27 --alt 20 \
  --mhz 436.5 436.6 --utc 03:31:00 03:38:00 --include-bad --dt 30
```
`--dt 30` also tries a time offset up to +-30 s (old elements put a satellite along-track). It adds a free
parameter: believe it only when the offset is small and the same on every pass of the satellite.

## Targets for 2026-257
257D 101391 (436.35) · 257F 101393 (436.905) · 257H 101395 (436.55). G/H/J fly together: Doppler cannot separate them;
compare carriers across passes instead.

## Release (you do this, not Claude)
Tests, then `git push`, `git tag vX.Y.Z`, push the tag, GitHub release. See docs/releasing.md.
