# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Dependency-free web UI server: static page, live events (SSE), a few JSON endpoints."""
import contextlib
import io
import json
import os
import queue
import subprocess
import sys
import threading
import time
import classify
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))


def make_handler(engine, ident):
    job = IdentJob()
    bus = engine.bus

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json"):
            if not isinstance(body, bytes):
                body = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if not n:
                return {}
            try:
                return json.loads(self.rfile.read(n))
            except ValueError:
                return {}

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in ("/", "/index.html"):
                with open(os.path.join(HERE, "static", "index.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if path == "/api/state":
                return self._send(200, json.dumps(engine.snapshot()))
            if path == "/api/log":
                p = engine.cfg.log_path
                data = open(p, "rb").read() if os.path.exists(p) else b""
                return self._send(200, data, "application/x-ndjson")
            if path == "/api/identify":
                return self._send(200, json.dumps(job.get()))
            if path == "/api/report":
                text = make_report(engine, ident, with_identify="identify=1" in self.path)
                return self._send(200, text, "text/plain; charset=utf-8")
            if path == "/api/export.csv":
                rows = classify.load_log(engine.cfg.log_path)
                return self._send(200, classify.build_csv(rows), "text/csv; charset=utf-8")
            if path == "/favicon.ico":
                return self._send(204, b"", "image/x-icon")
            if path == "/events":
                return self._events()
            self._send(404, json.dumps({"error": "not found"}))

        def _events(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()
            q = bus.subscribe()
            try:
                self.wfile.write(b"data: " + json.dumps(engine.snapshot()).encode() + b"\n\n")
                self.wfile.flush()
                while not engine.stop.is_set():
                    try:
                        ev = q.get(timeout=15)
                        self.wfile.write(b"data: " + json.dumps(ev).encode() + b"\n\n")
                    except queue.Empty:
                        self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                bus.unsubscribe(q)

        def do_POST(self):
            path = self.path.split("?")[0]
            body = self._body()
            if path == "/api/control":
                if body.get("mode") == "lock":
                    engine.set_mode("lock", body.get("idx", 0))
                else:
                    engine.set_mode("sweep")
                return self._send(200, json.dumps({"ok": True, "mode": engine.mode}))
            if path == "/api/clear":
                arch = engine.clear(archive=body.get("archive", True))
                return self._send(200, json.dumps({"ok": True, "archived": arch}))
            if path == "/api/identify":
                return self._send(200, json.dumps(job.start(engine, ident)))
            self._send(404, json.dumps({"error": "not found"}))

    return Handler


class IdentJob:
    """identify.py run as a child process so the page can show progress instead of a silent wait."""

    def __init__(self):
        self.lock = threading.Lock()
        self.proc = None
        self.t0 = 0.0
        self.text = ""
        self.rc = None

    def start(self, engine, ident):
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                return self.status()
            if not ident.get("elements") or ident.get("lat") is None:
                self.proc, self.rc, self.text = None, 2, ("Start the scanner with --elements <catalog> --lat <deg> "
                                                          "--lon <deg> to enable identification.")
                return self.status()
            if not os.path.exists(engine.cfg.log_path):
                self.proc, self.rc, self.text = None, 2, "No detections logged yet."
                return self.status()
            argv = [sys.executable, "-u", os.path.join(HERE, "identify.py"), "--detections", engine.cfg.log_path,
                    "--elements", ident["elements"], "--lat", str(ident["lat"]), "--lon", str(ident["lon"]),
                    "--alt", str(ident.get("alt", 0)), "--top", "4"]
            self.text, self.rc, self.t0 = "", None, time.time()
            self.proc = subprocess.Popen(argv, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, bufsize=1)
            threading.Thread(target=self._read, args=(self.proc,), daemon=True, name="identify").start()
            return self.status()

    def _read(self, proc):
        for line in proc.stdout:
            with self.lock:
                self.text += line
        proc.wait()
        with self.lock:
            self.rc = proc.returncode

    def status(self):
        running = self.proc is not None and self.proc.poll() is None
        return dict(running=running, elapsed=round(time.time() - self.t0, 1) if self.t0 else 0,
                    text=self.text, ok=(self.rc in (0, None)), started=self.proc is not None or self.rc is not None)

    def get(self):
        with self.lock:
            return self.status()


def make_report(engine, ident, with_identify=False):
    rows = classify.load_log(engine.cfg.log_path)
    ident_text = None
    if with_identify:
        r = run_identify(engine, ident)
        ident_text = r["text"]
    return classify.build_report(rows, status=dict(engine.status(), source=engine.src.describe()),
                                 identify_text=ident_text)


def run_identify(engine, ident):
    """Run identify.py over the detection log with the catalog given on the command line."""
    if not ident.get("elements") or ident.get("lat") is None:
        return {"ok": False, "text": "Start the scanner with --elements <catalog> --lat <deg> "
                                     "--lon <deg> to enable identification."}
    if not os.path.exists(engine.cfg.log_path):
        return {"ok": False, "text": "No detections logged yet."}
    try:
        import identify
    except Exception as e:                      # noqa: BLE001
        return {"ok": False, "text": f"identify.py unavailable: {e}"}
    argv = ["--detections", engine.cfg.log_path, "--elements", ident["elements"],
            "--lat", str(ident["lat"]), "--lon", str(ident["lon"]), "--alt", str(ident.get("alt", 0)),
            "--top", "4"]
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            identify.main(argv)
    except SystemExit:
        pass
    except Exception as e:                      # noqa: BLE001
        return {"ok": False, "text": f"identify failed: {type(e).__name__}: {e}\n{err.getvalue()}"}
    return {"ok": True, "text": (out.getvalue() or "(no groups)") + err.getvalue()}


def serve(engine, ident, host="0.0.0.0", port=8080):
    srv = ThreadingHTTPServer((host, port), make_handler(engine, ident))
    srv.daemon_threads = True
    t = threading.Thread(target=srv.serve_forever, daemon=True, name="http")
    t.start()
    return srv
