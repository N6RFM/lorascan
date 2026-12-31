# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Make one note folder per identified satellite, ready to import into a notes program (Joplin: File > Import > MD - Markdown (Directory)).

    python3 tools/satnotes.py --log detections.jsonl --iq iq --out satnotes
    python3 tools/satnotes.py --bytes 4c,49,4a,4b,47,44,3f         (the default)
    python3 tools/satnotes.py --bytes 3c,3d,3e,46,42,41,45,40,43   (more)
    python3 tools/satnotes.py --beacons al,af,ag,ae,ad --joplin-token TOKEN   (the 68-byte beacons; added to the satellite's note if it has one)

Each folder is named for the satellite (its NORAD number where it has no name) and holds
  NAME.md            (named for the satellite, so the notes program titles it right) the note: title (the satellite's name, or the NORAD number where nobody has named it), designator, LoRa settings, how it was identified, several frames as hex dumps
  NORAD.kiss         every CRC-ok frame of that first byte, KISS-framed (open in gr-satellites or any KISS reader)
  NORAD-frames.csv   the same frames as one hex line each, with time, MHz and SNR
  NORAD-iq-N.npy/.json   the best-SNR channel snippets saved by --save-iq (complex64, fs = 2 x bandwidth, centred on the channel)
With --joplin-token the notes go straight into the notebook Satellite Decodes (a file import cannot choose a notebook);
a note whose title is already in that notebook is skipped.
With --append NOTE the section goes to the end of an existing note instead (python3 tools/satnotes.py --bytes 48 --joplin-token T --append "CSTP x.02");
The note links the files with relative paths, so the import keeps them as attachments.
"""
import argparse
import mimetypes
import urllib.parse
import urllib.request
import uuid
import datetime as dt
import glob
import json
import os
import shutil
import statistics
import sys

# first byte -> (designator, NORAD, name or None, what the Texas fits say).  NORAD numbers are from docs/example-results.md.
SATS = {
    "4c": ("2026-257E", 101392, "CSTP x.01", "Texas fit 3 Hz vs 123 Hz; PE2BZ fit 17 Hz on 17 frames"),
    "49": ("2026-257G", 101394, "CSTP x.03", "Texas fit 6 Hz vs 239 Hz on 23 Dec"),
    "4a": ("2026-257H", 101395, "CSTP x.04", "Texas fit 1.3 Hz vs 253 Hz (257G) on 6 Dec; PE2BZ fit 17-18 Hz; also heard at Bristol"),
    "4b": ("2026-257J", 101396, "CSTP x.05", "Texas fit 6 Hz vs 280 Hz on 26 Dec; PE2BZ agrees"),
    "47": ("2025-313V", 67267, None, "Texas fit 10 Hz vs 230 Hz on 24 Dec; PE2BZ agrees"),
    "44": ("2025-313AL", 67282, None, "Texas fits 2 Hz and 9 Hz on 27 Dec, 7 Hz on 23 Dec (first of 17,001 objects on four passes)"),
    "3f": ("2025-155J", 64884, "CSTP-4.4", "Texas 23 Dec: J 6 Hz vs G 113 Hz (19x); 22 Dec: J 19 Hz vs G 110 Hz"),
    "48": ("2026-257F", 101393, "CSTP x.02", "Texas 29 Dec: F 10 Hz vs 146 Hz (14.6x, 10 frames, 1 to 62 degrees); 28 Dec: F 3 Hz vs 26 Hz (8.7x); F first on 5 passes"),
    "36": ("2024-199AU", 61777, "CSTP-2.1", "Texas 30 Dec: AU 7 Hz vs 69 Hz (9.9x, 4 frames, 7 to 13 degrees); 29 Dec: AU 68 Hz vs 284 Hz (4.2x, 6 frames); first on three passes"),
    "35": ("2023-091AB", 57191, "Polytech Universe-3", "likely, not confirmed: Texas 7 to 30 Dec, all 26 frames (15 days, 1 or 2 per pass) screened against 17033 objects: 57191 0.6 kHz rms about one offset, next in the sky 7 kHz; CSTP-1.1 (57202) fits as well but is registered at 436.075; SatNOGS DB lists 57191 at 435.050 LoRa 62.5k"),
    # more, for --bytes
    "4d": ("2026-257D", 101391, "Germes 4", "Texas fits 2-7 Hz on 4 passes; PE2BZ agrees"),
    "3c": ("2025-155V", 64895, "CSTP-4.1", "Texas and PE2BZ fits (two stations)"),
    "3d": ("2025-155H", 64883, "CSTP-4.2", "Texas fit"),
    "3e": ("2025-155G", 64882, "CSTP-4.3", "Texas 22 Dec: G 25 Hz vs J 132 Hz; by elimination on 24 Dec"),
    "46": ("2025-313AA", 67272, "Grifon-2", "Texas fit (Grifon-2 in TinyGS)"),
    "42": ("2025-313AF", 67277, "Vladivostok-2", "Texas fit"),
    "41": ("2025-313AG", 67278, None, "Texas and PE2BZ fits"),
    "45": ("2025-313Q", 67262, "ANSAT-1", "Texas and PE2BZ fits"),
    "40": ("2025-313AD", 67275, "SM-3.1", "Texas fit, 19 Dec"),
    "43": ("2025-313AE", 67276, "VM-3.1", "Texas fit"),
    "3b": ("2024-199K", 61744, "CSTP-2.11", "confirmed (see docs/example-results.md)"),
    "38": ("2024-199N", 61747, "Polytech Universe-4", "confirmed; SURV-251c packet of 21 Feb 2025 starts 38"),
}

# satellites with two transmitters get two notes, "<name> (<MHz> frames)" and "<name> (<MHz> beacon)", never one merged note
TWO_TX = {67275: ("435.84", "436.175"), 67277: ("436.075", "435.05"), 61777: ("436.904", "437.485")}


def note_title(norad, name, kind):
    """Title of the Joplin note for a satellite's "frames" or "beacon" transmitter."""
    plain = name or str(norad)
    if norad in TWO_TX:
        return "%s (%s %s)" % (plain, TWO_TX[norad][0 if kind == "frames" else 1], kind)
    return plain if kind == "frames" else "%s beacon" % plain
DEFAULT = "4c,49,4a,4b,47,44,3f"

# beacon channel key -> (designator, NORAD, name or None, channel MHz lo, hi, launch of the power-on time, what the Texas fits say[, power-on window (UTC, from, to) when the channel is shared])
BEACONS = {
    "al": ("2025-313AL", 67282, None, 436.88, 436.93, "2025-313", "beaconfit, Texas 13 and 20 Dec: AL first on every clean pass, margins 5.8x to 245x; clock correct; reboots Sun about 14:15 UTC"),
    "af": ("2025-313AF", 67277, "Vladivostok-2", 435.04, 435.065, "2025-313", "beaconfit, Texas 6 and 13 Dec: AF first on every clean pass, margins 3x to 50x; clock not set"),
    "ag": ("2025-313AG", 67278, None, 435.40, 435.43, "2025-313", "beaconfit, Texas 6 and 13 Dec: AG first on every pass, margins 8x to 35x; clock not set"),
    "ae": ("2025-313AE", 67276, "VM-3.1", 435.13, 435.16, "2025-313", "beaconfit, Texas 6 and 13 Dec: AE first on every pass, margins 5x to 99x; PE2BZ agrees; clock not set"),
    "cstp21": ("2024-199AU", 61777, "CSTP-2.1", 437.45, 437.52, "2024-199", "beaconfit, Texas 22 to 28 Dec: 61777 first on 9 passes of 7 beacon groups, margins 4x to 70x (for example 7 Hz at 27x, 3 and 8 Hz at 38x, 4 Hz at 70x); the SatNOGS DB lists 437.485 MHz; its 130-byte frames (first byte 36) are on 436.904 MHz", ("2024-11-05T08:40:00Z", "2024-11-05T08:46:00Z")),
    "cstp22": ("2024-199AS", 61775, "CSTP-2.2", 437.04, 437.065, "2024-199", "beaconfit, Texas: 61775 first on 27 Dec (8 Hz, 108.8x) and, on the days the receiver was shifted 0.82 MHz (heard at 436.22), on 14 Dec (4.0x) and 16 Dec (3.3x); the SatNOGS DB lists 437.050 MHz; confirmed (three agreeing passes, two with the receiver shifted)", ("2024-11-05T07:58:00Z", "2024-11-05T08:04:00Z")),
    "ad": ("2025-313AD", 67275, "SM-3.1", 436.14, 436.19, "2025-313", "beaconfit, Texas 6 and 13 Dec: AD first on every pass, margins 9x to 140x; clock not set"),
}


def kiss(frame):
    out = bytearray([0xC0, 0x00])
    for b in frame:
        out += b"\xdb\xdc" if b == 0xC0 else b"\xdb\xdd" if b == 0xDB else bytes([b])
    out.append(0xC0)
    return bytes(out)


def hexdump(b):
    lines = ["      0  1  2  3  4  5  6  7  8  9  A  B  C  D  E  F 0123456789ABCDEF"]
    for o in range(0, len(b), 16):
        c = b[o:o + 16]
        hx = " ".join("%02X" % x for x in c).ljust(47)
        lines.append("%04X %s %s" % (o, hx, "".join(chr(x) if 32 <= x < 127 else "." for x in c)))
    return "\n".join(lines)


def load(path, first):
    rows = []
    for line in open(path):
        try:
            d = json.loads(line)
        except Exception:
            continue
        h = d.get("payload_hex") or ""
        if d.get("crc_ok") and len(h) == 260 and h[:2] == first:
            rows.append(d)
    rows.sort(key=lambda d: d["t"])
    return rows


def pick_spread(rows, n):
    """n frames spread over different days, best SNR first within a day."""
    byday = {}
    for d in rows:
        byday.setdefault(d["t"][:10], []).append(d)
    out, days = [], sorted(byday)
    while len(out) < n and any(byday.values()):
        for day in days:
            if byday[day] and len(out) < n:
                byday[day].sort(key=lambda d: -(d.get("snr") or -99))
                out.append(byday[day].pop(0))
    return sorted(out, key=lambda d: d["t"])


def iq_files(iqdir, d):
    """Saved snippet for a detection: det_<id>_<YYYYMMDDTHHMMSS>_SFx_BWy.npy (tag made in engine.py)."""
    stamp = d["t"].replace("-", "").replace(":", "")[:15]
    return sorted(glob.glob(os.path.join(iqdir, "det_%04d_%s_*.npy" % (d["id"], stamp))))


class Joplin:
    """Joplin's local Web Clipper service (Tools > Options > Web Clipper > enable; the token is on that page)."""

    def __init__(self, token, port=None):
        self.token = token
        for p in ([port] if port else range(41184, 41195)):
            try:
                urllib.request.urlopen("http://127.0.0.1:%d/ping" % p, timeout=2).read()
                self.base = "http://127.0.0.1:%d" % p
                return
            except Exception:
                continue
        raise SystemExit("Joplin is not answering: start Joplin and enable Tools > Options > Web Clipper")

    def call(self, method, path, body=None, headers=None, **q):
        q["token"] = self.token
        url = "%s%s?%s" % (self.base, path, urllib.parse.urlencode(q))
        req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
        return json.loads(urllib.request.urlopen(req, timeout=60).read() or b"null")

    def folder(self, title):
        page = 1
        while True:
            r = self.call("GET", "/folders", page=page)
            for it in r["items"]:
                if it.get("title", "").lower() == title.lower():
                    return it
            if not r.get("has_more"):
                return None
            page += 1

    def notes_called(self, title):
        r = self.call("GET", "/search", query='title:"%s"' % title, type="note", fields="id,title,parent_id")
        return [n for n in r["items"] if n["title"].lower() == title.lower()]

    def resource(self, fname, path):
        bnd = uuid.uuid4().hex
        data = open(path, "rb").read()
        props = json.dumps({"title": fname})
        ctype = mimetypes.guess_type(fname)[0] or "application/octet-stream"
        body = (("--%s\r\nContent-Disposition: form-data; name=\"props\"\r\n\r\n%s\r\n" % (bnd, props)).encode() +
                ("--%s\r\nContent-Disposition: form-data; name=\"data\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n" % (bnd, fname, ctype)).encode() +
                data + ("\r\n--%s--\r\n" % bnd).encode())
        return self.call("POST", "/resources", body, {"Content-Type": "multipart/form-data; boundary=" + bnd})["id"]

    def append(self, notebook, target, title, md_path, folder, head=None):
        """Add the new note's text and files to the end of an existing note."""
        nb = self.folder(notebook)
        if not nb:
            raise SystemExit("no notebook called %r in Joplin" % notebook)
        found = [n for n in self.notes_called(target) if n["parent_id"] == nb["id"]]
        if not found:                           # search can trip over brackets and dots: scan the notebook instead
            page = 1
            while not found:
                r = self.call("GET", "/folders/%s/notes" % nb["id"], page=page, fields="id,title,parent_id")
                found = [n for n in r["items"] if n["title"].strip().lower() == target.strip().lower()]
                if not r.get("has_more"):
                    break
                page += 1
        if not found:
            raise SystemExit("no note called %r in %s" % (target, notebook))
        note = self.call("GET", "/notes/%s" % found[0]["id"], fields="id,title,body")
        head = head or "## %s: first byte data (CSTP-style format)" % title
        if head in note["body"]:
            return "skipped (%r already has the section %r)" % (target, title)
        body = open(md_path).read()
        for fname in sorted(os.listdir(folder)):
            if not fname.endswith(".md"):
                body = body.replace("](%s)" % fname, "](:/%s)" % self.resource(fname, os.path.join(folder, fname)))
        new = note["body"].rstrip() + "\n\n---\n\n" + head + "\n\n" + body
        self.call("PUT", "/notes/%s" % note["id"], json.dumps({"body": new}).encode(), {"Content-Type": "application/json"})
        return "added to the end of %r in %s" % (target, notebook)

    def push(self, notebook, title, md_path, folder):
        nb = self.folder(notebook)
        if not nb:
            raise SystemExit("no notebook called %r in Joplin" % notebook)
        if any(n["parent_id"] == nb["id"] for n in self.notes_called(title)):
            return "skipped (a note called %r is already in %s)" % (title, notebook)
        body = open(md_path).read()
        for fname in sorted(os.listdir(folder)):
            if not fname.endswith(".md"):
                body = body.replace("](%s)" % fname, "](:/%s)" % self.resource(fname, os.path.join(folder, fname)))
        n = self.call("POST", "/notes", json.dumps({"title": title, "parent_id": nb["id"], "body": body}).encode(),
                      {"Content-Type": "application/json"})
        return "added to %s" % notebook


def make(first, args):
    desig, norad, name, evidence = SATS[first]
    title = name or str(norad)
    rows = load(args.log, first)
    if not rows:
        print("%s: no CRC-ok frames" % first)
        return
    folder = os.path.join(args.out, title.replace(" ", "_"))
    os.makedirs(folder, exist_ok=True)
    mhz = statistics.median(d["f_hz"] for d in rows) / 1e6
    sf = max(set(d["sf"] for d in rows), key=[d["sf"] for d in rows].count)
    bw = max(set(d["bw"] for d in rows), key=[d["bw"] for d in rows].count)
    days = sorted(set(d["t"][:10] for d in rows))
    with open(os.path.join(folder, "%s.kiss" % norad), "wb") as f:
        for d in rows:
            f.write(kiss(bytes.fromhex(d["payload_hex"])))
    with open(os.path.join(folder, "%d-frames.csv" % norad), "w") as f:
        f.write("UTC time, MHz, SNR dB, hex (first byte %s, %d frames)\n" % (first, len(rows)))
        for d in rows:
            f.write("%s,%.4f,%.1f,%s\n" % (d["t"], d["f_hz"] / 1e6, d.get("snr") or 0, d["payload_hex"]))
    # IQ: best-SNR frames that have a saved snippet
    iq_names = []
    if os.path.isdir(args.iq):
        for d in sorted(rows, key=lambda d: -(d.get("snr") or -99)):
            for npy in iq_files(args.iq, d):
                if len(iq_names) >= args.iq_count:
                    break
                k = len(iq_names) + 1
                shutil.copy(npy, os.path.join(folder, "%d-iq-%d.npy" % (norad, k)))
                meta = npy[:-4] + ".json"
                if os.path.exists(meta):
                    shutil.copy(meta, os.path.join(folder, "%d-iq-%d.json" % (norad, k)))
                iq_names.append((k, d))
    sample = pick_spread(rows, args.frames)
    md = ["Name: %s" % (name or "none given by anyone yet"), "Designator: %s" % desig, "NORAD ID: %d" % norad, "",
          "LoRa", "- Mode: LoRa, SF%d, BW %.1f kHz, centre %.3f MHz (Texas, median of %d frames)" % (sf, bw / 1000, mhz, len(rows)),
          "- Frame: 130 bytes, first byte 0x%s identifies the transmitter, CRC ok" % first.upper(),
          "- Coding rate: not stored in the log (4/6 is what TinyGS reports for the CSTP family)",
          "- Heard on %d days, %s to %s" % (len(days), days[0], days[-1]), "",
          "Identification", "- First byte %s = %s by orbit fit: %s" % (first, desig, evidence),
          "- Method: tools/passfit.py (Doppler fit of the frames against every object in the element sets); see lorascan docs/example-results.md", "",
          "Files", "- [%s.kiss](%s.kiss): all %d CRC-ok frames, KISS-framed" % (norad, norad, len(rows)),
          "- [%d-frames.csv](%d-frames.csv): the same frames, one per line: time, MHz, SNR, hex" % (norad, norad)]
    for k, d in iq_names:
        md.append("- [%d-iq-%d.npy](%d-iq-%d.npy) and [%d-iq-%d.json](%d-iq-%d.json): IQ snippet of %s, %.1f dB (complex64, fs = 2 x BW; the json has the centre and settings)" % (norad, k, norad, k, norad, k, norad, k, d["t"], d.get("snr") or 0))
    if not iq_names:
        md.append("- IQ: none saved for these frames (start the scanner with --save-iq to keep snippets)")
    md += ["", "Frames"]
    for d in sample:
        md += ["", "%s UTC, %.4f MHz, SNR %.1f dB" % (d["t"], d["f_hz"] / 1e6, d.get("snr") or 0), "```", hexdump(bytes.fromhex(d["payload_hex"])), "```"]
    with open(os.path.join(folder, "%s.md" % title), "w") as f:
        f.write("\n".join(md) + "\n")
    print("%s  %s  NORAD %d: %d frames, %d IQ snippet(s) -> %s" % (first, desig, norad, len(rows), len(iq_names), folder))
    if args.joplin_token:
        md_path = os.path.join(folder, "%s.md" % title)
        if args.append:
            print("    Joplin: " + args._joplin.append(args.notebook, args.append, title, md_path, folder))
        else:
            print("    Joplin: " + args._joplin.push(args.notebook, note_title(norad, name, "frames"), md_path, folder))


def load_beacons(path, lo, hi, launch, window=None):
    """CRC-ok 68-byte CSTP beacons between lo and hi MHz whose power-on time (received minus total uptime) names the launch."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import beaconfit
    rows = []
    w = [beaconfit._epoch(x) for x in window] if window else None
    for t, mhz, up, resets, frame, on, line in beaconfit.load(path):
        if lo <= mhz <= hi and beaconfit.launch_of(on) == launch and (w is None or w[0] <= on <= w[1]):
            d = json.loads(line)
            d["_frame"], d["_up"], d["_resets"] = frame, up, resets
            rows.append(d)
    rows.sort(key=lambda d: d["t"])
    return rows


def make_beacon(key, args):
    desig, norad, name, lo, hi, launch, evidence, *rest = BEACONS[key]
    window = rest[0] if rest else None
    title = name or str(norad)
    rows = load_beacons(args.log, lo, hi, launch, window)
    if not rows:
        print("beacon %s: no CRC-ok beacons" % key)
        return
    folder = os.path.join(args.out, title.replace(" ", "_") + "_beacon")
    os.makedirs(folder, exist_ok=True)
    mhz = statistics.median(d["f_hz"] for d in rows) / 1e6
    sf = max(set(d["sf"] for d in rows), key=[d["sf"] for d in rows].count)
    bw = max(set(d["bw"] for d in rows), key=[d["bw"] for d in rows].count)
    days = sorted(set(d["t"][:10] for d in rows))
    tag = "%d-beacon" % norad
    with open(os.path.join(folder, "%s.kiss" % tag), "wb") as f:
        for d in rows:
            f.write(kiss(bytes.fromhex(d["payload_hex"])))
    with open(os.path.join(folder, "%s-frames.csv" % tag), "w") as f:
        f.write("UTC time, MHz, SNR dB, frame number, hex (68-byte beacon, %d frames)\n" % len(rows))
        for d in rows:
            f.write("%s,%.4f,%.1f,%d,%s\n" % (d["t"], d["f_hz"] / 1e6, d.get("snr") or 0, d["_frame"], d["payload_hex"]))
    iq_names = []
    if os.path.isdir(args.iq):
        for d in sorted(rows, key=lambda d: -(d.get("snr") or -99)):
            for npy in iq_files(args.iq, d):
                if len(iq_names) >= args.iq_count:
                    break
                k = len(iq_names) + 1
                shutil.copy(npy, os.path.join(folder, "%s-iq-%d.npy" % (tag, k)))
                meta = npy[:-4] + ".json"
                if os.path.exists(meta):
                    shutil.copy(meta, os.path.join(folder, "%s-iq-%d.json" % (tag, k)))
                iq_names.append((k, d))
    sample = pick_spread(rows, args.frames)
    md = ["Beacon of %s (NORAD %d)" % (name or desig, norad), "",
          "LoRa", "- Mode: LoRa, SF%d, BW %.1f kHz, centre %.3f MHz (Texas, median of %d frames)" % (sf, bw / 1000, mhz, len(rows)),
          "- Frame: 68-byte CSTP telemetry beacon (starts 00 02 7E C0 3E), no satellite number in it, CRC ok",
          "- Coding rate: not stored in the log (4/6 is what TinyGS reports for the CSTP family)",
          "- Heard on %d days, %s to %s" % (len(days), days[0], days[-1]), "",
          "Identification", "- The beacon's power-on time (time received minus total uptime) is in the %s launch; its orbit fit names %s: %s" % (launch, desig, evidence),
          "- Method: tools/beaconfit.py (each beacon spacecraft, told apart by boot time, fitted against the orbits of its launch); see lorascan docs/example-results.md", "",
          "Files", "- [%s.kiss](%s.kiss): all %d CRC-ok beacons, KISS-framed" % (tag, tag, len(rows)),
          "- [%s-frames.csv](%s-frames.csv): the same frames, one per line: time, MHz, SNR, frame number, hex" % (tag, tag)]
    for k, d in iq_names:
        md.append("- [%s-iq-%d.npy](%s-iq-%d.npy) and [%s-iq-%d.json](%s-iq-%d.json): IQ snippet of %s, %.1f dB (complex64, fs = 2 x BW)" % (tag, k, tag, k, tag, k, tag, k, d["t"], d.get("snr") or 0))
    if not iq_names:
        md.append("- IQ: none saved for these frames (start the scanner with --save-iq to keep snippets)")
    md += ["", "Frames"]
    for d in sample:
        md += ["", "%s UTC, %.4f MHz, SNR %.1f dB, frame #%d, up %.2f d since boot, %d reset(s)" % (d["t"], d["f_hz"] / 1e6, d.get("snr") or 0, d["_frame"], d["_up"] / 86400.0, d["_resets"]),
               "```", hexdump(bytes.fromhex(d["payload_hex"])), "```"]
    md_path = os.path.join(folder, "%s beacon.md" % title)
    with open(md_path, "w") as f:
        f.write("\n".join(md) + "\n")
    print("beacon %s  %s  NORAD %d: %d frames, %d IQ snippet(s) -> %s" % (key, desig, norad, len(rows), len(iq_names), folder))
    if args.joplin_token:
        j = args._joplin
        head = "## %s: beacon data (68-byte CSTP beacon)" % title
        for cand in ([args.append] if args.append else ([] if norad in TWO_TX else [title, desig, "NORAD %d" % norad, str(norad)])):
            try:
                print("    Joplin: " + j.append(args.notebook, cand, title, md_path, folder, head=head))
                return
            except SystemExit as e:
                if "no note called" not in str(e):
                    raise
        print("    Joplin: " + j.push(args.notebook, note_title(norad, name, "beacon"), md_path, folder))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", default="detections.jsonl", help="detection log (default detections.jsonl)")
    ap.add_argument("--iq", default="iq", help="folder of saved IQ snippets (default iq)")
    ap.add_argument("--out", default="satnotes", help="output folder (default satnotes)")
    ap.add_argument("--bytes", default=DEFAULT, help="first bytes to make notes for, comma separated (default %s)" % DEFAULT)
    ap.add_argument("--frames", type=int, default=6, help="hex dumps in each note (default 6)")
    ap.add_argument("--iq-count", type=int, default=2, help="IQ snippets per satellite (default 2)")
    ap.add_argument("--beacons", metavar="KEYS", help="make notes for beacon channels instead of first bytes: %s (comma separated)" % ",".join(sorted(BEACONS)))
    ap.add_argument("--joplin-token", help="put the notes straight into Joplin (Tools > Options > Web Clipper: enable it, copy the token)")
    ap.add_argument("--notebook", default="Satellite Decodes", help="Joplin notebook for the notes (default Satellite Decodes)")
    ap.add_argument("--append", metavar="NOTE", help="with --joplin-token: add to the end of this existing note instead of making a new one")
    a = ap.parse_args(argv)
    if a.joplin_token:
        a._joplin = Joplin(a.joplin_token)
    if a.beacons:
        for k in [x.strip().lower() for x in a.beacons.split(",") if x.strip()]:
            if k not in BEACONS:
                print("unknown beacon %s (known: %s)" % (k, ",".join(sorted(BEACONS))), file=sys.stderr)
                continue
            make_beacon(k, a)
        return
    for b in [x.strip().lower() for x in a.bytes.split(",") if x.strip()]:
        if b not in SATS:
            print("unknown first byte %s (known: %s)" % (b, ",".join(sorted(SATS))), file=sys.stderr)
            continue
        make(b, a)


if __name__ == "__main__":
    main()
