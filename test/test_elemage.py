# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Stale-element warning: epochs from OMM json/csv and TLE text, thresholds, detection-relative age."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import elemage

NOW = time.time()
def iso(days_ago):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(NOW - days_ago * 86400))

def write(name, text):
    p = os.path.join(tempfile.mkdtemp(), name); open(p, "w").write(text); return p

def main():
    fresh = write("a.json", json.dumps([{"EPOCH": iso(0.5)}, {"EPOCH": iso(1.0)}, {"EPOCH": iso(300)}]))
    r = elemage.assess(fresh, now=NOW); assert r["level"] == "ok" and r["days"] < 1.5, r   # median ignores the dead object
    old = write("b.json", json.dumps([{"EPOCH": iso(5)}, {"EPOCH": iso(6)}, {"EPOCH": iso(4)}]))
    assert elemage.assess(old, now=NOW)["level"] == "warn"
    stale = write("c.json", json.dumps([{"EPOCH": iso(12)}] * 3))
    r = elemage.assess(stale, now=NOW); assert r["level"] == "stale" and "Keeping elements fresh" in r["text"]
    csvp = write("d.csv", "OBJECT_NAME,NORAD_CAT_ID,EPOCH\nX,1,%s\nY,2,%s\n" % (iso(9), iso(9)))
    assert elemage.assess(csvp, now=NOW)["level"] == "stale"
    tle = write("e.tle", "ISS\n1 25544U 98067A   24001.50000000  .00001000  00000-0  10000-4 0  9990\n2 25544  51.6400 100.0000 0005000  50.0000 310.0000 15.50000000100000\n")
    ep = elemage.epochs(tle); assert len(ep) == 1 and abs(ep[0] - 1704110400) < 1, ep   # 2024-01-01 12:00 UTC
    # age measured against the detections, not today
    r = elemage.assess(old, ref_times=[NOW - 5.5 * 86400], now=NOW); assert r["level"] == "ok", r
    r = elemage.assess(old, ref_times=[NOW], now=NOW); assert r["level"] == "warn" and "detections" in r["text"]
    r = elemage.assess("/nonexistent.json"); assert r["level"] == "warn" and r["days"] is None
    print("test_elemage: ok")

if __name__ == "__main__":
    main()
