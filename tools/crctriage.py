#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Are the CRC-bad frames really bad?  Decode each saved snippet every plausible way and say which one works.

    .venv/bin/python tools/crctriage.py iq/ --mhz 435.9 437.1                  # snippets of a carrier range
    .venv/bin/python tools/crctriage.py iq/ --since "2026-12-05 16:20" --until "2026-12-05 16:40"
    .venv/bin/python tools/crctriage.py iq/ --since "2026-12-05 16:20" --out rescued.jsonl

For every snippet (the channel the scanner saved with --save-iq) it tries
  * low data rate optimisation (LDRO) off and forced on: a transmitter can force it at any SF (the Tianqi satellites do,
    at SF10/125k) and then the header decodes fine but the payload is wrong, so the frame shows as CRC bad;
  * the same chirp slope read as a narrower SF/BW pair (SF8/62.5k = SF6/31.25k): a wider pair cannot be tried here
    because the snippet only holds the detected bandwidth (the scanner already tries those live);
  * both sync algorithms and a small clock-error grid (a crystal that is a little off; --no-ppm skips it).
Snippets the scanner already decoded with a good CRC are skipped (it reads the detection log to know), so what is
listed is only what the scanner failed on.
Per snippet it prints a verdict: RESCUED (a variant gives a valid CRC), HEADER OK BUT CRC BAD EVERYWHERE (what the header
claims, and the CRC sent against the CRC computed: noise or drift rather than a setting), or NO HEADER (a false or very
weak detection).  A candidate counts only when the CRC is valid.
"""
import argparse
import contextlib
import glob
import io
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import lora_decode  # noqa: E402

ALGS = ["xhonneux", "gr-lora-sdr"]
PPM = [0, -10, 10, -20, 20, -40, 40, -80, 80]


def variants(sf, bw):
    """(sf, bw, label, decimation) pairs the snippet can be read as: as detected, and narrower same-slope aliases."""
    out = [(sf, bw, "as detected", 1)]
    for sf2, bw2 in lora_decode.alias_pairs(sf, bw):
        if bw2 < bw:
            out.append((sf2, bw2, f"alias SF{sf2}/{bw2 / 1e3:g}k", int(round(bw / bw2))))
    return out


def _decimate(y, q):
    if q == 1:
        return y
    from scipy.signal import decimate
    return decimate(y, q, ftype="fir", zero_phase=True).astype(np.complex64)


def _info(best):
    """What a decode attempt shows: CRC state, header contents, CRC sent and computed, SNR."""
    pk = best[0]
    d = dict(crc_ok=bool(pk.crc_valid), alg=best[1], payload=bytes(np.asarray(pk.payload_bytes, dtype=np.uint8)),
             snr=None if getattr(pk, "snr_est", None) is None else float(pk.snr_est))
    try:
        import iqrescue
        d["header"] = iqrescue.header_info(pk)
    except Exception:                                        # noqa: BLE001
        d["header"] = {}
    return d


def run_variants(y, sf, bw, f0, ppm=False, algs=ALGS, decode=None, retime=None):
    """Every (variant, LDRO) decode of one snippet.  Returns [dict(label, ldro, ppm, found, ...)]; `decode` and `retime`
    can be replaced (tests)."""
    decode = decode or _decode
    rows = []
    grid = PPM if ppm else [0]
    for sf2, bw2, label, q in variants(sf, bw):
        yv = _decimate(y, q)
        for ldro in (False, True):
            hit = None
            for p in grid:
                z = (retime or _retime)(yv, p)
                for alg in algs:
                    best = decode(z, sf2, bw2, f0, alg, ldro)
                    if best is not None and (hit is None or (best[0].crc_valid and not hit[0][0].crc_valid)):
                        hit = (best, p)
                    if hit is not None and hit[0][0].crc_valid:
                        break
                if hit is not None and hit[0][0].crc_valid:
                    break
            row = dict(label=label, ldro=ldro, sf=sf2, bw=bw2, found=hit is not None)
            if hit is not None:
                row.update(_info(hit[0]), ppm=hit[1])
            rows.append(row)
    return rows


def _retime(y, ppm):
    import iqrescue
    return iqrescue.retime(y, ppm)


def _decode(z, sf, bw, f0, alg, ldro):
    tried = []
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        if ldro:
            return lora_decode.try_ldro(z, sf, bw, f0, tried, alg)
        best, _ = lora_decode._try(z, sf, bw, f0, {}, [(alg, 8, "hard")], tried, None)
    return best


def verdict(rows):
    """(code, text) for one snippet from run_variants()."""
    for r in rows:
        if r["found"] and r["crc_ok"]:
            how = r["label"] + (", LDRO forced on" if r["ldro"] else ", LDRO off") + (f", clock {r['ppm']:+d} ppm" if r.get("ppm") else "")
            return "rescued", f"RESCUED: valid CRC ({how}); {len(r['payload'])} bytes, {r['alg']}"
    seen = [r for r in rows if r["found"]]
    if seen:
        h = next((r["header"] for r in seen if r["header"].get("len")), seen[0]["header"])
        if h.get("has_crc") is False:
            return "falsehdr", (f"LIKELY FALSE HEADER: it claims {h.get('len')} bytes with no CRC at CR 4/{(h.get('cr') or 0) + 4}; "
                                "real frames from this band all carry a CRC, so this is noise that passed the header check")
        same = Counter((r["header"].get("crc_rx"), r["header"].get("crc_expected")) for r in seen if r["header"].get("crc_rx"))
        txt = (f"HEADER OK BUT CRC BAD EVERYWHERE ({len(seen)} of {len(rows)} variants decoded a header)"
               f"; header says {h.get('len')} bytes, CRC flag {h.get('has_crc')}, CR 4/{(h.get('cr') or 0) + 4}")
        if same:
            (rx, exp), _ = same.most_common(1)[0]
            txt += f"; CRC sent {rx} vs computed {exp}"
        txt += ": no setting or clock correction fixes it; noise or interference (see tools/iqrescue.py for finer timing)"
        return "crcbad", txt
    return "nohdr", "NO HEADER in any variant: a false or very weak detection"


def snippet_time(path):
    import re
    m = re.search(r"(\d{8})T(\d{6})", os.path.basename(path))
    return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc) if m else None


def select(paths, mhz=None, since=None, until=None, limit=None):
    files = []
    for p in paths:
        files += sorted(glob.glob(os.path.join(p, "*.npy"))) if os.path.isdir(p) else [p]
    keep = []
    for p in files:
        try:
            meta = json.load(open(p[:-4] + ".json"))
        except Exception:                                    # noqa: BLE001
            continue
        f0 = float(meta["f_est_hz"])
        t = snippet_time(p)
        if mhz and not (mhz[0] * 1e6 <= f0 <= mhz[1] * 1e6):
            continue
        if t and ((since and t < since) or (until and t > until)):
            continue
        keep.append(p)
    return keep[:limit] if limit else keep


def live_states(log_path):
    """[(epoch, f_hz, state, note)] from the detection log (and nothing else), to know how the scanner saw each snippet."""
    out = []
    try:
        f = open(log_path)
    except OSError:
        return out
    with f:
        for ln in f:
            try:
                r = json.loads(ln)
                out.append((datetime.fromisoformat(r["t"].replace("Z", "+00:00")).timestamp(), float(r["f_hz"]),
                            r.get("state") or "", r.get("note") or ""))
            except (ValueError, KeyError, TypeError):
                continue
    out.sort()
    return out


def live_of(states, t, f0):
    """The log entry for a snippet (time from its name, +-2 s, carrier within 30 kHz) or None."""
    if t is None:
        return None
    import bisect
    ts = t.timestamp()
    i = bisect.bisect_left(states, (ts - 2.0,))
    best = None
    while i < len(states) and states[i][0] <= ts + 2.0:
        if abs(states[i][1] - f0) <= 30e3 and (best is None or abs(states[i][0] - ts) < abs(best[0] - ts)):
            best = states[i]
        i += 1
    return best


def _utc(s):
    return datetime.fromisoformat(s.replace("Z", "")).replace(tzinfo=timezone.utc)


def update_log(log_path, rescued):
    """Rewrite the log entries these frames came from (same time within 2 s, carrier within 30 kHz) as decoded, with the
    rescued payload and a note.  The old log is kept as <log>.bak.  Returns how many entries changed."""
    import shutil
    lines = open(log_path).read().splitlines()
    recs = []
    for ln in lines:
        try:
            recs.append(json.loads(ln))
        except ValueError:
            recs.append(None)
    changed = 0
    for fr in rescued:
        ft = datetime.fromisoformat(fr["t"].replace("Z", "+00:00")).timestamp()
        for r in recs:
            if not r or r.get("state") == "decoded":
                continue
            try:
                rt = datetime.fromisoformat(r["t"].replace("Z", "+00:00")).timestamp()
            except (KeyError, ValueError):
                continue
            if abs(rt - ft) <= 2.0 and abs(float(r["f_hz"]) - fr["f_hz"]) <= 30e3:
                r.update(state="decoded", crc_ok=True, payload_hex=fr["payload_hex"], sf=fr["sf"], bw=fr["bw"], note=fr["note"])
                r["payload_text"] = bytes.fromhex(fr["payload_hex"]).decode("latin-1", "replace")
                changed += 1
                break
    if changed:
        shutil.copyfile(log_path, log_path + ".bak")
        with open(log_path, "w") as f:
            for ln, r in zip(lines, recs):
                f.write((json.dumps(r) if r else ln) + "\n")
    return changed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="snippet .npy files or folders of them")
    ap.add_argument("--mhz", type=float, nargs=2, metavar=("LO", "HI"), help="only snippets whose carrier is in this range")
    ap.add_argument("--since", type=_utc, help="only snippets from this UTC time on, e.g. '2026-12-05 16:20'")
    ap.add_argument("--until", type=_utc, help="only snippets up to this UTC time")
    ap.add_argument("--log", default="detections.jsonl", help="the detection log, to know how the scanner saw each snippet")
    ap.add_argument("--all", action="store_true", help="also decode snippets the scanner already decoded with a good CRC")
    ap.add_argument("--no-ppm", action="store_true", help="skip the clock-error grid (faster)")
    ap.add_argument("--verbose", action="store_true", help="print every variant for every snippet")
    ap.add_argument("--update-log", action="store_true",
                    help="mark the rescued frames as decoded in the detection log (stop the scanner first; old log kept as .bak)")
    ap.add_argument("--limit", type=int, help="only the first N snippets")
    ap.add_argument("--out", help="write the rescued frames to this .jsonl file (detection-log format)")
    a = ap.parse_args(argv)
    if not lora_decode.HAVE_SOFTLORA:
        sys.exit("softlora not importable: run with .venv/bin/python")
    files = select(a.paths, a.mhz, a.since, a.until, a.limit)
    states = live_states(a.log)
    print(f"{len(files)} snippet(s); detection log: {len(states)} entries" if states else
          f"{len(files)} snippet(s); no detection log at {a.log}, so every snippet is decoded")
    tally, how, skipped, rescued = Counter(), Counter(), 0, []
    for i, p in enumerate(files, 1):
        meta = json.load(open(p[:-4] + ".json"))
        sf, bw, f0 = int(meta["sf"]), int(meta["bw"]), float(meta["f_est_hz"])
        t = snippet_time(p)
        live = live_of(states, t, f0)
        if live and live[2] == "decoded" and not a.all:
            skipped += 1
            continue
        y = np.load(p).astype(np.complex64)
        rows = run_variants(y, sf, bw, f0, not a.no_ppm)
        code, text = verdict(rows)
        tally[code] += 1
        ls = f"scanner said: {live[2] or '?'}" if live else "not in the log"
        print(f"[{i}/{len(files)}] {t:%H:%M:%S} UTC  {f0 / 1e6:.4f} MHz  SF{sf}/{bw / 1e3:g}k  ({ls})\n    {text}")
        if code == "rescued":
            r = next(r for r in rows if r["found"] and r["crc_ok"])
            how[(r["label"], r["ldro"], r.get("ppm") or 0)] += 1
            rescued.append(dict(t=t.strftime("%Y-%m-%dT%H:%M:%S.000Z"), f_hz=f0, sf=r["sf"], bw=r["bw"], snr=r.get("snr"),
                                crc_ok=True, payload_hex=r["payload"].hex(), state="decoded",
                                note="rescued offline: " + text.split("(", 1)[1].split(")", 1)[0], source=os.path.basename(p)))
        if a.verbose:
            for r in rows:
                s = "nothing" if not r["found"] else ("CRC OK" if r["crc_ok"] else f"CRC bad, {len(r['payload'])} bytes")
                print(f"      {r['label']:<22} LDRO {'on ' if r['ldro'] else 'off'}  {s}")
    print()
    if skipped:
        print(f"{skipped} snippet(s) skipped: the scanner already decoded them with a good CRC (--all to include)")
    if not tally:
        print("nothing to triage")
        return
    names = dict(rescued="rescued (a variant gives a valid CRC)", crcbad="header ok, CRC bad in every variant",
                 falsehdr="likely false header", nohdr="no header at all")
    print("summary: " + "; ".join(f"{n} {names[k]}" for k, n in sorted(tally.items())))
    if how:
        print("rescued by: " + "; ".join(f"{n} x {lab}{', LDRO on' if ld else ''}{f', {pp:+d} ppm' if pp else ''}"
                                         for (lab, ld, pp), n in how.most_common()))
    if a.out and rescued:
        with open(a.out, "w") as f:
            for r in rescued:
                f.write(json.dumps(r) + "\n")
        print(f"wrote {len(rescued)} rescued frame(s) to {a.out}")
    if a.update_log and rescued:
        n = update_log(a.log, rescued)
        print(f"{n} entr{'y' if n == 1 else 'ies'} in {a.log} now decoded (old log kept as {a.log}.bak)" if n else
              f"no matching entry found in {a.log}; nothing changed")


if __name__ == "__main__":
    main()
