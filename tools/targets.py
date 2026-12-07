#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Investigation targets: what you are trying to find out, and how to feed it to groundtrack.

targets.json (copy targets.example.json) is a list; each target is one question about one signal:

    name      short label                            norad    candidate NORAD ids (the objects that might be the transmitter)
    f0_mhz    nominal transmit frequency, MHz        hdr      only frames whose payload starts with this hex (optional)
    span_khz  how far from f0 a burst may be (30)    goal     the question, in words
    note      anything else you want to remember

    python3 tools/targets.py list
    python3 tools/targets.py shim --name 257F --real flowgraphs/record_257f.py      # a script groundtrack can launch
"""
import argparse
import json
import os
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = os.environ.get("LORASCAN_TARGETS", os.path.join(HERE, "..", "targets.json"))


def load(path=None):
    path = path or DEFAULT
    with open(path) as f:
        rows = json.load(f)
    if isinstance(rows, dict):
        rows = rows.get("targets", [])
    out = []
    for r in rows:
        if not isinstance(r, dict) or not r.get("name"):
            continue
        r = dict(r)
        r["norad"] = [int(x) for x in (r.get("norad") if isinstance(r.get("norad"), list) else [r.get("norad")]) if x]
        r.setdefault("span_khz", 30.0)
        out.append(r)
    return out


def find(rows, name):
    for r in rows:
        if r["name"].lower() == str(name).lower():
            return r
    raise SystemExit("no target named %r (have: %s)" % (name, ", ".join(r["name"] for r in rows) or "none"))


SHIM = '''#!/usr/bin/env python3
"""groundtrack script for %(name)s: the lorascan scanner lets go of the radio, then %(real)s runs. Written by lorascan targets.py."""
import sys
sys.path.insert(0, %(tools)r)
import lorascan_hold
sys.exit(lorascan_hold.run(%(real)r, sys.argv[1:]))
'''


def write_shim(target, real, out=None):
    out = out or os.path.join(os.path.dirname(real) or ".", "%s_hold.py" % target["name"].replace(" ", "_"))
    with open(out, "w") as f:
        f.write(SHIM % dict(name=target["name"], real=real, tools=os.path.abspath(HERE)))
    os.chmod(out, os.stat(out).st_mode | stat.S_IXUSR)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--targets", default=DEFAULT)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    s = sub.add_parser("shim", help="write the script groundtrack launches for a target")
    s.add_argument("--name", required=True)
    s.add_argument("--real", required=True, help="the groundtrack flowgraph that records/decodes it (e.g. flowgraphs/record_257f.py)")
    s.add_argument("--out", help="where to write the shim (default: next to --real, NAME_hold.py)")
    a = ap.parse_args(argv)
    rows = load(a.targets)
    if a.cmd == "list":
        for r in rows:
            print("%-8s %9s MHz  hdr=%-10s norad=%s\n         %s" % (r["name"], r.get("f0_mhz", "?"), r.get("hdr") or "-",
                  ",".join(map(str, r["norad"])) or "-", r.get("goal", "")))
        return 0
    t = find(rows, a.name)
    out = write_shim(t, a.real, a.out)
    f_hz = int(round(float(t.get("f0_mhz", 0)) * 1e6))
    print("wrote %s\n\nadd this to the station's satellites.yaml (a record-only satellite: no producer_port/consumer_port):\n" % out)
    print("  - name: %s\n    norad: %s\n    freq_hz: %d\n    script: %s\n    min_elev_deg: 10" % (
        t["name"], (t["norad"] or ["<NORAD>"])[0], f_hz, out))
    print("\nthen plan and approve the passes you want with groundtrack's plan_passes.py (tools/advise.py lists good ones).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
