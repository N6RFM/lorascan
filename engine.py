# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Scan engine: sweep the band slice by slice, detect LoRa, decode, log, publish events.

Threads
  reader   pulls IQ from the source, never blocks on processing; drives the sweep (retunes)
  worker   assembles 1.05 s blocks (50 % overlap), runs the detector, schedules decodes
  decode   pool; softlora decode of one snippet per detection
  status   1 Hz status events

Time: samples are counted per slice segment; the wall time of sample 0 is the minimum over
chunks of (arrival time - samples so far / fs), so network jitter cancels (delay only adds).
Accuracy is therefore the host clock (keep NTP running) plus the constant link latency.
"""
import base64
import collections
import json
import math
import os
import queue
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np

import classify
import identhint
import display
import lora_decode
from version import __version__
from lora_detect import SliceDetector

SKIP_DEFAULT = [(433.050e6, 434.790e6), (438.4375e6, 438.4625e6)]


def plan_centers(lo_hz, hi_hz, usable_hz, skip_hz=SKIP_DEFAULT, overlap_hz=0.1e6):
    """Slice centers that cover [lo, hi] minus the skip list, fewest windows, with some overlap."""
    ranges, cur = [], lo_hz
    for a, b in sorted(skip_hz):
        if b <= lo_hz or a >= hi_hz:
            continue
        if a > cur:
            ranges.append((cur, a))
        cur = max(cur, b)
    if cur < hi_hz:
        ranges.append((cur, hi_hz))
    centers = []
    for a, b in ranges:
        span = b - a
        n = max(1, math.ceil((span - overlap_hz) / (usable_hz - overlap_hz)))
        if n == 1:
            centers.append((a + b) / 2)
        else:
            step = (span - usable_hz) / (n - 1)
            centers += [a + usable_hz / 2 + i * step for i in range(n)]
    return [round(c, -3) for c in centers]


@dataclass
class Config:
    fs: float = 2.5e6
    usable_hz: float = 2.0e6
    centers: list = field(default_factory=list)
    skip_hz: list = field(default_factory=lambda: list(SKIP_DEFAULT))
    band_lo: float = 430e6
    band_hi: float = 440e6
    dwell_s: float = 20.0
    hot_factor: float = 2.0
    hold_max_s: float = 8.0
    retune_discard_s: float = 1.0
    bws: tuple = (62500, 125000)
    sfs: dict = field(default_factory=lambda: {62500: [8, 9, 10, 11, 12], 125000: [8, 9, 10]})
    spacing: float = 0.5
    thr_off: float = 3.5
    min_run: int = 4
    ring_s: float = 7.0
    queue_s: float = 4.0
    decode: dict = field(default_factory=lambda: dict(implicit=False, payload_len=None,
                                                      code_rate=1, max_len=255, chase=True,
                                                      save_dir=""))
    do_decode: bool = True
    workers: int = 2
    log_path: str = "detections.jsonl"
    invert_iq: bool = False


class Bus:
    def __init__(self):
        self.subs, self.lock = set(), threading.Lock()

    def subscribe(self):
        q = queue.Queue(maxsize=1000)
        with self.lock:
            self.subs.add(q)
        return q

    def unsubscribe(self, q):
        with self.lock:
            self.subs.discard(q)

    def publish(self, ev):
        with self.lock:
            subs = list(self.subs)
        for q in subs:
            try:
                q.put_nowait(ev)
            except queue.Full:
                pass


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class Engine:
    def __init__(self, source, cfg, bus=None):
        self.src, self.cfg = source, cfg
        self.bus = bus or Bus()
        self.fs = cfg.fs
        self.det = SliceDetector(cfg.fs, cfg.usable_hz, cfg.bws, cfg.sfs, cfg.skip_hz,
                                 cfg.spacing, cfg.thr_off, cfg.min_run, cfg.workers)
        self.N = self.det.N
        self.hop = self.N // 2
        self.wf_avg = display.KDEFAULT        # averages per waterfall row (display only)
        self.centers = list(cfg.centers)
        self.pool = ThreadPoolExecutor(max_workers=2)
        self.stop = threading.Event()
        self.q = collections.deque()
        self.qcv = threading.Condition()
        self.q_samples = 0
        # sweep state (reader thread)
        self.mode = "sweep"
        self.idx = 0
        self.slice_id = 0
        self.deadline = 0.0
        self.discard_until = 0.0
        self.force_switch = None
        # radio lease: another program (e.g. groundtrack) can ask us to let go of the radio for a while
        self.hold_until = 0.0
        self.hold_by = ""
        self.held = False
        self._reconnect = False                     # set when retuning did not bring the radio back: drop and reopen the connection
        self.radio_seen = None                      # what the server says its center is (spyserver only)
        self._moved_key, self._fix_tries, self._fix_t, self._tune_n = None, 0, 0.0, None
        self.slice_hits = [collections.deque(maxlen=50) for _ in self.centers]
        self.slice_obs_s = [0.0] * len(self.centers)
        self.slice_started = time.time()
        # worker state
        self.seg_idx = 0
        self.abs_n = 0
        self.t0 = float("inf")
        self.ring = collections.deque()
        self.chunks, self.chunks_n, self.blk_abs0 = [], 0, 0
        self.pending = []
        self.pending_n = 0
        # results
        self.dets = collections.OrderedDict()
        self.next_id = 1
        self.lock = threading.RLock()
        self.stats = dict(rx_samples=0, dropped_samples=0, blocks=0, proc_ms=0.0, n_det=0,
                          n_dec=0, n_crc=0, retunes=0, started=time.time(), last_error="")
        self._rx_hist = collections.deque(maxlen=12)
        self.log_lock = threading.Lock()
        self.threads = []

    # ---------------------------------------------------------------- lifecycle
    def start(self):
        for fn in (self._reader, self._worker, self._status):
            t = threading.Thread(target=fn, daemon=True, name=fn.__name__)
            t.start()
            self.threads.append(t)

    def close(self):
        self.stop.set()
        with self.qcv:
            self.qcv.notify_all()
        try:
            self.src.close()
        except Exception:
            pass

    # -------------------------------------------------------------------- sweep
    def set_mode(self, mode, idx=None):
        if mode == "lock" and idx is not None:
            self.mode = "lock"
            self.force_switch = int(idx) % len(self.centers)
        elif mode == "sweep":
            self.mode = "sweep"
            self.deadline = 0.0

    def _dwell(self, idx, now):
        hot = any(now - t < 900 for t in self.slice_hits[idx])
        return self.cfg.dwell_s * (self.cfg.hot_factor if hot else 1.0)

    def _switch(self, idx, now):
        self.idx = idx
        self.slice_id += 1
        c = self.centers[idx]
        self.src.retune(c)
        self._tune_n = getattr(self.src, "sync_n", None)
        self.discard_until = now + self.cfg.retune_discard_s
        self.slice_started = now
        self.deadline = now + self._dwell(idx, now) if self.mode == "sweep" else float("inf")
        self.stats["retunes"] += 1
        self._put(("slice", self.slice_id, c, idx))

    def _put(self, item, n=0):
        with self.qcv:
            self.q.append(item)
            self.q_samples += n
            while self.q_samples > self.cfg.queue_s * self.fs and len(self.q) > 2:
                old = self.q.popleft()
                if old[0] == "data":
                    self.q_samples -= len(old[2])
                    self.stats["dropped_samples"] += len(old[2])
                    if not self.q or self.q[0][0] != "gap":
                        self.q.appendleft(("gap",))
            self.qcv.notify()

    # ------------------------------------------------------------- radio lease
    def hold(self, lease_s=120.0, by=""):
        """Ask the scanner to release the radio. The request lapses after lease_s unless it is renewed, so a program that
        dies cannot leave the scanner locked out; call again (or hold(0) / release()) to renew or end it."""
        if lease_s <= 0:
            return self.release()
        self.hold_until = time.time() + float(lease_s)
        self.hold_by = by or self.hold_by
        return self.hold_state()

    def set_display(self, avg=None):
        """Waterfall smoothing: how many short FFTs make one row.  Display only."""
        if avg is not None:
            self.wf_avg = display.clamp_avg(avg)
        return dict(avg=self.wf_avg)

    def release(self):
        self.hold_until = 0.0
        self.hold_by = ""
        return self.hold_state()

    def hold_wanted(self):
        return time.time() < self.hold_until

    def hold_state(self):
        return dict(held=self.held, wanted=self.hold_wanted(), by=self.hold_by,
                    seconds_left=max(0.0, self.hold_until - time.time()))

    def _wait_released(self):
        """Radio is closed: wait here until nobody wants it any more."""
        while not self.stop.is_set() and self.hold_wanted():
            self.stop.wait(0.5)

    def _radio_log(self, msg):
        print(time.strftime("%H:%M:%S"), "radio:", msg, file=sys.stderr, flush=True)

    def _reopen(self, center):
        """Open the radio again after a hold, retrying while the other program is still letting go of it."""
        while not self.stop.is_set():
            if self.hold_wanted():                      # asked again while we were reopening
                return False
            try:
                fs = self.src.start(center)
                if abs(fs - self.fs) > 1.0:
                    raise RuntimeError(f"source fs {fs} != configured fs {self.fs}")
                return True
            except Exception as e:                      # noqa: BLE001
                self.stats["last_error"] = f"reopen: {type(e).__name__}: {e}"
                self._radio_log(f"reopen failed, retrying in 5 s: {type(e).__name__}")
                try:
                    self.src.release()
                except Exception:                       # noqa: BLE001
                    pass
                self.stop.wait(5.0)
        return False

    def _reader(self):
        try:
            c0 = self.centers[0]
            fs = self.src.start(c0)
            if abs(fs - self.fs) > 1.0:
                raise RuntimeError(f"source fs {fs} != configured fs {self.fs}")
            self._switch(0, time.time())
            while not self.stop.is_set():
                self._stream()
                if self.stop.is_set() or not (self.hold_wanted() or self._reconnect):
                    break
                # someone asked for the radio: let go of it, wait, take it back
                self.src.release()
                self.held = True
                self._radio_log("reconnecting: the radio did not come back to our frequency" if self._reconnect
                                else f"released for {self.hold_by or 'another program'}")
                self._put(("gap",))
                self.bus.publish(dict(type="hold", held=True, by=self.hold_by))
                self._wait_released()
                if self.stop.is_set():
                    break
                while not self.stop.is_set():
                    if self._reopen(self.centers[self.idx]):
                        break
                    if self.hold_wanted():              # re-asked: back to waiting
                        self._wait_released()
                self.held = False
                self._reconnect, self._moved_key, self._fix_tries, self._tune_n = False, None, 0, None
                self._radio_log("radio reopened")
                self.stats["last_error"] = ""
                self.stats["rx_samples"] = 0
                self._rx_hist.clear()
                self._switch(self.idx, time.time())
                self.bus.publish(dict(type="hold", held=False, by=""))
        except Exception as e:                      # noqa: BLE001
            self.stats["last_error"] = f"reader: {type(e).__name__}: {e}"
            self.bus.publish(dict(type="error", msg=self.stats["last_error"]))
        finally:
            self.stop.set()
            with self.qcv:
                self.qcv.notify_all()

    def _stream(self):
        """Pull blocks from the radio until it stops or someone asks for it."""
        for chunk in self.src.blocks():
            if self.stop.is_set() or self.hold_wanted() or self._reconnect:
                break
            now = time.time()
            self.stats["rx_samples"] += len(chunk)
            self._rx_hist.append((now, self.stats["rx_samples"]))
            if self.force_switch is not None:
                i, self.force_switch = self.force_switch, None
                if i != self.idx:
                    self._switch(i, now)
            elif self.mode == "sweep" and now >= self.deadline and len(self.centers) > 1:
                holding = self.pending_n > 0 and now < self.deadline + self.cfg.hold_max_s
                if not holding:
                    self._switch((self.idx + 1) % len(self.centers), now)
            if now < self.discard_until:
                continue
            self._check_radio(now)
            if now < self.discard_until:                # a fresh tune was just sent: skip the samples until it settles
                continue
            if self.cfg.invert_iq:
                chunk = np.conj(chunk)
            self._put(("data", self.slice_id, chunk, now), len(chunk))

    def _check_radio(self, now):
        """Does the server say the radio is where we asked?  Another program (a groundtrack flowgraph) can leave the hardware
        tuned elsewhere while the data keeps our label; say so, and ask again (three tries, 5 s apart) instead of labelling
        wrong data.  Only a SpyServer source reports this."""
        get = getattr(self.src, "sync", None)
        s = get() if get else None
        if not s:
            return
        if self._tune_n is None or s.get("n") is None or s["n"] <= self._tune_n:
            return                                  # the server has not answered our last tune: its old report says nothing
        self.radio_seen = s
        want = self.centers[self.idx]
        off_iq = abs(s["iq_center"] - want) > 10e3
        off_dev = s.get("stage") == 0 and abs(s["device_center"] - s["iq_center"]) > 10e3
        if not (off_iq or off_dev):
            self._moved_key, self._fix_tries = None, 0
            return
        key = (s["device_center"], s["iq_center"], s["can_control"])
        if self._moved_key != key:
            self._moved_key = key
            self._radio_log("server says device center %.3f MHz, IQ center %.3f MHz, control %d; we asked %.3f MHz"
                            % (s["device_center"] / 1e6, s["iq_center"] / 1e6, s["can_control"], want / 1e6))
        if self._fix_tries < 3 and now - self._fix_t >= 5.0:
            self._fix_tries += 1
            self._fix_t = now
            self._radio_log("asking for %.3f MHz again (try %d of 3)" % (want / 1e6, self._fix_tries))
            self.src.retune(want)
            self._tune_n = getattr(self.src, "sync_n", None)
            self.discard_until = now + self.cfg.retune_discard_s
        elif self._fix_tries >= 3 and now - self._fix_t >= 30.0:
            self._radio_log("still not on %.3f MHz after 3 tries: dropping the connection and opening it again" % (want / 1e6))
            self._reconnect = True                  # the reader lets go of the radio and reopens it

    # ------------------------------------------------------------------- worker
    def _reset_segment(self, flush=True):
        if flush:
            self._flush_pending()
        self.abs_n, self.t0 = 0, float("inf")
        self.ring.clear()
        self.chunks, self.chunks_n, self.blk_abs0 = [], 0, 0

    def _worker(self):
        slice_id, center = None, self.centers[0]
        while not self.stop.is_set():
            with self.qcv:
                while not self.q and not self.stop.is_set():
                    self.qcv.wait(0.5)
                if not self.q:
                    continue
                item = self.q.popleft()
                if item[0] == "data":
                    self.q_samples -= len(item[2])
            kind = item[0]
            try:
                if kind == "slice":
                    self._reset_segment()
                    slice_id, center, self.seg_idx = item[1], item[2], item[3]
                    self.bus.publish(dict(type="slice", center=center, idx=self.seg_idx))
                elif kind == "gap":
                    self._reset_segment()
                elif kind == "data" and item[1] == slice_id:
                    self._on_chunk(item[2], item[3], center)
            except Exception as e:                  # noqa: BLE001
                self.stats["last_error"] = f"worker: {type(e).__name__}: {e}"
                self.bus.publish(dict(type="error", msg=self.stats["last_error"]))

    def t_abs(self, sample_idx):
        return self.t0 + sample_idx / self.fs

    def _on_chunk(self, chunk, arrival, center):
        start = self.abs_n
        self.abs_n += len(chunk)
        self.t0 = min(self.t0, arrival - self.abs_n / self.fs)
        self.ring.append((start, chunk))
        ring_max = int(self.cfg.ring_s * self.fs)
        while self.ring and self.abs_n - self.ring[0][0] > ring_max + len(self.ring[0][1]):
            self.ring.popleft()
        self.chunks.append(chunk)
        self.chunks_n += len(chunk)
        while self.chunks_n >= self.N:
            arr = np.concatenate(self.chunks)
            block = arr[:self.N]
            rest = arr[self.hop:]
            self._process_block(block, self.blk_abs0, center)
            self.blk_abs0 += self.hop
            self.chunks, self.chunks_n = [rest], len(rest)
        self._service_pending()

    def _process_block(self, block, abs0, center):
        t = time.time()
        _row, hits = self.det.process(block, center)
        ms = (time.time() - t) * 1000
        self.stats["blocks"] += 1
        self.stats["proc_ms"] = 0.7 * self.stats["proc_ms"] + 0.3 * ms if self.stats["blocks"] > 1 else ms
        self.slice_obs_s[self.seg_idx] += (self.hop if abs0 else self.N) / self.fs
        self.bus.publish(dict(type="spec", c=center, fs=self.fs, usable=self.cfg.usable_hz,
                              row=base64.b64encode(display.psd_row(block, self.wf_avg).tobytes()).decode()))
        for h in hits:
            self._on_hit(h, abs0, center)

    # -------------------------------------------------------------- detections
    def _on_hit(self, h, abs0, center):
        bw, sf = h["bw"], h["sf"]
        if h["t_off_s"] >= self.hop / self.fs:
            return                       # starts in the second half: the next block owns it
        M = 1 << sf
        symlen = M * self.fs / bw
        T = M / bw
        start_abs = abs0 + int(round(h["t_off_s"] * self.fs))
        t_start = self.t_abs(start_abs)
        win_syms = lora_decode.window_symbols(sf, bw, self.cfg.decode.get("max_len", 255),
                                              bool(self.cfg.decode.get("implicit")))
        # the ring buffer only holds ring_s seconds: very long packets (SF11-12 at 62.5 kHz) are cut
        win_syms = min(win_syms, max(12.0, (self.cfg.ring_s - 1.5) / T))
        air_s = win_syms * T
        with self.lock:
            for d in list(self.dets.values())[-200:]:
                if abs(d["f_hz"] - h["f_hz"]) < bw and (
                        abs(d["t"] - t_start) < 8 * T or d["t"] - 0.2 <= t_start <= d["t"] + d["air_s"]):
                    if h["f_src"] == "sfd" and d["f_src"] == "chan" and d["state"] == "detected":
                        d.update(f_hz=h["f_hz"], f_src="sfd", cfo_hz=h["cfo_hz"],
                                 ratio=round(max(d["ratio"], h["ratio"]), 1))
                        self.bus.publish(dict(type="detection", det=self._pub(d)))
                    return                           # same packet (or its data section)
            did = self.next_id
            self.next_id += 1
            d = dict(id=did, t=t_start, iso=iso(t_start), f_hz=h["f_hz"], f_src=h["f_src"], sf=sf,
                     bw=bw, ratio=round(h["ratio"], 1), nwin=h["nwin"], cfo_hz=h["cfo_hz"],
                     slice_center=center, air_s=air_s, state="detected",
                     preamble_win=h["nwin"])
            self.dets[did] = d
            while len(self.dets) > 1000:
                self.dets.popitem(last=False)
            self.stats["n_det"] += 1
            self.slice_hits[self.seg_idx].append(t_start)
        self.bus.publish(dict(type="detection", det=self._pub(d)))
        job = dict(det=d, a=int(start_abs - 4 * symlen), b=int(start_abs + win_syms * symlen),
                   center=center, born=time.time())
        if self.cfg.do_decode:
            self.pending.append(job)
            self.pending_n = len(self.pending)
        else:
            self._finish(d, None)

    def _pub(self, d):
        out = {k: v for k, v in d.items() if k not in ("payload_bytes",)}
        try:
            out["who"] = identhint.refine(os.path.dirname(os.path.abspath(self.cfg.log_path)),
                                          classify.quick_label(d), d)
        except Exception:                                   # noqa: BLE001
            out["who"] = ""
        try:
            out["norad"] = classify.norad_hint(d)
        except Exception:                                   # noqa: BLE001
            out["norad"] = []
        return out

    def clear(self, archive=True):
        """Forget the displayed detections and counters.  The log is renamed (never deleted) so nothing
        is lost; a fresh log starts.  Returns the archive path or None."""
        arch = None
        with self.log_lock:
            p = self.cfg.log_path
            if archive and os.path.exists(p) and os.path.getsize(p):
                base, ext = os.path.splitext(p)
                arch = "%s-%s%s" % (base, datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"), ext)
                try:
                    os.replace(p, arch)
                except OSError as ex:
                    self.stats["last_error"] = "clear: %s" % ex
                    arch = None
        with self.lock:
            self.dets.clear()
            for k in ("n_det", "n_dec", "n_crc"):
                self.stats[k] = 0
        self.bus.publish(self.snapshot())
        return arch

    def _snippet(self, a, b):
        parts = []
        for s, arr in self.ring:
            e = s + len(arr)
            if e <= a or s >= b:
                continue
            parts.append(arr[max(a, s) - s:min(b, e) - s])
        return np.concatenate(parts) if parts else None

    def _service_pending(self):
        keep = []
        for job in self.pending:
            if job["b"] <= self.abs_n:
                self._submit(job)
            elif time.time() - job["born"] > job["det"]["air_s"] + 6.0:
                job["b"] = self.abs_n
                self._submit(job, truncated=True)
            else:
                keep.append(job)
        self.pending = keep
        self.pending_n = len(keep)

    def _flush_pending(self):
        for job in self.pending:
            job["b"] = min(job["b"], self.abs_n)
            self._submit(job, truncated=True)
        self.pending, self.pending_n = [], 0

    def _submit(self, job, truncated=False):
        iq = self._snippet(job["a"], job["b"])
        d = job["det"]
        if iq is None or len(iq) < 6 * (1 << d["sf"]) * self.fs / d["bw"]:
            d["state"] = "truncated"
            self._finish(d, None)
            return
        d["state"] = "decoding"
        self.bus.publish(dict(type="detection", det=self._pub(d)))
        self.pool.submit(self._decode_job, d, iq.copy(), job["center"], truncated)

    def _decode_job(self, d, iq, center, truncated):
        opts = dict(self.cfg.decode, tag="%04d_%s" % (d["id"], d["iso"].replace(":", "").replace("-", "")[:15]))
        res = lora_decode.decode(iq, self.fs, center, d["f_hz"], d["sf"], d["bw"], opts)
        self._finish(d, res, truncated)

    def _finish(self, d, res, truncated=False):
        if res is not None:
            d["tried"] = res.get("tried")
            d["decode_ms"] = res.get("ms")
            if res.get("error"):
                d["error"] = res["error"]
                d["state"] = "no_decode" if d["state"] != "truncated" else d["state"]
            elif res["decoded"]:
                d.update(payload_hex=res["payload_hex"], payload_text=res["payload_text"],
                         crc_ok=res["crc_ok"], snr=res.get("snr"), sync=res.get("sync"))
                if res.get("f_hz"):
                    d["f_hz"], d["f_src"] = res["f_hz"], "decode"
                if (res.get("sf"), res.get("bw")) not in ((None, None), (d["sf"], d["bw"])):
                    d["note"] = "same-slope alias: detected SF%d/%dk, decoded SF%d/%dk" % (
                        d["sf"], d["bw"] // 1000, res["sf"], res["bw"] // 1000)
                    d["sf"], d["bw"] = res["sf"], res["bw"]
                if res.get("ldro"):
                    d["note"] = "LDRO on (low data rate optimisation)"
                if res.get("ppm"):
                    d["note"] = "CRC ok after a %+d ppm clock correction%s (transmitter clock off)" % (
                        res["ppm"], " with LDRO on" if res.get("ldro") else "")
                if res.get("drift_hz_s"):
                    d["note"] = "CRC ok after removing a %+d Hz/s carrier drift (Doppler rate)" % res["drift_hz_s"]
                d["state"] = "decoded" if res["crc_ok"] else "crc_bad"
                self.stats["n_dec"] += 1
                self.stats["n_crc"] += 1 if res["crc_ok"] else 0
            else:
                d["state"] = "no_decode"
        if truncated and d["state"] in ("no_decode", "crc_bad"):
            d["note"] = "snippet truncated (slice changed)"
        self.bus.publish(dict(type="detection", det=self._pub(d)))
        self._log(d)

    def _log(self, d):
        rec = dict(t=d["iso"], f_hz=round(d["f_hz"], 1), sf=d["sf"], bw=d["bw"], snr=d.get("snr"),
                   crc_ok=d.get("crc_ok"), payload_hex=d.get("payload_hex"),
                   payload_text=d.get("payload_text"), id=d["id"], f_src=d["f_src"],
                   ratio=d["ratio"], state=d["state"], slice_center_hz=d["slice_center"],
                   tried=d.get("tried"), note=d.get("note") or d.get("error"))
        try:
            with self.log_lock, open(self.cfg.log_path, "a") as f:
                f.write(json.dumps(rec) + "\n")
        except OSError as e:
            self.stats["last_error"] = f"log: {e}"

    # -------------------------------------------------------------------- status
    def rx_rate(self):
        h = self._rx_hist
        if len(h) < 2:
            return 0.0
        (t0, n0), (t1, n1) = h[0], h[-1]
        return (n1 - n0) / (t1 - t0) if t1 > t0 else 0.0

    elem_check = None          # set by scan.py: callable returning elemage.assess(...)
    _elem_cache = (0.0, None)

    def elements_state(self):
        """Age of the orbital elements, re-assessed every ten minutes (they age while the scanner runs)."""
        if self.elem_check is None:
            return None
        t, v = self._elem_cache
        if time.time() - t > 600.0:
            try:
                v = self.elem_check()
            except Exception as e:                 # noqa: BLE001
                v = dict(level="warn", days=None, n=0, text=f"elements check failed: {e}")
            self._elem_cache = (time.time(), v)
        return v

    def status(self):
        now = time.time()
        hop_s = self.hop / self.fs
        return dict(
            type="status", mode=self.mode, idx=self.idx, center=self.centers[self.idx],
            remaining=max(0.0, self.deadline - now) if self.deadline != float("inf") else None,
            rx_sps=self.rx_rate(), fs=self.fs, queue_s=self.q_samples / self.fs,
            dropped_s=self.stats["dropped_samples"] / self.fs, proc_ms=self.stats["proc_ms"],
            load=self.stats["proc_ms"] / 1000 / hop_s, pending=self.pending_n,
            n_det=self.stats["n_det"], n_dec=self.stats["n_dec"], n_crc=self.stats["n_crc"],
            retunes=self.stats["retunes"], uptime=now - self.stats["started"],
            error=self.stats["last_error"], elements=self.elements_state(), held=self.held, radio=self.radio_seen,
            slices=[dict(center=c, obs_s=round(self.slice_obs_s[i], 1), hits=len(self.slice_hits[i]))
                    for i, c in enumerate(self.centers)])

    def _status(self):
        last_hb = 0.0
        while not self.stop.wait(1.0):
            st = self.status()
            self.bus.publish(st)
            if time.time() - last_hb >= 60.0:
                last_hb = time.time()
                self._heartbeat(st)

    def _heartbeat(self, st):
        """One line a minute: proves the scanner was running and keeping up at that moment."""
        base, _ = os.path.splitext(self.cfg.log_path)
        rs = st.get("radio")
        line = "%s center=%.3f load=%.2f rx_msps=%.2f dropped_s=%.1f det=%d crc=%d%s%s\n" % (
            iso(time.time())[:19] + "Z", st["center"] / 1e6, st["load"], st["rx_sps"] / 1e6,
            st["dropped_s"], st["n_det"], st["n_crc"],
            " devc=%.3f ctl=%d" % (rs["device_center"] / 1e6, rs["can_control"]) if rs else "",
            " HELD" if st.get("held") else "")
        el = st.get("elements")
        if el and el.get("days") is not None:
            line = line.rstrip("\n") + " elements_age=%.1fd%s\n" % (
                el["days"], "" if el["level"] == "ok" else " " + el["level"].upper())
        try:
            with open(base + "-heartbeat.log", "a") as f:
                f.write(line)
        except OSError:
            pass

    def snapshot(self):
        with self.lock:
            dets = [self._pub(d) for d in list(self.dets.values())[-300:]]
        c = self.cfg
        return dict(type="snapshot", dets=dets, status=self.status(), softlora=lora_decode.HAVE_SOFTLORA,
                    softlora_err=lora_decode.SOFTLORA_ERR, source=self.src.describe(),
                    cfg=dict(wf_avg=self.wf_avg, version=__version__, band_lo=c.band_lo, band_hi=c.band_hi, usable=c.usable_hz, fs=self.fs,
                             skip=c.skip_hz, centers=self.centers, bws=list(c.bws),
                             sfs={str(k): v for k, v in c.sfs.items()}, dwell=c.dwell_s,
                             log=os.path.abspath(c.log_path)))
