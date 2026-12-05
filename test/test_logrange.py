# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""/api/log/range: bring detections back from the log (and archives) for a time window."""
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import review                                              # noqa: E402
import webui                                               # noqa: E402

d = tempfile.mkdtemp()
log = os.path.join(d, "detections.jsonl")


def rec(t, f=437.786e6, ok=True, i=1):
    return dict(t=t, f_hz=f, sf=9, bw=125000, snr=-8.0, crc_ok=ok, payload_hex="ab" * 6 if ok else None, payload_text=None,
                id=i, f_src="sfd", ratio=5.0, state="decoded" if ok else "crc_bad", slice_center_hz=437.4e6, note=None)


old = [rec("2026-12-04T10:00:00.100Z"), rec("2026-12-04T10:05:00.200Z", ok=False)]
new = [rec("2026-12-05T08:00:00.000Z"), rec("2026-12-05T08:30:00.500Z", ok=False), rec("2026-12-05T09:30:00.000Z")]
open(os.path.join(d, "detections-20261204-235959.jsonl"), "w").write("\n".join(json.dumps(x) for x in old) + "\n")
open(os.path.join(d, "detections-sim.jsonl"), "w").write(json.dumps(rec("2026-12-05T08:10:00.000Z")) + "\n")   # not an archive
open(log, "w").write("\n".join(json.dumps(x) for x in new) + "\nnot json\n")

recs, trunc = review.log_records(log, "2026-12-05T08:00:00", "2026-12-05T09:00:00")
assert [r["t"] for r in recs] == ["2026-12-05T08:00:00.000Z", "2026-12-05T08:30:00.500Z"] and not trunc, recs
recs, _ = review.log_records(log, "2026-12-04T00:00:00", "2026-12-05T23:59:59", crc_only=True)
assert [r["t"][:13] for r in recs] == ["2026-12-04T10", "2026-12-05T08", "2026-12-05T09"], recs            # archive included, sim file not
recs, trunc = review.log_records(log, "2026-12-04T00:00:00", "2026-12-05T23:59:59", limit=2)
assert trunc and len(recs) == 2 and recs[-1]["t"].startswith("2026-12-05T09:30")                          # the newest are kept

eng = SimpleNamespace(bus=None, cfg=SimpleNamespace(log_path=log))
srv = ThreadingHTTPServer(("127.0.0.1", 0), webui.make_handler(eng, dict(lat=None, lon=None, elements=None)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
got = json.load(urllib.request.urlopen(base + "/api/log/range?from=2026-12-05T08:00&to=2026-12-05T10:00&crc=1"))
assert got["n"] == 2 and got["rows"][0]["iso"] == "2026-12-05T08:00:00.000Z" and got["rows"][0]["history"] is True, got
assert got["rows"][0]["id"] < 0 and got["rows"][1]["id"] < 0 and got["rows"][0]["id"] != got["rows"][1]["id"] and "who" in got["rows"][0]
for bad in ("", "?from=x&to=y", "?from=2026-12-05T08:00"):
    try:
        urllib.request.urlopen(base + "/api/log/range" + bad)
        raise SystemExit("bad range accepted: " + bad)
    except urllib.error.HTTPError as e:
        assert e.code == 400, e.code
srv.shutdown()
print("logrange OK")
