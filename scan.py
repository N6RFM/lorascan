#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""LoRa band scanner: sweep any band the SDR can receive (default 430-440 MHz), detect, decode, show in a browser.

    python3 scan.py --spy HOST:5555 --gain 10             # Airspy R2 behind a spyserver
    python3 scan.py --radio r2 --gain 15                  # Airspy R2 plugged into this computer
    python3 scan.py --radio mini --gain 15                # Airspy Mini plugged into this computer
    python3 scan.py --radio soapy --soapy-args driver=airspy --gain 15   # through SoapySDR
    python3 scan.py --sim                                       # no hardware, synthetic signals
    python3 scan.py --spy HOST --elements cubesats.json --lat 40.0 --lon -90.0

then open http://<this host>:8080/
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from version import __version__  # noqa: E402
import engine as eng           # noqa: E402
import lora_decode             # noqa: E402
import webui                   # noqa: E402


def parse_sf(s):
    if "-" in s:
        a, b = s.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in s.split(",")]


SOURCES = ("--spy", "--radio", "--sim")


def apply_config(ap, path, argv):
    """Read a settings file (JSON object whose keys are the option names without the dashes, for
    example "spy", "band", "lat") and make its values the defaults.  Anything given on the command
    line still wins.  Returns the names of the settings it applied."""
    try:
        with open(path) as f:
            cfg = json.load(f)
    except OSError as e:
        ap.error("settings file %s: %s" % (path, e.strerror or e))
    except ValueError as e:
        ap.error("settings file %s is not valid JSON: %s" % (path, e))
    if not isinstance(cfg, dict):
        ap.error("settings file %s must be a JSON object, for example {\"spy\": \"10.0.0.2:5555\"}" % path)
    given = [t.split("=")[0] for t in argv if t.startswith("--")]
    out = {}
    for k, v in cfg.items():
        if k.startswith("_"):                       # "_note": a comment
            continue
        opt = "--" + k.lstrip("-").replace("_", "-")
        act = ap._option_string_actions.get(opt)
        if act is None or opt in ("--config", "--version", "--help"):
            ap.error("settings file %s: unknown setting %r (use an option name without the dashes, for example \"band\")" % (path, k))
        if opt in SOURCES and any(x in given for x in SOURCES):
            continue                                # the command line chose the radio
        if opt == "--band":
            if "--band" in given:
                continue
            if isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v):
                v = [v]                             # "band": [435, 437.7]
        out[act.dest] = v
    ap.set_defaults(**out)
    return sorted(out)


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", metavar="FILE",
                    help="settings file (JSON): every option below can be set in it, without the dashes. "
                         "Default: station.json next to scan.py, if it exists. The command line overrides it")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--spy", metavar="HOST[:PORT]", help="spyserver address (default port 5555)")
    src.add_argument("--radio", choices=["airspy", "r2", "mini", "soapy"],
                     help="radio plugged into this computer: r2 / mini / airspy (either, auto-detected) "
                          "through libairspy, or soapy through SoapySDR")
    src.add_argument("--sim", action="store_true", help="built-in simulator")
    ap.add_argument("--fs", type=float, metavar="MSPS",
                    help="native radio sample rate in MS/s (default: R2 2.5, Mini 3). fs/bw must be an integer")
    ap.add_argument("--gain-mode", choices=["sensitivity", "linearity"], default="sensitivity",
                    help="native Airspy gain table for --gain 0-21 (default sensitivity)")
    ap.add_argument("--serial", help="native Airspy serial number (hex), if you have several")
    ap.add_argument("--bias-t", action="store_true", help="power an external LNA from the antenna port (OFF by default)")
    ap.add_argument("--soapy-args", default="driver=airspy", help="SoapySDR device string (default driver=airspy)")
    ap.add_argument("--link-sps", type=float, default=2.5e6, help="max IQ rate your link carries")
    ap.add_argument("--decim", type=int, help="spyserver decimation stage (default: from --link-sps)")
    ap.add_argument("--gain", type=int, help="spyserver gain index")
    ap.add_argument("--format", choices=["int16", "float", "uint8"], default="int16")
    ap.add_argument("--band", type=float, nargs=2, action="append", metavar=("LO", "HI"),
                    help="MHz; repeat for separate ranges, e.g. --band 400 402 --band 430 440 (default 430 440)")
    ap.add_argument("--usable", type=float, default=None, help="usable MHz per slice (default 80%% of the sample rate: 2.0 of 2.5)")
    ap.add_argument("--centers", type=float, nargs="+", help="explicit slice centers in MHz (override plan)")
    ap.add_argument("--dwell", type=float, help="seconds per slice (default 20; 8 in --sim)")
    ap.add_argument("--bw", type=float, nargs="+", default=[62.5, 125.0], help="LoRa bandwidths, kHz")
    ap.add_argument("--sf62", default="8-12", help="SFs for 62.5 kHz, e.g. 8-12 or 8,10")
    ap.add_argument("--sf125", default="8-10", help="SFs for 125 kHz")
    ap.add_argument("--sf250", default="7-10")
    ap.add_argument("--implicit", type=int, metavar="LEN", help="implicit-header packets of LEN bytes")
    ap.add_argument("--max-len", type=int, default=255, metavar="BYTES",
                    help="longest payload to wait for before decoding (default 255)")
    ap.add_argument("--save-iq", metavar="DIR",
                    help="save every detected packet's 2x-oversampled channel IQ (.npy + .json) for offline decoding")
    ap.add_argument("--no-decode", action="store_true")
    ap.add_argument("--invert-iq", action="store_true", help="conjugate IQ (if preambles look like down-chirps)")
    ap.add_argument("--log", default=None, help="log file (default detections.jsonl, or detections-sim.jsonl with --sim)")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--elements", help="orbital elements for identify (TLE text or OMM json/csv)")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--groundtrack", metavar="DIR",
                    help="a N6RFM/groundtrack checkout sharing this radio: the Investigations page then shows pass conflicts "
                         "and keeps the scanner off the radio during its passes")
    ap.add_argument("--groundtrack-stations", nargs="+", metavar="NAME",
                    help="only these groundtrack stations use this radio (default: all, minus satellites whose flowgraph names another radio)")
    ap.add_argument("--park", nargs=2, type=float, metavar=("AZ", "EL"),
                    help="with --groundtrack: park the antenna rotor here after a pass, when nothing else is due (the Investigations page can change it)")
    ap.add_argument("--rotor", action="store_true",
                    help="with --groundtrack: start with 'point the antenna rotor for the scanner's passes' ticked on the Investigations page "
                         "(it uses groundtrack's own rotor code and settings). Without it the box starts unticked; tick it on the page")
    ap.add_argument("--callsign", help="your callsign, pre-fills the SatNOGS DB upload (e.g. N0CALL/5)")
    ap.add_argument("--version", action="version", version="lorascan " + __version__)
    here = os.path.dirname(os.path.abspath(__file__))
    cfg_path = ap.parse_known_args(argv)[0].config or (os.path.join(here, "station.json")
                                                        if os.path.exists(os.path.join(here, "station.json")) else None)
    applied = apply_config(ap, cfg_path, argv) if cfg_path else []
    a = ap.parse_args(argv)
    if sum(bool(x) for x in (a.spy, a.radio, a.sim)) != 1:
        ap.error("choose one radio source: --spy HOST, --radio KIND or --sim (or set \"spy\" / \"radio\" in the settings file)")
    print("lorascan", __version__)
    if cfg_path:
        print("settings from %s: %s" % (os.path.basename(cfg_path), ", ".join(applied) or "none"))

    cfg = eng.Config()
    cfg.usable_hz = (a.usable or 2.0) * 1e6
    bands = a.band or [[430.0, 440.0]]
    if any(lo >= hi for lo, hi in bands):
        ap.error("--band LO must be below HI")
    cfg.band_lo, cfg.band_hi = min(b[0] for b in bands) * 1e6, max(b[1] for b in bands) * 1e6
    cfg.bws = tuple(int(b * 1000) for b in a.bw)
    cfg.sfs = {62500: parse_sf(a.sf62), 125000: parse_sf(a.sf125), 250000: parse_sf(a.sf250)}
    cfg.log_path, cfg.workers = a.log or ("detections-sim.jsonl" if a.sim else "detections.jsonl"), a.workers
    cfg.do_decode = not a.no_decode
    cfg.invert_iq = a.invert_iq
    cfg.decode.update(max_len=a.max_len, save_dir=a.save_iq or "")
    if a.implicit:
        cfg.decode.update(implicit=True, payload_len=a.implicit, code_rate=1, max_len=a.implicit)

    if a.sim:
        import simsource
        cfg.dwell_s = a.dwell or 8.0
        cfg.decode.update(implicit=True, payload_len=16, code_rate=1, max_len=16)
        source = simsource.SimSource(fs=2.5e6)
    elif a.radio:
        import radios
        fs = a.fs * 1e6 if a.fs else None
        try:
            if a.radio == "soapy":
                source = radios.SoapySource(a.soapy_args, fs=fs, gain=a.gain, bias_t=a.bias_t)
            else:
                source = radios.AirspyNative(a.radio if a.radio != "airspy" else "auto", fs=fs, gain=a.gain,
                                             gain_mode=a.gain_mode, serial=a.serial, bias_t=a.bias_t)
            print("opening radio ...")
            print("device info:", source.connect())
            source.start(cfg.band_lo + (cfg.band_hi - cfg.band_lo) / 2)
        except radios.RadioError as e:
            sys.exit("radio: %s" % e)
        print(source.describe())
        if source.fs > 4e6:
            print("WARNING: %.1f MS/s is a lot of work for the detector; expect high CPU load and dropped samples. "
                  "Use 2.5 (R2) or 3 (Mini) MS/s unless you have a reason." % (source.fs / 1e6))
        bad = [bw for bw in (62500, 125000, 250000) if abs(source.fs / bw - round(source.fs / bw)) > 1e-9]
        if bad:
            sys.exit("sample rate %g MS/s is not an integer multiple of LoRa bandwidth %s Hz" % (source.fs / 1e6, bad))
        print("measuring stream rate for 3 s ...")
        got = source.measure_rate(3.0)
        print(f"measured {got/1e6:.3f} MS/s, expected {source.fs/1e6:.3f} MS/s")
        if got and abs(got - source.fs) / source.fs > 0.15:
            print("WARNING: stream rate differs from the expected rate (USB problem or a busy CPU?).")
        cfg.dwell_s = a.dwell or 20.0
    else:
        import spyserver as ss
        host, _, port = a.spy.partition(":")
        fmt = dict(int16=ss.FMT_INT16, float=ss.FMT_FLOAT, uint8=ss.FMT_UINT8)[a.format]
        source = ss.SpyServerSource(host, int(port or 5555), link_max_sps=a.link_sps,
                                    decim_stage=a.decim, gain=a.gain, fmt=fmt)
        print(f"connecting to {host}:{port or 5555} ...")
        info = source.connect()
        print("device info:", info)
        source.start(cfg.band_lo + (cfg.band_hi - cfg.band_lo) / 2)
        print(source.describe())
        if info.get("ForcedIQFormat") not in (0, ss.FMT_INT16, ss.FMT_FLOAT):
            print(f"WARNING: server forces IQ format {info['ForcedIQFormat']}; INT16/FLOAT preferred")
        print("measuring stream rate for 3 s ...")
        got = source.measure_rate(3.0)
        print(f"measured {got/1e6:.3f} MS/s, expected {source.fs/1e6:.3f} MS/s")
        if got and abs(got - source.fs) / source.fs > 0.15:
            print("WARNING: stream rate differs from the expected rate. Check --decim / --link-sps.")
        cfg.dwell_s = a.dwell or 20.0
    cfg.fs = source.fs
    if a.usable is None:
        cfg.usable_hz = 2.0e6 if abs(source.fs - 2.5e6) < 1 else int(0.8 * source.fs / 1e5) * 1e5
    if a.centers:
        cfg.centers = [c * 1e6 for c in a.centers]
    else:
        cfg.centers = []
        for lo, hi in sorted(bands):
            for c in eng.plan_centers(lo * 1e6, hi * 1e6, cfg.usable_hz, cfg.skip_hz):
                if c not in cfg.centers:
                    cfg.centers.append(c)
    print("slices (MHz):", ", ".join(f"{c/1e6:.3f}" for c in cfg.centers))
    if cfg.do_decode and not lora_decode.HAVE_SOFTLORA:
        print("NOTE: softlora not importable -> detection only.  pip install softlora  "
              f"({lora_decode.SOFTLORA_ERR})")

    e = eng.Engine(source, cfg)
    if a.elements:
        import elemage
        e.elem_check = lambda: elemage.assess(a.elements)
        r = e.elements_state()
        print(("" if r["level"] == "ok" else "WARNING: ") + r["text"])
        if r["level"] != "ok":
            print("  refresh: " + elemage.REFRESH_HINT)
    import classify
    import tianqi_id
    classify._tianqi = tianqi_id.Tianqi(a.elements, a.lat, a.lon, a.alt)
    classify._tianqi.seed(classify.load_log(cfg.log_path))
    import re as _re
    serial = a.serial or (_re.search(r"serial=([0-9A-Fa-f]+)", a.soapy_args or "") or [None, None])[1]
    ident = dict(elements=a.elements, lat=a.lat, lon=a.lon, alt=a.alt, callsign=a.callsign, groundtrack=a.groundtrack,
                 groundtrack_stations=a.groundtrack_stations, radio_serial=serial, rotor=a.rotor, park=a.park,
                 soapy_args=(a.soapy_args if a.radio == "soapy" else None))
    webui.serve(e, ident, a.host, a.port)
    print(f"UI: http://{a.host if a.host != '0.0.0.0' else 'localhost'}:{a.port}/   log: {os.path.abspath(cfg.log_path)}")
    e.start()
    try:
        while not e.stop.is_set():
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        e.close()
    if e.stats["last_error"]:
        print("stopped:", e.stats["last_error"])


if __name__ == "__main__":
    main()
