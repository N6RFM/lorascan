#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Run another program while the scanner lets go of the radio (for N6RFM/groundtrack passes).

groundtrack launches one script per pass and ends it at LOS. Point a satellite's `script:` at a tiny shim that calls this,
and the scanner releases the radio at AOS and takes it back after LOS:

    python3 tools/lorascan_hold.py [--scanner http://127.0.0.1:8080] -- flowgraphs/record_257f.py [args ...]

(`tools/targets.py shim` writes the shim for you.)  The scanner is asked for the radio for --lease seconds and the request
is renewed while the program runs, so if this wrapper is killed the scanner takes the radio back by itself within a lease.
No scanner running (connection refused) is not an error: the program just runs.  `--help` passes straight through to the
program, so groundtrack can still ask the flowgraph what flags it accepts.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

DEFAULT_URL = os.environ.get("LORASCAN_URL", "http://127.0.0.1:8080")


def _call(url, path, body=None, timeout=5.0):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url.rstrip("/") + path, data=data,
                                 headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def acquire(url, lease_s, wait_s, settle_s, by="groundtrack", log=print):
    """Ask the scanner for the radio. -> 'held', 'no-scanner' or 'timeout' (the program should run in all three cases)."""
    try:
        _call(url, "/api/hold", dict(action="hold", lease_s=lease_s, by=by))
    except (urllib.error.URLError, OSError, ValueError):
        log("[lorascan] no scanner answering at %s: not holding anything" % url)
        return "no-scanner"
    t_end = time.time() + wait_s
    while time.time() < t_end:
        try:
            if _call(url, "/api/hold").get("held"):
                if settle_s > 0:
                    time.sleep(settle_s)          # let a spyserver / the driver notice the client has gone
                log("[lorascan] scanner has released the radio")
                return "held"
        except (urllib.error.URLError, OSError, ValueError):
            break
        time.sleep(0.5)
    log("[lorascan] scanner did not confirm the release within %g s: starting anyway" % wait_s)
    return "timeout"


def release(url, log=print):
    try:
        _call(url, "/api/hold", dict(action="release"))
        log("[lorascan] radio handed back to the scanner")
    except (urllib.error.URLError, OSError, ValueError):
        pass                                       # the lease runs out by itself


def run(real, args, url=DEFAULT_URL, lease_s=90.0, wait_s=45.0, settle_s=2.0, log=print):
    """Hold the radio, run `python3 -u real args...`, hand the radio back. Returns the program's exit code.

    SIGTERM/SIGINT (groundtrack's end-of-pass) are caught from the very start: one that arrives while the scanner is still
    letting go of the radio is passed on to the program the moment it exists, and a program that dies of that signal counts
    as a clean stop (exit 0)."""
    if "--help" in args or "-h" in args:
        return subprocess.call([sys.executable, "-u", real] + list(args))
    box = dict(proc=None, sig=None)

    def forward(sig, _frm):
        box["sig"] = sig
        if box["proc"] is not None:
            try:
                box["proc"].send_signal(sig)
            except OSError:
                pass
    old = {s: signal.signal(s, forward) for s in (signal.SIGTERM, signal.SIGINT)}
    stop = threading.Event()
    state = "no-scanner"
    try:
        state = acquire(url, lease_s, wait_s, settle_s, log=log)

        def renew():
            while not stop.wait(max(5.0, lease_s / 3.0)):
                try:
                    _call(url, "/api/hold", dict(action="hold", lease_s=lease_s, by="groundtrack"))
                except (urllib.error.URLError, OSError, ValueError):
                    pass

        if state != "no-scanner":
            threading.Thread(target=renew, daemon=True).start()
        if box["sig"] is not None:                 # told to stop before it even started
            return 0
        box["proc"] = subprocess.Popen([sys.executable, "-u", real] + list(args))
        if box["sig"] is not None:
            box["proc"].send_signal(box["sig"])
        rc = box["proc"].wait()
        if box["sig"] is not None and rc == -int(box["sig"]):
            rc = 0
        return rc
    finally:
        stop.set()
        for s, h in old.items():
            signal.signal(s, h)
        if state != "no-scanner":
            release(url, log=log)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" not in argv:
        print(__doc__)
        return 2
    i = argv.index("--")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scanner", default=DEFAULT_URL, help="scanner web UI address (default %s, or $LORASCAN_URL)" % DEFAULT_URL)
    ap.add_argument("--lease", type=float, default=90.0, help="seconds the scanner keeps off the radio per request, renewed while running")
    ap.add_argument("--wait", type=float, default=45.0, help="seconds to wait for the scanner to let go before starting anyway")
    ap.add_argument("--settle", type=float, default=2.0, help="extra seconds after the release (spyserver / driver)")
    a = ap.parse_args(argv[:i])
    rest = argv[i + 1:]
    if not rest:
        print("nothing to run after --")
        return 2
    return run(rest[0], rest[1:], a.scanner, a.lease, a.wait, a.settle)


if __name__ == "__main__":
    sys.exit(main())
