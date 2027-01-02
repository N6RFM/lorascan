# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Work out what the logged detections are, without needing any catalog.

* cluster detections by frequency (one cluster is usually one transmitter, Doppler spans ~+-10 kHz)
* fingerprint each payload (frame family) and decode the known "CSTP" telemetry layout
* compare cluster frequencies with channels other people have reported (hints, not proof)
* build one plain-text report that is easy to copy and paste for further analysis

The channel table is community-reported (SatNOGS DB, libre.space forum, TinyGS).  A match is a lead to
check, never an identification.  identify.py (Doppler fit against orbital elements) is the evidence.
"""
import json
import os
import re
import struct
from datetime import datetime, timezone
from version import __version__
import known
import tianqi_id

_tianqi = tianqi_id.Tianqi()      # scan.py replaces it with one that has elements and a station

DOPPLER_TOL_HZ = 12000.0        # +-10 kHz Doppler at 437 MHz plus receiver error

# (nominal MHz, bandwidth kHz or None for any, label, where it was reported)
KNOWN_CHANNELS = [
    (436.734, 62.5, "CSTP-4.1", "TinyGS / libre.space"),
    (437.162, 62.5, "CSTP-4.x", "libre.space / SatNOGS DB"),
    (437.246, 62.5, "CSTP-4.x", "libre.space"),
    (437.326, 62.5, "CSTP-4.4", "libre.space"),
    (437.485, 62.5, "CSTP-2.1", "libre.space"),
    (437.785, 62.5, "Polytech Universe-4", "libre.space"),
    (437.885, 62.5, "Polytech Universe-5", "libre.space"),
    (436.805, 62.5, "Vladivostok-1 (unconfirmed)", "libre.space"),
    (436.500, 250, "seen: Norby-2 (57179)", "Doppler fit; SatNOGS DB SF10/250k"),
    (436.703, 250, "LoRa 250k BRK frames: SatNOGS lists Norby (46494) here, not fitted", "SatNOGS DB"),
    (437.985, 62.5, "CSTP-2.11", "SatNOGS DB"),
    (437.400, 125.0, "PROVES (Atlas/Alcyone/Electra)", "TinyGS"),
    (400.265, 125.0, "Tianqi constellation (LoRa SF10/125k, LDRO on)", "TinyGS"),
    # seen by this scanner and matched by Doppler fit (identify.py) on 2026-12-04; one station, a few passes:
    # leads to check, not an identification, and the same channel can carry more than one satellite
    (436.270, 62.5, "CSTP-1.2 (57186, 2023-091W): 68-byte beacons confirmed by Doppler fit and daily reboot, Jan 2027", "Doppler fit + TinyGS"),
    (436.076, 62.5, "seen: CSTP-1.1 (57202) 68-byte beacons (2023 clock); AF (67277) 130-byte frames share the channel", "Doppler fit"),
    (437.321, 62.5, "seen: CSTP-4.1 (2025-155V, 64895) 68-byte beacons", "Doppler fit"),
    (436.550, 62.5, "Polytech Universe-3 (57191): 68-byte beacons confirmed by power-on, 31 Dec 2026; also 2026-257H (101395) 130-byte frames", "Doppler fit"),
    (436.905, 62.5, "seen: 2024-199AU (61777, tag PV5 frames) / 2026-257F (101393, CSTP frames)", "Doppler fit"),
    (436.815, 62.5, "seen: 2025-313AA (67272)", "Doppler fit"),
    (436.995, 62.5, "seen: 2025-313V (67267)", "Doppler fit"),
    (437.055, 62.5, "seen: 2024-199AS (61775)", "Doppler fit"),
    (437.580, 62.5, "seen: 2026-257G (101394)", "Doppler fit"),
    (437.890, 62.5, "seen: 2026-257D (101391); also a 2024-199 beacon (power-on 06:17:53 UTC, 5 Nov 2024) that is not Polytech Universe-5 (power-on 04:43)", "Doppler fit"),
    # TinyGS surveillance entries (no NORAD id yet; names stay until a formal id exists), listed 2026-12-05.  They are
    # placeholders for frames without orbital elements, so they are matched by channel only.  Bandwidth None = not
    # known (any); the Surv_CSTP ones carry CSTP frames, which this scanner hears as SF8/62.5k.
    (436.905, 62.5, "2026-257F (101393; TinyGS Surv_CSTP_261114_A, boots Sat 02:19, F's slot)", "TinyGS uptime"),
    (437.200, 62.5, "TinyGS Surv_CSTP_261114_B", "TinyGS surveillance"),
    (435.050, 62.5, "2025-313AF Vladivostok-2 beacon (67277; shared with the first-byte 35 frames of CSTP-1.1, 57202; TinyGS Surv_CSTP_261114_C, power-on 2025-313, boot Sun 27 Dec 16:31; power-on 28 Dec 2025 16:16 = the 435.05 beacon CSV)", "total-uptime power-on + beaconfit"),
    (435.140, 62.5, "2025-313AE VM-3.1 beacon (67276; TinyGS Surv_CSTP_261114_D, same channel as the AE group)", "TinyGS uptime + beaconfit"),
    (436.240, None, "TinyGS VM-3.1 (2 TX)", "TinyGS surveillance"),
    (435.250, None, "TinyGS Surve-260827-K4KDR = SURV-251c = Polytech Universe-4 (61747)", "TinyGS surveillance"),
    (437.360, None, "TinyGS AstroLine-3 (2 TX), second TX = Surve-250803-K4KDR (SF9, 250k)", "TinyGS surveillance"),
    (436.355, 125.0, "lead: AstroLine-3-type 212-byte frame (header xx 00 00 10 CD, one frame 12 Dec 2026, sender not named; AstroLine-3 itself was below the horizon)", "Texas log + TinyGS packet layout"),
    (435.865, None, "AstroLine-3 (64886) first TX (SF8, CR 4/5, 125k; packet of 14 Nov 2025, Joplin note)", "Joplin note"),
    # app.tinygs.com/satellite/KOSAR 1.5 433: LoRa 436.1 MHz, SF8, BW 125k, CR 4/5, sync 0x34; NORAD 67264 = 2025-313S
    (436.100, 125.0, "KOSAR 1.5 433 (67264, 2025-313S)", "TinyGS"),
    # the app.tinygs.com/satellitesSurv list (last-packet frequency, so Doppler of +-10 kHz is in it), 2026-12-05
    (430.910, None, "COSMOS 2606 (67680, 2026-023G; TinyGS Surve-260422-PE2BZ), PE2BZ", "PE2BZ fit"),
    (431.050, None, "COSMOS 2607 (67681, 2026-023H; TinyGS Surve-260427-K4KDR, packets start 12)", "TinyGS packets + PE0SAT"),
    (430.630, None, "COSMOS 2608 (67682, 2026-023J; TinyGS Surve-260425-K4KDR, packets start 0f)", "TinyGS packets + PE0SAT"),
    (430.750, None, "COSMOS 2605 (67679, 2026-023F; TinyGS Surve-260423-K4KDR, packets start 10)", "TinyGS packets + PE0SAT"),
    (435.840, None, "2025-313AD SM-3.1 first TX (67275; TinyGS Surve-260325-PE2BZ, packets start 40; TinyGS tracks it as 67277)", "TinyGS packets"),
    (436.350, None, "2026-257D Germes 4 (101391; TinyGS Surve-260213 = SURV-251b, packets start 4d on 30 Dec)", "TinyGS packets"),
    (436.520, None, "TinyGS Surve-260605", "TinyGS surveillance"),
    (436.080, None, "TinyGS Surve-251228C-K4KDR = SURVE-251228-K4KDR = 2025-313AF (67277, DB 436.075)", "TinyGS surveillance"),
    (436.175, None, "2025-313AD SM-3.1 beacon (67275); the 2 Jan and 27 Mar 2026 packets on this channel are not AD (power-on 16:56 and 16:02 UTC if the pages showed Texas time, one hour earlier if Bristol) and not one spacecraft", "Joplin beacon CSV power-on"),
    (436.995, None, "Surve-251230-K4KDR = 2025-313V (67267)", "Joplin survey + Doppler fit"),
    (437.485, None, "TinyGS Surve-260707-K4KDR", "TinyGS surveillance"),
]

CSTP_HEADER = bytes.fromhex("00027ec03e")
KOSAR_MAGIC = b"TINYGS"          # KOSAR 1.5 (NORAD 67264) frames start with this text, then F2 and a window of records
KOSAR_MAGIC2 = b"S01G01"         # seen from 22 Dec 2026 on 436.10 MHz: same record stream, this text and then FB


def is_kosar(p):
    return bool(p) and (p[:6] == KOSAR_MAGIC or p[:6] == KOSAR_MAGIC2)

# PROVES frames start 00 00 00 00 00 <id>2 ; the high nibble of byte 5 is the spacecraft ID (from the
# PROVES team: 12 Alcyone, 22 Atlas, 32 Electra, 42 Taygeta, 52 Maia).  Frames are 252 bytes.
PROVES_SCID = {1: "Alcyone", 2: "Atlas", 3: "Electra", 4: "Taygeta", 5: "Maia"}


def proves_name(payload):
    """'Electra' etc. if the payload starts like a PROVES frame, else None.
    The first six bytes are 00 00 00 00 00 <SCID><2>: the high nibble of byte 5 is the spacecraft ID, so every
    PROVES satellite is identifiable from one valid frame. A new SCID not in the table is reported as 'SCID<n>?'."""
    if payload and len(payload) >= 6 and payload[:5] == b"\x00" * 5 and payload[5] & 0x0F == 2:
        scid = payload[5] >> 4
        return PROVES_SCID.get(scid) or ("SCID%d?" % scid)
    return None


def channel_hints(f_hz, bw_hz=None):
    """Known channels within Doppler reach of f_hz (and matching bandwidth if given)."""
    out = []
    for nom, bw, name, src in KNOWN_CHANNELS:
        if bw_hz is not None and bw is not None and abs(bw * 1000 - bw_hz) > 1:
            continue
        if abs(f_hz - nom * 1e6) <= DOPPLER_TOL_HZ:
            out.append((abs(f_hz - nom * 1e6), name, nom, src))
    return [o[1:] for o in sorted(out)]


# ---- PROVES passes: IDs for frames whose CRC failed -------------------------------------------------
PROVES_MHZ, PROVES_BW, PROVES_SF, PROVES_TOL_HZ = 437.400, 125000, 8, 15000.0
PROVES_PASS_GAP_S = 900.0
_PROVES_HDR = {n: bytes([0, 0, 0, 0, 0, (k << 4) | 2]) for k, n in PROVES_SCID.items()}
_last_proves = [0.0, None]          # (epoch time, name) of the latest frame with a valid CRC, for the live table


def on_proves_channel(f_hz, sf, bw):
    return sf == PROVES_SF and bw == PROVES_BW and abs(f_hz - PROVES_MHZ * 1e6) <= PROVES_TOL_HZ


def proves_header(payload, max_bits=8):
    """Look at the first six bytes of a payload that may have a failed CRC.

    Returns None (not PROVES-like), ("exact", name) when 00 00 00 00 00 <id>2 is intact, or
    ("damaged", [names], bits) when the header is within max_bits bit errors of a known one. A damaged header
    is NOT an identification: several IDs differ by a single bit (Alcyone 0x12 and Electra 0x32, say)."""
    if not payload or len(payload) < 6:
        return None
    pn = proves_name(payload)
    if pn:
        return ("exact", pn)
    head = int.from_bytes(payload[:6], "big")
    best, names = 99, []
    for n, h in _PROVES_HDR.items():
        d = bin(head ^ int.from_bytes(h, "big")).count("1")
        if d < best:
            best, names = d, [n]
        elif d == best:
            names.append(n)
    return ("damaged", names, best) if best <= max_bits else None


_SCID_BYTE = {n: (k << 4) | 2 for k, n in PROVES_SCID.items()}


def near_valid_id(name, valid_names, max_bits=2):
    """The valid ID this ID is a probable bit error of (a CRC-bad frame whose ID byte is within max_bits bits of an ID
    read from a valid frame in the same pass), else None. Alcyone 0x12 and Electra 0x32 differ by one bit, so a flipped
    bit makes Electra look like Alcyone; IDs further apart can be a second satellite in the same pass."""
    a = _SCID_BYTE.get(name)
    if a is None:
        return None
    for v in sorted(valid_names):
        b = _SCID_BYTE.get(v)
        if b is not None and v != name and bin(a ^ b).count("1") <= max_bits:
            return v
    return None


def proves_passes(rows, gap_s=PROVES_PASS_GAP_S):
    """Group the SF8/125k detections near 437.4 MHz into passes and give every detection the best ID we have.

    Each row gets (how, name_or_None, note), where how is
      frame   : CRC-ok frame, ID read from its first six bytes (certain)
      header  : CRC failed but the 00 00 00 00 00 <id>2 header is intact (very likely right)
      pass    : no usable header; same pass as exactly one ID, so presumably the same satellite
      none    : nothing to go on, or several IDs in one pass (satellites close together)
    """
    def _hdr_any_freq(r):
        # a valid-CRC SF8/125k 252-byte frame with an intact PROVES header counts at ANY logged frequency
        # (13-18 Dec 2026 the scanner logged Electra 0.8 or 1.6 MHz low)
        pb = _pb(r)
        return bool(r.get("crc_ok") and r.get("sf") == PROVES_SF and r.get("bw") == PROVES_BW and pb and len(pb) == 252
                    and proves_name(pb))

    cand = [r for r in rows if on_proves_channel(r["f_hz"], r.get("sf"), r.get("bw")) or _hdr_any_freq(r)]

    def tsec(r):
        return datetime.strptime(r["t"], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()

    cand.sort(key=tsec)
    passes, cur, last = [], [], None
    for r in cand:
        t = tsec(r)
        if cur and t - last > gap_s:
            passes.append(cur)
            cur = []
        cur.append(r)
        last = t
    if cur:
        passes.append(cur)
    out = []
    for p in passes:
        res = []
        ok_names = set()
        for r in p:
            h0 = proves_header(_pb(r))
            if r.get("crc_ok") and h0 and h0[0] == "exact":
                ok_names.add(h0[1])
        for r in p:
            pb = _pb(r)
            h = proves_header(pb)
            if r.get("crc_ok") and h and h[0] == "exact":
                res.append(("frame", h[1], "ID in a frame with valid CRC"))
            elif h and h[0] == "exact" and near_valid_id(h[1], ok_names):
                res.append(("none", None, "ID reads %s, one or two bits from %s in valid frames of this pass: probably a bit "
                            "error, not trusted" % (h[1], near_valid_id(h[1], ok_names))))
            elif h and h[0] == "exact":
                res.append(("header", h[1], "CRC failed, ID bytes intact"))
            elif h:
                res.append(("none", None, "header damaged (%d bit errors), nearest %s: not trusted"
                            % (h[2], "/".join(h[1]))))
            else:
                res.append(("none", None, "no payload" if not pb else "payload does not look like PROVES"))
        names = sorted({nm for how, nm, _ in res if nm})
        if len(names) == 1:
            res = [(how, nm, note) if nm else ("pass", names[0], "no ID of its own; same pass") for how, nm, note in res]
        verdict = names[0] if len(names) == 1 else ("several IDs: " + ", ".join(names) if names else None)
        out.append(dict(rows=p, res=res, ids=names, verdict=verdict,
                        t0=p[0]["t"], t1=p[-1]["t"], n_ok=sum(1 for r in p if r.get("crc_ok"))))
    return out


def family(payload):
    """Short fingerprint of a payload: which frame format it looks like."""
    if not payload:
        return "-"
    pn = proves_name(payload)
    if pn:
        return "PROVES-" + pn
    if payload[:5] == CSTP_HEADER:
        return "cstp-tlm"
    if is_kosar(payload):
        return "kosar"
    if payload[:5] == bytes.fromhex("8effffffff"):
        v = re.search(rb"BRK MW VER:([0-9A-Za-z_]+)", payload)      # firmware string; differs between transmitters
        return "BRK-" + v.group(1).decode() if v else "hdr-8eff"
    m = re.search(rb"P1[A-Z]", payload)
    if m:
        return "ascii-" + m.group(0).decode()
    if len(payload) >= 16 and payload[3:8] == bytes.fromhex("0cffff0000"):
        tag = payload[13:16]                # 130-byte frames: short header, 3-letter ASCII tag, zero padding
        if all(65 <= c <= 90 or 48 <= c <= 57 for c in tag):
            return "tag-" + tag.decode()
    return "hdr-" + payload[:2].hex()


def decode_cstp(p):
    """Decode the 68-byte CSTP telemetry frame.  Offsets were read from frames and checked against a
    TinyGS-decoded CSTP-4.1 packet (Vbus, Ibus, uptime, resets, cell voltage, battery %).
    Fields beyond the common prefix exist only in one of the two frame types."""
    if len(p) < 68 or p[:5] != CSTP_HEADER:
        return None
    u16 = lambda o: struct.unpack_from("<H", p, o)[0]          # noqa: E731
    u32 = lambda o: struct.unpack_from("<I", p, o)[0]          # noqa: E731
    d = dict(unix=u32(6), frame=u16(10), resets=p[12], uptime_s=u32(24), vbus_mv=u16(28), ibus_ma=u16(30))
    try:
        d["utc"] = datetime.fromtimestamp(d["unix"], timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    except (OverflowError, OSError, ValueError):
        d["utc"] = "?"
    d["clock_ok"] = 1.70e9 <= d["unix"] <= 2.0e9            # 2023-11 .. 2033; a frozen/unset clock is flagged
    if not 5000 <= d["vbus_mv"] <= 16000 or d["uptime_s"] > 4000 * 86400:
        # same header, different layout (e.g. Polytech Universe-3): offsets above do not apply
        d.update(layout_differs=True)
        return d
    batt, cell = u16(61), u16(65)
    if 5000 <= batt <= 9500 and 2500 <= cell <= 4500 and p[67] <= 100:      # telemetry-type frame
        d.update(batt_mv=batt, cell_mv=cell, batt_pct=p[67], temp_c=p[43])
    return d


def kosar_cells(p):
    """Battery cell voltages in a KOSAR 1.5 frame: records `01 03 <id> <3 x uint16 LE mV>`.  [(id, (mV, mV, mV)), ...]
    Read from frames and matched with what TinyGS shows for the satellite (pack 2: 4038, 4035, 4033 mV)."""
    out = []
    if not is_kosar(p):
        return out
    for i in range(6, len(p) - 8):
        if p[i] == 1 and p[i + 1] == 3 and 2 <= p[i + 2] <= 9:
            v = struct.unpack_from("<3H", p, i + 3)
            if all(2500 <= x <= 4500 for x in v) and (p[i + 2], v) not in out:
                out.append((p[i + 2], v))
    return out


def kosar_line(p):
    cells = kosar_cells(p)
    s = "KOSAR 1.5 frame (TINYGS type; a window onto a repeating record stream)"
    if cells:
        s += "; cells " + ", ".join(f"#{i}: {a}/{b}/{c} mV" for i, (a, b, c) in cells)
    return s


def cstp_line(d):
    if d.get("layout_differs"):
        return f"CSTP-style header, frame#{d['frame']}; field layout differs from the CSTP-2/4 telemetry, not decoded"
    s = (f"sat clock {d['utc']}Z{'' if d.get('clock_ok', True) else ' (clock not set)'}  frame#{d['frame']}  resets {d['resets']}  up {d['uptime_s'] / 86400:.2f} d  "
         f"Vbus {d['vbus_mv']} mV  Ibus {d['ibus_ma']} mA")
    if "batt_mv" in d:
        s += f"  batt {d['batt_mv']} mV  cell {d['cell_mv']} mV  {d['batt_pct']}%  {d['temp_c']} C"
    return s


def quick_label(d):
    """Short label for the live table.  d is an engine detection dict."""
    pb = d.get("payload_bytes")
    if pb is None and d.get("payload_hex"):
        try:
            pb = bytes.fromhex(d["payload_hex"])
        except ValueError:
            pb = None
    fam = family(pb) if (pb and d.get("crc_ok")) else None
    if on_proves_channel(d["f_hz"], d.get("sf"), d.get("bw")):
        h = proves_header(pb)
        t = d.get("t") or 0.0
        if d.get("crc_ok") and h and h[0] == "exact":
            _last_proves[:] = [t, h[1]]
            return "PROVES-" + h[1]
        in_pass = bool(_last_proves[1]) and 0 <= t - _last_proves[0] <= PROVES_PASS_GAP_S
        if h and h[0] == "exact" and in_pass and near_valid_id(h[1], {_last_proves[1]}):
            return "PROVES-%s? (ID bit error)" % _last_proves[1]
        if h and h[0] == "exact":
            return "PROVES-%s (CRC bad)" % h[1]
        if _last_proves[1] and 0 <= t - _last_proves[0] <= PROVES_PASS_GAP_S:
            return "PROVES-%s? (this pass)" % _last_proves[1]
        return "PROVES? (no ID yet)"
    if d.get("crc_ok") and pb and d.get("sf") == 10 and 400.15e6 <= d["f_hz"] <= 400.40e6 and d.get("t"):
        return _tianqi.label(pb, d["t"])
    hints = channel_hints(d["f_hz"], d.get("bw"))
    names = "/".join(dict.fromkeys(h[0] for h in hints[:2]))
    if fam and (fam.startswith("tag-") or fam.startswith("hdr-")) and pb:
        known.ensure()
        lay = known.layout_name(pb.hex())         # first byte of the 130-byte frames: a satellite number
        if lay:
            return f"{lay} ({fam})"
    if fam and fam != "-":
        return (names + " " if names else "") + fam
    return names


def norad_hint(d):
    """NORAD ids for a CRC-ok 130-byte frame from the first-byte list (known-sats.json), else []. Provisional, like quick_label."""
    pb = d.get("payload_bytes")
    if pb is None and d.get("payload_hex"):
        try:
            pb = bytes.fromhex(d["payload_hex"])
        except ValueError:
            return []
    if not (pb and d.get("crc_ok")):
        return []
    fam = family(pb)
    if fam and (fam.startswith("tag-") or fam.startswith("hdr-")):
        known.ensure()
        return known.layout_norad(pb.hex())
    return []


def load_log(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    return rows


def cluster(rows, gap_hz=12000.0):
    """Group detections of the same SF/BW whose frequencies chain together within gap_hz."""
    out = []
    for key in sorted({(r["sf"], r["bw"]) for r in rows}):
        rs = sorted((r for r in rows if (r["sf"], r["bw"]) == key), key=lambda r: r["f_hz"])
        cur = []
        for r in rs:
            if cur and r["f_hz"] - cur[-1]["f_hz"] > gap_hz:
                out.append(cur)
                cur = []
            cur.append(r)
        if cur:
            out.append(cur)
    out.sort(key=lambda c: c[0]["f_hz"])
    return out


def _pb(r):
    try:
        return bytes.fromhex(r["payload_hex"]) if r.get("payload_hex") else None
    except ValueError:
        return None


def build_report(rows, status=None, identify_text=None, max_frames=80):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    L = [f"LORASCAN REPORT  {now}  (lorascan {__version__})"]
    if status:
        L.append(f"scanner: {status.get('source', '')}  detections {status.get('n_det')}  decoded "
                 f"{status.get('n_dec')}  CRC ok {status.get('n_crc')}")
    ok = [r for r in rows if r.get("crc_ok")]
    L.append(f"log: {len(rows)} detections, {len(ok)} CRC-ok, "
             f"{len({r.get('payload_hex') for r in ok})} unique payloads")
    if rows:
        L.append(f"span: {rows[0]['t']} .. {rows[-1]['t']}")
    import summary                                       # late import: summary.py imports this module
    multi = summary.multi_day(rows)                      # a log of several days prints MM-DD in front of every time
    tw = 29 if multi else 19
    try:
        L += summary.summary_lines(rows, status)
    except Exception as e:                               # noqa: BLE001  (the summary must never break the report)
        L.append(f"(summary unavailable: {type(e).__name__}: {e})")
    L += ["", "CLUSTERS  (one cluster is usually one transmitter; hints are community-reported channels, "
              "not proof)",
          f"{'#':>2} {'MHz range':<17} {'SF/BW':<8} {'n':>3} {'crc':>3}  {'family':<10} "
          f"{'first..last UTC':<{tw}} hints"]
    cl = cluster(rows)
    for i, c in enumerate(cl, 1):
        fs = [r["f_hz"] for r in c]
        fams = {}
        for r in c:
            if r.get("crc_ok"):
                p = _pb(r)
                fams[family(p)] = fams.get(family(p), 0) + 1
        fam = max(fams, key=fams.get) if fams else "-"
        mid = (min(fs) + max(fs)) / 2
        hints = channel_hints(mid, c[0]["bw"])
        h = "; ".join(f"{n} {nom:.3f}" for n, nom, _ in hints[:3]) or "none known"
        L.append(f"{i:>2} {min(fs) / 1e6:8.4f}-{max(fs) / 1e6:8.4f} SF{c[0]['sf']}/{c[0]['bw'] / 1000:g}k "
                 f"{len(c):>3} {sum(1 for r in c if r.get('crc_ok')):>3}  {fam:<10} "
                 f"{summary.ts(min(r['t'] for r in c), multi) + '..' + summary.ts(max(r['t'] for r in c), multi):<{tw}}  {h}")
    pps = proves_passes(rows)
    if pps:
        L += ["", "PROVES PASSES  (SF8/125k near 437.4 MHz; the ID is the first six bytes of a frame)"]
        for p in pps:
            L.append(f"  pass {summary.ts(p['t0'], multi)}..{summary.ts(p['t1'], multi)} UTC  {len(p['rows'])} detections, "
                     f"{p['n_ok']} CRC-ok  ->  {p['verdict'] or 'no ID decoded in this pass'}")
            for r, (how, nm, note) in zip(p["rows"], p["res"]):
                L.append(f"     {summary.ts(r['t'], multi, 22)} {r['f_hz'] / 1e6:.4f} {r.get('state', ''):<9} "
                         f"{('PROVES-' + nm) if nm else '-':<16} [{how}] {note}")
        L.append("  [frame] and [header] are read from the packet; [pass] is inferred (one ID in the pass) and "
                 "fails if two PROVES satellites are in view together.")
    L += _tianqi.report_lines()
    L += ["", f"CRC-OK FRAMES  (newest {max_frames}; [cluster] time MHz SNR hex, then decode)"]
    idx = {id(r): i for i, c in enumerate(cl, 1) for r in c}
    for r in ok[-max_frames:]:
        p = _pb(r)
        snr = "" if r.get("snr") is None else "%.1fdB" % r["snr"]
        L.append(f"[{idx.get(id(r), '?')}] {summary.ts(r['t'], multi, 23)} {r['f_hz'] / 1e6:.4f} {snr} {r.get('payload_hex')}")
        if is_kosar(p):
            L.append("      " + kosar_line(p))
        d = decode_cstp(p) if p else None
        if d:
            L.append("      " + cstp_line(d))
        elif p and proves_name(p):
            L.append(f"      PROVES-{proves_name(p)} frame, {len(p)} bytes, sequence byte 0x{p[6]:02x}")
    if not ok:
        L.append("  (none)")
    bad = [r for r in rows if r.get("state") in ("crc_bad", "no_decode", "truncated")]
    L += ["", f"NOT DECODED: {len(bad)} detections (CRC bad / no decode); strongest 10 by ratio:"]
    for r in sorted(bad, key=lambda r: -(r.get("ratio") or 0))[:10]:
        L.append(f"  {summary.ts(r['t'], multi, 23)} {r['f_hz'] / 1e6:.4f} SF{r['sf']}/{r['bw'] / 1000:g}k {r['state']} "
                 f"ratio {r.get('ratio') or 0:.1f}")
    if identify_text:
        L += ["", "IDENTIFY (Doppler fit against orbital elements)", identify_text.rstrip()]
    return "\n".join(L) + "\n"


def build_csv(rows):
    cols = ["t", "f_hz", "sf", "bw", "snr", "crc_ok", "state", "family", "payload_hex"]
    out = [",".join(cols)]
    for r in rows:
        p = _pb(r)
        vals = [r.get("t"), r.get("f_hz"), r.get("sf"), r.get("bw"), r.get("snr"), r.get("crc_ok"),
                r.get("state"), family(p) if p else "", r.get("payload_hex") or ""]
        out.append(",".join("" if v is None else str(v) for v in vals))
    return "\n".join(out) + "\n"
