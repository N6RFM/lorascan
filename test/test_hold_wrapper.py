# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/lorascan_hold.py against a fake scanner: hold, run, release; SIGTERM is forwarded; no scanner is fine."""
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import lorascan_hold as lh

state = dict(held=False, log=[])


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, d):
        b = json.dumps(d).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        self._send(dict(ok=True, held=state["held"]))

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        state["log"].append(body.get("action"))
        state["held"] = body.get("action") == "hold"
        self._send(dict(ok=True, held=state["held"]))


srv = HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d" % srv.server_address[1]
d = tempfile.mkdtemp()
quick = os.path.join(d, "quick.py")
open(quick, "w").write("import sys; print('ran', sys.argv[1:]); sys.exit(3)\n")
slow = os.path.join(d, "slow.py")
ready = os.path.join(d, "ready")
open(slow, "w").write("import signal, sys, time\nsignal.signal(signal.SIGTERM, lambda *a: sys.exit(0))\n"
                      "open(%r, 'w').write('1')\ntime.sleep(60)\n" % ready)

# 1. exit code passes through, hold then release
rc = lh.run(quick, ["--record-iq", "1"], url, lease_s=30, wait_s=5, settle_s=0, log=lambda *_: None)
assert rc == 3, rc
assert state["log"] == ["hold", "release"], state["log"]
assert state["held"] is False

# 2. --help does not touch the scanner
state["log"].clear()
lh.run(quick, ["--help"], url, lease_s=30, wait_s=5, settle_s=0, log=lambda *_: None)
assert state["log"] == [], state["log"]

# 3. SIGTERM to the wrapper reaches the program and the radio is handed back
state["log"].clear()
w = subprocess.Popen([sys.executable, os.path.join(HERE, "..", "tools", "lorascan_hold.py"), "--scanner", url,
                      "--settle", "0", "--", slow])
t0 = time.time()
while not state["held"] and time.time() - t0 < 10:
    time.sleep(0.1)
assert state["held"], "wrapper never asked for the radio"
while not os.path.exists(ready) and time.time() - t0 < 20:      # the program is running and has its handler
    time.sleep(0.1)
assert os.path.exists(ready), "program never started"
w.send_signal(signal.SIGTERM)
assert w.wait(15) == 0
assert state["log"][-1] == "release" and state["held"] is False, state["log"]

# 3b. SIGTERM straight after the hold, before the program has installed a handler: still a clean stop, radio handed back
os.remove(ready)
state["log"].clear()
w = subprocess.Popen([sys.executable, os.path.join(HERE, "..", "tools", "lorascan_hold.py"), "--scanner", url,
                      "--settle", "0", "--", slow])
t0 = time.time()
while not state["held"] and time.time() - t0 < 10:
    time.sleep(0.02)
w.send_signal(signal.SIGTERM)
assert w.wait(15) == 0, "early SIGTERM was not a clean stop"
assert state["log"][-1] == "release" and state["held"] is False, state["log"]

# 4. no scanner at all: the program still runs
srv.shutdown(); srv.server_close()
assert lh.run(quick, [], url, lease_s=30, wait_s=2, settle_s=0, log=lambda *_: None) == 3
print("lorascan_hold OK")
