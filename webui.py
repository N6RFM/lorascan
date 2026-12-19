# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Dependency-free web UI server: static page, live events (SSE), a few JSON endpoints."""
import contextlib
import io
import json
from datetime import datetime, timedelta, timezone
import os
import queue
import tempfile
import urllib.request
import subprocess
import sys
import threading
import time
import classify
import elements_src
import shared_elements
import identhint
import known
import satnogs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
SUMMARY_MARK = "=== SUMMARY ==="
MAX_ELEMENTS_BYTES = 64 * 1024 * 1024


def elements_kind(path):
    low = path.lower()
    return "json" if low.endswith(".json") else "csv" if low.endswith(".csv") else "tle"


def sniff_kind(data):
    head = data.lstrip()[:400]
    if head[:1] in (b"[", b"{"):
        return "json"
    if b"OBJECT_NAME" in head and b"," in head:
        return "csv"
    return "tle"


def default_elements_path(engine):
    """Where the elements go when the scanner was started without --elements: active.json next to the log."""
    return os.path.join(os.path.dirname(os.path.abspath(engine.cfg.log_path)), "active.json")


def install_elements(engine, ident, data):
    """Check an elements download or upload, then replace the file the scanner was started with (old one kept as .bak).
    Without --elements the file is active.json next to the log, and the scanner uses it from then on for the Passes page
    and Identify (the live scan itself needs --elements at start)."""
    path = ident.get("elements") or default_elements_path(engine)
    want = elements_kind(path)
    if sniff_kind(data) != want:
        return dict(ok=False, text=f"That file is not {want.upper()} data, but the elements file is {path}. "
                                   f"Give it a {want} file (CelesTrak: GROUP=active&FORMAT={want}).")
    suffix = {"json": ".json", "csv": ".csv", "tle": ".txt"}[want]
    d = os.path.dirname(os.path.abspath(path))
    with tempfile.NamedTemporaryFile(dir=d, suffix=suffix, prefix=".elements-", delete=False) as f:
        f.write(data)
        tmp = f.name
    try:
        from skyfield.api import load
        from retune_scheduler import load_elements
        n = len(load_elements(tmp, load.timescale()))
        if n < 1:
            raise ValueError("no usable objects in the file")
        had = os.path.exists(path)
        if had:
            os.replace(path, path + ".bak")
        os.replace(tmp, path)
        ident["elements"] = path
    except Exception as e:                      # noqa: BLE001
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        return dict(ok=False, text=f"Not installed, the file could not be read: {type(e).__name__}: {e}")
    engine._elem_cache = (0.0, None)            # re-assess the age at the next status
    with contextlib.suppress(Exception):
        classify._tianqi.reload()
    st = engine.elements_state()
    return dict(ok=True, n=n, text=f"Elements installed: {n} objects in {path}" + (f" (old copy kept as {path}.bak). " if had else ". ")
                                   + (st["text"] if st else ""))


def update_elements(engine, ident):
    """Update button: download what is due from the configured sources (elements_src, which keeps to CelesTrak's rules), merge, install.
    Needs a JSON elements file (the default active.json); with a .csv or .txt file there is nothing safe to merge into, so upload one."""
    folder = os.path.dirname(os.path.abspath(engine.cfg.log_path))
    path = ident.get("elements") or default_elements_path(engine)
    if elements_kind(path) != "json":
        return dict(ok=False, text=f"Update elements works on a JSON elements file, but this one is {path}. Start the scanner with "
                                   f"--elements active.json, or upload a file.")
    with _UPDATE_LOCK:
        r = elements_src.refresh(folder, existing_file=path)
    if not r["ok"]:
        return dict(ok=False, text="No elements: " + r["text"] + ". Upload a file, or check the sources.", sources=r["rows"])
    if not any(x.get("new") for x in r["rows"]):
        # nothing new came in: do not rewrite the file (and its .bak) with the same data
        return dict(ok=True, text="Nothing to download yet. " + r["text"] + ".", sources=r["rows"])
    res = install_elements(engine, ident, json.dumps(r["objects"]).encode())
    if res.get("ok"):
        try:
            elements_src.archive_objects(folder, r["objects"])          # a dated copy, for fitting passes with the set nearest in time
        except OSError:
            pass
    res["sources"] = r["rows"]
    res["text"] = (res.get("text") or "").rstrip() + " Sources: " + r["text"] + "."
    return res


_UPDATE_LOCK = threading.Lock()


def make_handler(engine, ident):
    job = IdentJob()
    sjob = SatnogsJob()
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
            if path == "/review":
                with open(os.path.join(HERE, "static", "review.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if path == "/investigate":
                with open(os.path.join(HERE, "static", "investigate.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if path == "/api/beam":
                return self._send(200, json.dumps(beam_json(engine, ident)))
            if path == "/api/investigate":
                from urllib.parse import parse_qs, urlparse
                q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                try:
                    hours = max(1.0, min(float(q.get("hours", 72)), 168.0))
                except ValueError:
                    hours = 72.0
                return self._send(200, json.dumps(investigations_json(engine, ident, hours)))
            if path == "/passes":
                with open(os.path.join(HERE, "static", "passes.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if path == "/api/passes":
                return self._passes()
            if path == "/api/elements/sources":
                folder = os.path.dirname(os.path.abspath(engine.cfg.log_path))
                f = ident.get("elements") or default_elements_path(engine)
                return self._send(200, json.dumps(dict(sources=elements_src.status(folder), presets=elements_src.PRESETS, file=f,
                                                       json_file=elements_kind(f) == "json", shared=shared_elements.describe(),
                                                       file_age_h=round((time.time() - os.path.getmtime(f)) / 3600.0, 2) if os.path.exists(f) else None)))
            if path == "/api/log/range":
                return self._logrange()
            if path.startswith("/api/review/"):
                return self._review(path)
            if path == "/api/state":
                return self._send(200, json.dumps(engine.snapshot()))
            if path == "/api/log":
                p = engine.cfg.log_path
                data = open(p, "rb").read() if os.path.exists(p) else b""
                return self._send(200, data, "application/x-ndjson")
            if path == "/api/identify":
                return self._send(200, json.dumps(job.get()))
            if path == "/api/satnogs":
                return self._send(200, json.dumps(sjob.status(ident)))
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

        def _logrange(self):
            """Detections of a time window read back from the log (and its archives) in the live table's format."""
            import review
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(self.path).query)
            try:
                lo = datetime.fromisoformat(q["from"][0].replace("Z", "")).strftime("%Y-%m-%dT%H:%M:%S")
                hi = datetime.fromisoformat(q["to"][0].replace("Z", "")).strftime("%Y-%m-%dT%H:%M:%S")
                limit = max(1, min(int(q.get("max", ["3000"])[0]), 20000))
            except (KeyError, ValueError) as e:
                return self._send(400, json.dumps({"error": f"need from= and to= as UTC YYYY-MM-DDTHH:MM:SS ({e})"}))
            recs, trunc = review.log_records(engine.cfg.log_path, lo, hi, q.get("crc", ["0"])[0] == "1", limit)
            rows = []
            for i, rec in enumerate(recs):
                try:
                    d = dict(id=-(i + 1), t=datetime.fromisoformat(rec["t"].replace("Z", "+00:00")).timestamp(), iso=rec["t"],
                             f_hz=rec["f_hz"], f_src=rec.get("f_src") or "chan", sf=rec["sf"], bw=rec["bw"],
                             ratio=rec.get("ratio") or 1.0, snr=rec.get("snr"), crc_ok=rec.get("crc_ok"),
                             payload_hex=rec.get("payload_hex"), payload_text=rec.get("payload_text"),
                             state=rec.get("state") or "detected", note=rec.get("note"), history=True)
                    d["who"] = identhint.refine(os.path.dirname(os.path.abspath(engine.cfg.log_path)),
                                                classify.quick_label(d), d)
                    d["norad"] = classify.norad_hint(d)
                except Exception:                                  # noqa: BLE001
                    continue
                rows.append(d)
            return self._send(200, json.dumps(dict(rows=rows, truncated=trunc, n=len(rows))))

        def _passes(self):
            """Upcoming passes of chosen objects over the station, for the Passes page (static/passes.html)."""
            import passes as P
            from datetime import timedelta, timezone
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            path = ident.get("elements")
            if not path and os.path.exists(default_elements_path(engine)):
                path = default_elements_path(engine)
            if not path or ident.get("lat") is None or ident.get("lon") is None:
                why = ("Pass times need your position: start the scanner with --lat and --lon." if ident.get("lat") is None or ident.get("lon") is None
                       else "No orbital elements yet: use Update elements to download them from CelesTrak.")
                return self._send(200, json.dumps(dict(ok=False, error=why)))
            try:
                from skyfield.api import load, wgs84
                from retune_scheduler import load_elements
                mt = os.path.getmtime(path)
                hit = _ELEMS.get(path)
                if not hit or hit[0] != mt:
                    ts = load.timescale()
                    hit = (mt, load_elements(path, ts), ts)
                    _ELEMS[path] = hit
                allsats, ts = hit[1], hit[2]
                hours = max(1.0, min(float(q.get("hours", 24)), 72.0))
                min_el = max(0.0, min(float(q.get("min_el", 5)), 80.0))
                width = max(2.0, min(float(q.get("beam_w", 30)), 180.0))
                beam = None
                if q.get("beam_az") not in (None, "") and q.get("beam_el") not in (None, ""):
                    beam = (float(q["beam_az"]), float(q["beam_el"]))
            except (ValueError, OSError) as e:
                return self._send(200, json.dumps(dict(ok=False, error=f"{type(e).__name__}: {e}")))
            known.ensure()
            labels = {}
            for e in known.KNOWN:
                head = (e.get("note") or "").split(":")[0].split(" (")[0].strip()      # the name, not the evidence in brackets
                ids = e.get("norad", [])
                if len(ids) == 1:                                  # a channel shared by several satellites says nothing about any one of them
                    labels.setdefault(int(ids[0]), head)
            named = set()
            try:
                with open(identify_json_path(engine)) as f:
                    named = {int(g["norad"]) for g in json.load(f)}
            except (OSError, ValueError, KeyError, TypeError):
                pass
            try:                                                   # the satellites on the Investigations page
                tg = investigations(engine, ident)["store"].targets()
                inv = sorted(int(t["norad"]) for t in tg)
                for t in tg:                                       # your own name for it, unless the satellite has a real name or a label of its own
                    if t.get("name") and not labels.get(int(t["norad"])):
                        labels[int(t["norad"])] = str(t["name"])
            except Exception:
                inv = []
            presets = dict(investigate=inv, known=sorted(labels), identified=sorted(named))
            want = set()
            for tok in (q.get("norad") or "").replace(" ", "").split(","):
                if tok.isdigit():
                    want.add(int(tok))
            name = (q.get("name") or "").strip().lower()
            if name:
                want |= {n for n, sat in allsats.items() if name in (sat.name or "").lower()}
            if not want:
                want = set(presets["investigate"])
            sats = {n: allsats[n] for n in want if n in allsats}
            missing = sorted(want - set(sats))
            me = wgs84.latlon(ident["lat"], ident["lon"], ident.get("alt") or 0.0)
            now = datetime.now(timezone.utc)
            step = 10.0
            rows = []
            for r in P.predict(sats, me, now - timedelta(minutes=10), hours, min_el, step_s=step, ts=ts):
                if r["set"] < now:
                    continue                                       # already over
                d = dict(norad=r["norad"], name=r["name"], label=(r["name"] if not P.is_generic_name(r["name"]) else labels.get(r["norad"], "")),
                         rise=r["rise"].isoformat(), peak=r["peak"].isoformat(), set=r["set"].isoformat(),
                         max_el=round(r["max_el"], 1), az=[round(x, 1) for x in r["az"]], dir=r["dir"],
                         age_days=round(r["age_days"], 1), path=r["path"], step=step,
                         best=P.best_pointing(r["path"], step, width))
                if beam:
                    w = P.beam_window(r["path"], step, beam[0], beam[1], width)
                    if w["first"] is not None:
                        w["start"] = (r["rise"] + timedelta(seconds=w["first"] * step)).isoformat()
                        w["end"] = (r["rise"] + timedelta(seconds=w["last"] * step)).isoformat()
                    d["beam"] = w
                rows.append(d)
            return self._send(200, json.dumps(dict(ok=True, now=now.isoformat(), file_age_days=round((time.time() - mt) / 86400.0, 1), station=dict(lat=ident["lat"], lon=ident["lon"], alt=ident.get("alt")),
                                                   elements_days=max([r["age_days"] for r in rows], default=None),
                                                   rows=rows, missing=missing, presets=presets, width=width, min_el=min_el, hours=hours)))

        def _review(self, path):
            import review
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(self.path).query)
            rv = review.Review(os.path.dirname(os.path.abspath(engine.cfg.log_path)))
            try:
                if path == "/api/review/sats":
                    sats = rv.sats()
                    nf = sjob._namefind(engine)                    # loads the SatNOGS DB (cached) as a side effect
                    xc = review.crosscheck(sats, {s["norad"]: s["freqs"] for s in sats}, sjob.db, sjob.tinygs(engine), nf)
                    for s in sats:
                        s["x"] = xc[int(s["norad"])]
                        s["listed"] = s["x"]["listed"]
                    return self._send(200, json.dumps(sats))
                if path == "/api/review/passes":
                    return self._send(200, json.dumps(rv.passes()))
                if path == "/api/review/sat":
                    n = int(q["norad"][0])
                    d = rv.sat(n, with_dets=q.get("dets", ["0"])[0] == "1")
                    d["candidates"] = rv.candidate_passes(n) if q.get("cand", ["0"])[0] == "1" else []
                    return self._send(200, json.dumps(d))
                if path == "/api/review/csv":
                    ns = [int(x) for x in q["norad"][0].split(",") if x]
                    return self._send(200, rv.csv(ns), "text/csv; charset=utf-8")
            except (KeyError, ValueError) as e:
                return self._send(400, json.dumps({"error": str(e)}))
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
            if path == "/api/elements/upload":
                n = int(self.headers.get("Content-Length") or 0)
                if n > MAX_ELEMENTS_BYTES:
                    return self._send(200, json.dumps(dict(ok=False, text="File too large (limit 64 MB).")))
                self._raw_body = self.rfile.read(n)
                body = {}
            else:
                body = self._body()
            if path.startswith("/api/investigate/"):
                o = investigations(engine, ident)
                store, act = o["store"], path.rsplit("/", 1)[1]
                if act == "add":
                    raw_f = body.get("f_mhz")
                    f, f_from = None, ""
                    if raw_f not in (None, ""):
                        try:
                            f = float(str(raw_f).strip())
                            if not 100.0 <= f <= 3000.0:
                                raise ValueError
                            f_from = "typed"
                        except (TypeError, ValueError):
                            return self._send(200, json.dumps(dict(ok=False, error="the channel must be a frequency in MHz, for example 436.55")))
                    r = o["iv"].lookup(body.get("id"), o["folder"])
                    if r.get("error"):
                        return self._send(200, json.dumps(dict(ok=False, error=r["error"])))
                    if f is None and len(r["freqs_mhz"]) == 1:
                        f, f_from = r["freqs_mhz"][0], "satnogs"
                    store.add(r["norad"], r["name"], r["satnogs_id"], f, r["kind"])
                    r["name_from"] = "satnogs" if r["name"] else ""
                    if not r["name"]:                       # SatNOGS may not know a new object: the orbital elements do
                        o["cache"]["t"] = 0.0
                        try:
                            o["plan"]()
                            nm = getattr(o["cache"].get("allsats", {}).get(r["norad"]), "name", "") or ""
                        except Exception:                   # noqa: BLE001
                            nm = ""
                        if nm:
                            r["name"], r["name_from"] = nm, "elements"
                            store.add(r["norad"], nm, r["satnogs_id"], f, r["kind"])
                    r["f_mhz"], r["f_from"] = f, f_from
                    o["cache"]["t"] = 0.0
                    return self._send(200, json.dumps(dict(ok=True, found=r)))
                if act == "remove":
                    store.remove(body.get("norad", 0)); o["cache"]["t"] = 0.0
                elif act == "freq":
                    raw_f = body.get("f_mhz")
                    try:
                        f = float(str(raw_f).strip()) if raw_f not in (None, "") else None
                        if f is not None and not 100.0 <= f <= 3000.0:
                            raise ValueError
                    except (TypeError, ValueError):
                        return self._send(200, json.dumps(dict(ok=False, error="the channel must be a frequency in MHz, for example 436.55")))
                    store.set_freq(body.get("norad", 0), f)
                    return self._send(200, json.dumps(dict(ok=True, f_mhz=f)))
                elif act == "rotortest":
                    return self._send(200, json.dumps(o["ex"].rotor_test()))
                elif act == "park":
                    try:
                        store.set_park(body.get("az"), body.get("el"))
                    except (TypeError, ValueError) as e:
                        return self._send(200, json.dumps(dict(ok=False, error=str(e) or "azimuth and elevation must be numbers")))
                elif act == "parknow":
                    return self._send(200, json.dumps(o["ex"].park_now()))
                elif act == "rotor":
                    store.set_rotor(bool(body.get("on")))
                elif act == "minel":
                    try:
                        store.set_min_el(body.get("min_el", 10)); o["cache"]["t"] = 0.0
                    except (TypeError, ValueError):
                        return self._send(200, json.dumps(dict(ok=False, error="not a number")))
                elif act == "family":
                    path = ident.get("elements") or (default_elements_path(engine) if os.path.exists(default_elements_path(engine)) else "")
                    pre = str(body.get("prefix") or "").strip()
                    if not pre:
                        return self._send(200, json.dumps(dict(ok=False, error="type a launch designator first, for example 2026-257")))
                    fam = o["iv"].family_from_elements(path, pre) if path else []
                    if not fam:
                        return self._send(200, json.dumps(dict(ok=False, error="no %s objects found in the orbital elements (use a JSON elements file, updated on the Passes page)" % pre)))
                    for n, name in fam:
                        store.add(n, name)
                    o["cache"]["t"] = 0.0
                    return self._send(200, json.dumps(dict(ok=True, added=len(fam))))
                elif act == "test":
                    return self._send(200, json.dumps(handover_test(engine, ident)))
                elif act == "decide":
                    store.decide(str(body.get("key") or ""), body.get("who") or "")
                else:
                    return self._send(404, json.dumps(dict(ok=False, error="unknown action")))
                return self._send(200, json.dumps(dict(ok=True)))
            if path == "/api/control":
                if body.get("mode") == "lock":
                    engine.set_mode("lock", body.get("idx", 0))
                else:
                    engine.set_mode("sweep")
                return self._send(200, json.dumps({"ok": True, "mode": engine.mode}))
            if path == "/api/display":
                return self._send(200, json.dumps(dict(ok=True, **engine.set_display(body.get("avg")))))
            if path == "/api/clear":
                arch = engine.clear(archive=body.get("archive", True))
                return self._send(200, json.dumps({"ok": True, "archived": arch}))
            if path == "/api/identify":
                return self._send(200, json.dumps(job.start(engine, ident, refit=body.get("refit") is True)))
            if path == "/api/identify/stop":
                return self._send(200, json.dumps(job.stop()))
            if path == "/api/satnogs/preview":
                return self._send(200, json.dumps(sjob.preview(engine, ident, body.get("callsign"), body.get("only"), body.get("force"))))
            if path == "/api/satnogs/upload":
                if body.get("confirm") is not True:
                    return self._send(200, json.dumps(dict(ok=False, text="Not confirmed.")))
                return self._send(200, json.dumps(sjob.start(engine, ident, body.get("callsign"), body.get("alt"), body.get("only"), body.get("force"))))
            if path == "/api/elements/refresh":
                return self._send(200, json.dumps(update_elements(engine, ident)))
            if path == "/api/elements/sources":
                try:
                    rows = elements_src.save_sources(os.path.dirname(os.path.abspath(engine.cfg.log_path)), self._body().get("sources"))
                except ValueError as e:
                    return self._send(200, json.dumps(dict(ok=False, text=str(e))))
                return self._send(200, json.dumps(dict(ok=True, text=f"Saved {len(rows)} source(s).")))
            if path == "/api/elements/upload":
                return self._send(200, json.dumps(install_elements(engine, ident, self._raw_body)))
            self._send(404, json.dumps({"error": "not found"}))

    return Handler


_ELEMS = {}            # elements path -> (mtime, {norad: EarthSatellite}, timescale), reloaded when the file changes


def identify_json_path(engine):
    return os.path.join(os.path.dirname(os.path.abspath(engine.cfg.log_path)), "identify-last.json")


def ledger_path(engine):
    return os.path.join(os.path.dirname(os.path.abspath(engine.cfg.log_path)), "satnogs-sent.jsonl")


class SatnogsJob:
    """Preview and upload to the SatNOGS DB; the upload runs in a thread so the page can show progress."""

    def __init__(self):
        self.lock = threading.Lock()
        self.thread = None
        self.st = dict(running=False, sent=0, failed=0, total=0, text="", errors=[], stopped=False)
        self.db, self.db_t = None, 0.0

    def _check(self, ident, callsign):
        if ident.get("lat") is None or ident.get("lon") is None:
            raise ValueError("Start the scanner with --lat and --lon: the upload needs your station position.")
        return satnogs.check_callsign(callsign or ident.get("callsign"))

    def _namefind(self, engine):
        """Name lookup over the SatNOGS DB bulk download (cached next to the log), or None if it cannot be loaded."""
        if self.db is None or time.time() - self.db_t > 3600:
            try:
                import satnogs_db
                d = satnogs_db.SatnogsDB(os.path.dirname(os.path.abspath(engine.cfg.log_path)))
                self.db = d if d.load() else None
            except Exception:                                   # noqa: BLE001
                self.db = None
            self.db_t = time.time()
        return satnogs.name_finder(self.db) if self.db is not None else None

    def tinygs(self, engine):
        """The TinyGS satellite list (cached next to the log, reloaded hourly), or None."""
        if getattr(self, "tg", None) is None or time.time() - getattr(self, "tg_t", 0) > 3600:
            try:
                import tinygs_list
                t = tinygs_list.TinyGS(os.path.dirname(os.path.abspath(engine.cfg.log_path)))
                self.tg = t if t.load() else None
            except Exception:                                   # noqa: BLE001
                self.tg = None
            self.tg_t = time.time()
        return self.tg

    def _batches(self, engine, ident, alt=None, only=None, force=None):
        keys = satnogs.load_ledger(ledger_path(engine))
        ids = os.path.join(os.path.dirname(ledger_path(engine)), "satnogs-ids.json")
        b = satnogs.build_batches(identify_json_path(engine), classify._tianqi, keys,
                                  resolver=satnogs.cached_resolver(ids), namefind=self._namefind(engine), alt=alt, force=force)
        if only is not None:                      # the review page: just the satellites ticked there (our NORAD ids)
            only = {int(x) for x in only}
            b = [x for x in b if x["our_norad"] in only]
        return b

    def preview(self, engine, ident, callsign, only=None, force=None):
        try:
            cs = self._check(ident, callsign)
        except ValueError as e:
            return dict(ok=False, text=str(e), n=0)
        batches = self._batches(engine, ident, only=only, force=force)
        text, n = satnogs.preview_text(batches, cs, ident["lat"], ident["lon"], identify_json_path(engine))
        return dict(ok=True, text=text, n=n, callsign=cs, alts=satnogs.alt_choices(batches), held=satnogs.held_back(batches))

    def start(self, engine, ident, callsign, alt=None, only=None, force=None):
        with self.lock:
            if self.thread is not None and self.thread.is_alive():
                return dict(self.st, ok=False, text="An upload is already running.")
            try:
                cs = self._check(ident, callsign)
            except ValueError as e:
                return dict(ok=False, text=str(e))
            batches = self._batches(engine, ident, alt, only, force)
            n = sum(len(b["frames"]) for b in batches)
            if not n:
                return dict(ok=False, text="Nothing new to upload.")
            self.st = dict(running=True, sent=0, failed=0, total=n, text=f"Uploading {n} frame(s) as {cs}…",
                           errors=[], stopped=False)

            def prog(r):
                with self.lock:
                    self.st.update(sent=r["sent"], failed=r["failed"], errors=r["errors"])

            def run():
                r = satnogs.upload(batches, cs, ident["lat"], ident["lon"], ledger_path(engine), progress=prog)
                with self.lock:
                    self.st.update(running=False, sent=r["sent"], failed=r["failed"], errors=r["errors"],
                                   stopped=r["stopped"], text=(
                        f"Sent {r['sent']} of {n} frame(s) to db.satnogs.org." +
                        (f" {r['failed']} failed." if r["failed"] else "") +
                        (" Stopped after repeated failures." if r["stopped"] else "")))

            self.thread = threading.Thread(target=run, daemon=True, name="satnogs")
            self.thread.start()
            return dict(self.st, ok=True)

    def status(self, ident):
        with self.lock:
            return dict(self.st, callsign=ident.get("callsign") or "", lat=ident.get("lat"), lon=ident.get("lon"))


class IdentJob:
    """identify.py run as a child process so the page can show progress instead of a silent wait."""

    def __init__(self):
        self.lock = threading.Lock()
        self.proc = None
        self.t0 = 0.0
        self.text = ""
        self.rc = None
        self.stopped = False

    def stop(self):
        with self.lock:
            p = self.proc
            if p is None or p.poll() is not None:
                return self.status()
            self.stopped = True
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        return self.get()

    def start(self, engine, ident, refit=False):
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                return self.status()
            self.stopped = False
            if not ident.get("elements") or ident.get("lat") is None:
                self.proc, self.rc, self.text = None, 2, ("Start the scanner with --elements <catalog> --lat <deg> "
                                                          "--lon <deg> to enable identification.")
                return self.status()
            if not os.path.exists(engine.cfg.log_path):
                self.proc, self.rc, self.text = None, 2, "No detections logged yet."
                return self.status()
            argv = [sys.executable, "-u", os.path.join(HERE, "identify.py"), "--detections", engine.cfg.log_path,
                    "--elements", ident["elements"], "--lat", str(ident["lat"]), "--lon", str(ident["lon"]),
                    "--alt", str(ident.get("alt", 0)), "--top", "4",
                    "--json", identify_json_path(engine),
                    "--reuse", os.path.join(os.path.dirname(identify_json_path(engine)), "identify-fits.json")]
            if refit:
                argv.append("--refit")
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
        detail, _, summary = self.text.partition(SUMMARY_MARK + "\n")
        return dict(running=running, elapsed=round(time.time() - self.t0, 1) if self.t0 else 0,
                    text=self.text, detail=detail.strip("\n"), summary=summary.strip("\n"),
                    ok=(self.rc in (0, None)), stopped=self.stopped, started=self.proc is not None or self.rc is not None)

    def get(self):
        with self.lock:
            return self.status()


def make_report(engine, ident, with_identify=False):
    rows = classify.load_log(engine.cfg.log_path)
    ident_text = None
    if with_identify:
        r = run_identify(engine, ident)
        ident_text = r["text"].partition(SUMMARY_MARK + "\n")[2] or r["text"]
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
            "--top", "4",
            "--reuse", os.path.join(os.path.dirname(identify_json_path(engine)), "identify-fits.json")]
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            identify.main(argv)
    except SystemExit:
        pass
    except Exception as e:                      # noqa: BLE001
        return {"ok": False, "text": f"identify failed: {type(e).__name__}: {e}\n{err.getvalue()}"}
    return {"ok": True, "text": (out.getvalue() or "(no groups)") + err.getvalue()}


_INV = {}
_INV_LOCK = threading.Lock()


def investigations(engine, ident):
    """The Investigations page's state (store, groundtrack view, pass plan, executor), created once per scanner."""
    with _INV_LOCK:                                         # the scanner and the first web request can arrive together: build it once
        if "o" not in _INV:
            _INV["o"] = _build_investigations(engine, ident)
        return _INV["o"]


def _build_investigations(engine, ident):
    import investigate as iv
    folder = os.path.dirname(os.path.abspath(engine.cfg.log_path))
    store = iv.Store(os.path.join(folder, "investigations.json"))
    gt = iv.Groundtrack(ident.get("groundtrack"), ident.get("radio_serial"), ident.get("groundtrack_stations"))
    cache = dict(t=0.0, rows=[], past=[], hours=0.0, err="", min_el=None)

    def plan(hours=72.0):
        """Passes of the investigation targets (cached for 2 minutes): [dict(norad, name, rise, peak, set, max_el, az, dir, key)]."""
        min_el = store.min_el()
        if time.time() - cache["t"] < 120 and cache["hours"] >= hours and cache["min_el"] == min_el:
            return cache["rows"]
        rows, past, err = [], [], ""
        targets = store.targets()
        try:
            path = ident.get("elements")
            if not path and os.path.exists(default_elements_path(engine)):
                path = default_elements_path(engine)
            if targets and (not path or ident.get("lat") is None or ident.get("lon") is None):
                err = "Pass times need --lat/--lon and orbital elements (--elements, or Update elements on the Passes page)."
            elif targets:
                import passes as P
                from datetime import timezone
                from skyfield.api import load, wgs84
                from retune_scheduler import load_elements
                ts = load.timescale()
                allsats = load_elements(path, ts)
                sats = {t["norad"]: allsats[t["norad"]] for t in targets if t["norad"] in allsats}
                cache.update(allsats=allsats, ts=ts)
                err = "; ".join("NORAD %d is not in the orbital elements" % t["norad"] for t in targets if t["norad"] not in allsats)
                me = wgs84.latlon(ident["lat"], ident["lon"], ident.get("alt") or 0.0)
                cache["me"] = me
                now = datetime.now(timezone.utc)
                for r in P.predict(sats, me, now - timedelta(hours=24), hours + 24, min_el, step_s=0, ts=ts):
                    r["key"] = iv.pass_key(r["norad"], r["rise"])
                    (rows if r["set"] >= now - timedelta(seconds=60) else past).append(r)
        except Exception as e:                              # noqa: BLE001
            err = "%s: %s" % (type(e).__name__, e)
        cache.update(t=time.time(), rows=rows, past=past, hours=hours, err=err, min_el=min_el)
        return rows

    def sat_of(norad):
        s, me, ts = cache.get("allsats", {}).get(norad), cache.get("me"), cache.get("ts")
        return None if s is None or me is None or ts is None else (s, me, ts)

    rotor, rotor_err = None, ""
    if ident.get("groundtrack"):
        try:
            rotor = iv.GroundtrackRotor(ident["groundtrack"], ident.get("groundtrack_stations"))
        except Exception as e:                              # noqa: BLE001
            rotor_err = "%s: %s" % (type(e).__name__, e)
    ex = iv.Executor(engine, store, plan, lambda: gt.passes(include_other=True), rotor=rotor, sat_of=sat_of, rotor_default=bool(ident.get("rotor")), park_default=ident.get("park"))
    ex.start()
    return dict(rotor_err=rotor_err, iv=iv, store=store, gt=gt, plan=plan, ex=ex, cache=cache, folder=folder)


def beam_json(engine, ident):
    """Is the scanner steering the beam?  Small and quick (no pass prediction): the scanner page polls it."""
    o = investigations(engine, ident)
    ex = o["ex"]
    return dict(ok=True, available=ex.rotor is not None, err=o["rotor_err"], on=bool(o["store"].rotor_on(bool(ident.get("rotor")))),
                action=ex.state.get("action", ""), why=ex.state.get("why", ""), rotor=ex.state.get("rotor", ""))


def handover_test(engine, ident):
    """Pretend a groundtrack pass has started: release the radio, check that another program could open it, take it back."""
    import subprocess
    import sys
    t0 = time.time()
    engine.hold(45.0, "test")
    try:
        while not engine.held and time.time() - t0 < 15:
            time.sleep(0.25)
        if not engine.held:
            return dict(ok=False, error="the scanner did not let go of the radio within 15 s")
        args = ident.get("soapy_args")
        if not args:
            return dict(ok=True, probed=False, msg="The scanner released the radio and took it back. (Another program opening it is only checked for SoapySDR radios.)")
        code = "import SoapySDR,sys\nd=SoapySDR.Device(sys.argv[1])\nprint('opened')\n"
        try:
            r = subprocess.run([sys.executable, "-c", code, args], capture_output=True, text=True, timeout=20)
            free, why = r.returncode == 0 and "opened" in r.stdout, (r.stderr or r.stdout).strip()[-200:]
        except Exception as e:                              # noqa: BLE001
            free, why = False, str(e)
        return dict(ok=True, probed=True, free=free, why=why,
                    msg="The radio was free for another program while the scanner held off." if free else "The scanner let go, but another program could not open the radio: " + why)
    finally:
        engine.release()


def investigations_json(engine, ident, hours=72.0):
    o = investigations(engine, ident)
    iv, store, gt = o["iv"], o["store"], o["gt"]
    rows = o["plan"](hours)
    now = datetime.now(timezone.utc)
    gtp = gt.passes(now, hours, include_other=True)     # a pass on the other radio still takes the shared beam
    dec = store.decisions()
    names = {t["norad"]: t for t in store.targets()}
    out = []
    clash = set()                                       # groundtrack passes that overlap a pass of yours
    for r in rows:
        if r["rise"] > now + timedelta(hours=hours):
            continue
        cons = iv.find_conflicts(r["rise"], r["set"], gtp)
        clash.update((c["station"], c["name"], c["aos"]) for c in cons)
        t = names.get(r["norad"], {})
        out.append(dict(key=r["key"], norad=r["norad"], name=t.get("name") or r["name"], f_mhz=t.get("f_mhz"),
                        rise=r["rise"].isoformat(), peak=r["peak"].isoformat(), set=r["set"].isoformat(),
                        max_el=round(r["max_el"], 1), az=[round(x) for x in r["az"]], dir=r["dir"],
                        chosen=dec.get(r["key"], ""), decision=iv.owner(dec.get(r["key"]), cons),
                        conflicts=[dict(station=c["station"], name=c["name"], running=c["running"],
                                        aos=c["aos"].isoformat(), los=c["los"].isoformat()) for c in cons]))
    past = []
    ptargets = {t["norad"]: t for t in store.targets()}
    prow = [r for r in o["cache"]["past"] if r["set"] < now - timedelta(seconds=60) and r["norad"] in ptargets]
    prow.sort(key=lambda r: r["rise"], reverse=True)
    prow = prow[:25]
    hkey = (tuple(r["key"] for r in prow), tuple(sorted((n, t.get("f_mhz")) for n, t in ptargets.items())))
    hc = o["cache"].setdefault("heard", {})
    if hc.get("key") != hkey or time.time() - hc.get("t", 0) > 30:        # parsing the log tail is not free: at most every 30 s
        hc.update(key=hkey, t=time.time(), val=iv.heard(engine.cfg.log_path, prow, {n: t.get("f_mhz") for n, t in ptargets.items()}))
    hd = hc["val"]
    for r in prow:
        b, c = hd.get(r["key"], (0, 0))
        t = ptargets[r["norad"]]
        past.append(dict(key=r["key"], norad=r["norad"], name=t.get("name") or r["name"], rise=r["rise"].isoformat(), set=r["set"].isoformat(),
                         max_el=round(r["max_el"], 1), bursts=b, crc_ok=c))
    return dict(ok=True, targets=[dict(t, name=t.get("name") or getattr(o["cache"].get("allsats", {}).get(t["norad"]), "name", "") or "") for t in store.targets()], passes=out, past=past, min_el=store.min_el(), n_slices=len(engine.centers), rotor_available=o["ex"].rotor is not None, rotor_on=store.rotor_on(bool(ident.get("rotor"))), rotor_err=o["rotor_err"], park=store.park(ident.get("park")), error=o["cache"]["err"],
                groundtrack=dict(configured=gt.configured(), root=gt.root, stations=gt.status(), n_passes=len(gtp),
                                 passes=iv.gt_rows(gtp, clash)),
                executor=o["ex"].state, held=engine.held, mode=engine.mode, hours=hours, now=now.isoformat())



def serve(engine, ident, host="0.0.0.0", port=8080):
    srv = ThreadingHTTPServer((host, port), make_handler(engine, ident))
    srv.daemon_threads = True
    t = threading.Thread(target=srv.serve_forever, daemon=True, name="http")
    t.start()
    try:
        investigations(engine, ident)               # start the radio/beam controller now, not when somebody first opens its page
    except Exception as e:                          # noqa: BLE001
        print("investigations controller not started: %s: %s" % (type(e).__name__, e), file=sys.stderr, flush=True)
    return srv
