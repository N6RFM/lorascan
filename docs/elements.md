# Keeping elements fresh

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

Nothing in lorascan downloads elements by itself: the Update elements button does it when pressed, and the cron line below can press it for you. The scanner reads the `--elements` file once at startup, and
`identify.py` reads whatever file you point it at. An old file does two kinds of damage:

- **Pass predictions and Doppler hints drift.** Expect minutes of timing error after a week or two, faster for a freshly
  deployed train that is still separating.
- **Identification blurs.** The Doppler fit asks which orbit explains the frequency curve. With elements that are weeks off,
  neighbouring satellites in a train become indistinguishable, and a wrong match can look like a clean fit.

lorascan warns you when the elements are old (median epoch 3 days or more is a warning, 7 days or more is "stale"):

- `scan.py` prints it at startup and re-checks every ten minutes while it runs; the web UI shows a banner, and the heartbeat
  log gets `elements_age=4.2d WARN` (or `STALE`) on each line.
- `identify.py` and the Report + identify button measure the age against the *detections*, not today, so a file from the
  day of the pass is fine for that pass. `python3 elemage.py active.json` checks a file by hand.

## Every few hours, with the Update elements button's own rules

The button (`POST /api/elements/refresh`) downloads what is due, merges it, installs it as the elements file, and keeps a dated
gzipped copy in `elements-archive/` (60 kept). It enforces CelesTrak's limits itself: a file is never fetched again before
2 h 5 min, one request per 10 minutes, and at most 60 MB a day; after a refusal it leaves the site alone for 6 hours. So a cron
line that presses it cannot go over the limits, however often it runs. Fitting a pass with `--elements-dir elements-archive`
then picks the set nearest in time (`tools/passfit.py`, `tools/assign.py`), which separates close satellites of one launch far
better than a daily file: at about 500 km, a set 12 to 20 hours from the pass can swap two of them.

Every 4 hours, with a log (`crontab -e`, one line; the scanner must be running, as it answers the call):

```
17 */4 * * * echo "$(date -u +\%FT\%TZ) $(curl -s -m 300 -X POST http://localhost:8080/api/elements/refresh)" >> $HOME/lorascan/elements-cron.log 2>&1
```

At 60 MB a day about five downloads fit, so a 4-hour rhythm sometimes answers "skipped" in the log; that is the limit working.
Sixty copies at 4 hours cover about ten days. The live scan itself reads `--elements` only at start; the Passes page,
Identify and the tools read the new file at once.

## One CelesTrak download for every program on the computer

lorascan and [groundtrack](https://github.com/N6RFM/groundtrack) both need orbital elements, and CelesTrak firewalls an address that asks
too often. Both therefore go through one folder, `~/satelements/` (or the folder named in `$SATELEMENTS_DIR`), through the same
small module (`shared_elements.py`, standard library only, a copy in each program):

```
celestrak-active.json   the last download
state.json              who fetched it and when, the last request time, a refusal back-off, bytes taken in 24 h
lock                    held while one program decides and downloads; the second waits, then reads the file
```

Before any download a program asks the folder. It reads the file when the file is younger than it needs (lorascan 2 h 5 min,
groundtrack 12 h), when CelesTrak was asked less than 2 h 5 min ago, when 60 MB were taken in 24 h, or when a refusal is
still holding (24 h after an HTTP 403, 6 h after 301, 404 or 429; whoever was refused, both wait). Otherwise it downloads, and
the file and the state are written for the other program. The program that runs first pays the request and the second reads, in
either order, and a station never asks twice. Each station still downloads for itself (two stations have two addresses).

`python3 -c "import shared_elements as s; print(s.describe())"` (run in `~/lorascan`) says how old the shared file is and who
fetched it. That is the fetch age; how old each satellite's own orbit is is a different number, shown by `elemage.py` and next to
every fit. The same line is on the Passes page (the Element sources panel), in groundtrack's `doctor.py`, status report and dashboard.
`shared_elements.py` is the same standard-library file in both repositories (neither imports the other), and
groundtrack describes the same rules in [its stations guide](https://github.com/N6RFM/groundtrack/blob/master/docs/stations.md#sharing-orbital-elements-with-lorascan).

Other details:

- **Cron.** The 4-hourly line above keeps working unchanged, but it works through the running scanner. groundtrack refreshes its own
  TLE file with `python3 update_tle.py` (it reads the same shared file); a second cron line, `47 */6 * * * cd $HOME/groundtrack &&
  python3 update_tle.py >> $HOME/groundtrack/update_tle.cron.log 2>&1`, keeps it fresh. Both lines may fire close together: the rules
  allow one CelesTrak request per 2 h 5 min between the two programs.
  A third line, `27 */4 * * * python3 $HOME/lorascan/tools/export_tle.py >> $HOME/lorascan/export-tle.log 2>&1`, converts the fresh
  list into the TLE file Gpredict reads ([A TLE file for Gpredict](#a-tle-file-for-gpredict)); it needs no scanner.
  Together: `17` refreshes the list, `27` writes `gpredict.tle`, `47 */6` refreshes groundtrack's `tle/amateur.txt`.
- **After an update.** A running scanner keeps the old code until it is restarted; restart it once after pulling this change.
- **Seeding.** An existing download can be placed in the folder by hand (no request to CelesTrak):
  `python3 -c "import shared_elements as s,os; p=os.path.expanduser('~/lorascan/elements-cache/celestrak-active.dat'); print(s.put_file(open(p,'rb').read(),'lorascan',os.path.getmtime(p)))"`.
- **A refusal.** After a 403 the state file holds both programs back for 24 hours (6 hours after a 301, 404 or 429 on the list).
  Wait it out; deleting `state.json` to try again is what gets an address firewalled. A 404 for one single satellite in groundtrack
  blocks nobody.
- **Temporary sets.** SatNOGS issues temporary (98xxx) element sets for new satellites. They are estimates: groundtrack labels them
  TEMPORARY with their age, and uses the official set from this shared list as soon as it holds the object. lorascan's own merge
  still takes the newer epoch per object; check an identification that depends on a satellite whose only source is a temporary
  set before calling it Confirmed.

## A TLE file for Gpredict

Gpredict reads TLE text, not the JSON list. `tools/export_tle.py` writes a three-line TLE file for the satellites you name, from the shared file, without downloading anything:

```
python3 tools/export_tle.py                                  # 2026-257 and 2025-155 into ~/satelements/gpredict.tle
python3 tools/export_tle.py --launch 2025-313 --norad 61747  # other launches or single objects
```

In Gpredict: **Edit, Update TLE data from local files**, and choose the folder that holds the file (`~/satelements/`). Tick **Add new satellites** under **Preferences, TLE Update** to bring in objects Gpredict does not know yet. To keep the file fresh, one cron line after the refresh:

```
27 */4 * * * python3 $HOME/lorascan/tools/export_tle.py >> $HOME/lorascan/export-tle.log 2>&1
```

A catalogue number above 99999 does not fit the TLE format, so it is written in the Alpha-5 form that CelesTrak and Space-Track use (101394 becomes `A1394`). A program that reads the field as a plain number sees 0 for those objects; Gpredict needs a build with Alpha-5 support (csete/gpredict pull request 412). The file is replaced only when at least one object was found. groundtrack's own `tle/amateur.txt` is also TLE text and can be read the same way, but it holds only the satellites groundtrack tracks.

## By hand

Refresh with a download that cannot replace a good file with a bad one, and keep a dated copy:

```bash
curl -fsSL "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json" -o active.new \
  && python3 -c "import json;json.load(open('active.new'))" \
  && cp active.json "active-$(date -u +%Y%m%d).json" && mv active.new active.json
```

Daily at 06:00 UTC from cron (`crontab -e`, one line):

```
0 6 * * * cd $HOME/lorascan && curl -fsSL "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json" -o active.new && python3 -c "import json;json.load(open('active.new'))" && cp active.json active-$(date -u +\%Y\%m\%d).json && mv active.new active.json
```

Rules of thumb:

1. **Restart the scanner after a refresh** (when it is not in the middle of a pass you want).
2. **Identify a pass with elements from the day of the pass**, such as `active-20261204.json`, not today's file. Elements a few
   days either side of the detections are fine; weeks are not.
3. **Brand-new objects.** CelesTrak's `active` group can lack objects catalogued only in the last day or two. For those you need
   Space-Track (free account) or a later refresh.
4. Dated copies are 7 MB each. Delete old ones when you no longer need to re-identify those passes.
