#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Find Joplin notes that are the same satellite under different names, and merge them.

A note's title is matched to a satellite by its NORAD number, its launch designator (2025-313AF), its given name (Vladivostok-2,
Polytech Universe-4) or a TinyGS survey name (Surve-251228C-K4KDR, SURV-251c).  Notes that land on the same satellite are one group.

    python3 tools/joplin_dupes.py --joplin-token "$JTOKEN"                    # list the groups (changes nothing)
    python3 tools/joplin_dupes.py --joplin-token "$JTOKEN" --merge all        # merge every group
    python3 tools/joplin_dupes.py --joplin-token "$JTOKEN" --merge 2,5        # merge groups 2 and 5 only
    python3 tools/joplin_dupes.py --joplin-token "$JTOKEN" --ids [--apply]      # add 'NORAD n, designator' as the first line where a note has neither
    python3 tools/joplin_dupes.py --joplin-token "$JTOKEN" --retitle [--apply]  # long titles from an earlier version -> given name only

A merge keeps the note with the most text, renames it to the given name alone (Vladivostok-2; a satellite with no given name gets its designator; --keep-title leaves the title), appends each other note's text to it under "Merged from: <old title>", and moves the other
note to Joplin's trash (Tools > trash, so it can be restored).  The original text of every merged note is also written to
joplin-merge-backup-<time>.json next to where you run this.  Safe to repeat.
"""
import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import satnotes  # noqa: E402

# NORAD -> names a note may carry (designator and NORAD number are found by their own pattern).  Survey names are placeholders for
# frames nobody had a name for; their satellite is from docs/example-results.md ("?" leads included).
EXTRA = {
    61747: ["Polytech Universe-4", "Surve-260827-K4KDR", "SURV-251c"],
    61745: ["Polytech Universe-5"],
    101391: ["Germes 4", "Surve-260213", "SURV-251b"],   # TinyGS packets on 436.35 start 4d = 2026-257D (read 2026-12-31)
    67277: ["Vladivostok-2", "SURVE-251228-K4KDR", "Surve-251228C-K4KDR", "Surv_CSTP_261114_C"],
    67276: ["Surv_CSTP_261114_D"],
    67275: ["SM-3.1", "Surve-251228B-K4KDR", "Surve-260325-PE2BZ"],   # 260325 packets start 40 = AD (TinyGS lists 67277)
    67267: ["Surve-251230-K4KDR"],
    64886: ["AstroLine-3", "Surve-250803-K4KDR"],
    67680: ["COSMOS 2606", "COSMOS-2606", "Surve-260422-PE2BZ"],
    67679: ["COSMOS 2605", "Surve-260423-K4KDR"],
    67681: ["COSMOS 2607", "Surve-260427-K4KDR"],
    67682: ["COSMOS 2608", "Surve-260425-K4KDR"],
    101393: ["Surv_CSTP_261114_A"],
    57183: ["Rassvet-1 No.2"],
    57191: ["Polytech Universe-3"],
    57202: ["CSTP-1.1", "CSTP 1.1"],
    57186: ["CSTP-1.2", "CSTP 1.2"],
    61777: ["CSTP-2.1", "Surve-260707-K4KDR"],
    61775: ["CSTP-2.2"],
}
# designators for EXTRA-only satellites (only those known for sure)
EXTRA_DESIG = {61747: "2024-199N", 57202: "2023-091AN", 67679: "2026-023F", 67680: "2026-023G", 67681: "2026-023H", 67682: "2026-023J"}
DESIG = re.compile(r"(?<![A-Za-z0-9])(20\d\d-\d{3}[A-Z]{1,2})(?![A-Za-z0-9])")


def identities():
    """([(NORAD, designator or '', [names])]) from satnotes' tables and EXTRA."""
    ids = {}

    def add(n, d, names):
        ids.setdefault(n, ["", []])
        ids[n][0] = ids[n][0] or d
        for x in names:
            if x and x not in ids[n][1]:
                ids[n][1].append(x)
    for d, n, name, _ in satnotes.SATS.values():
        add(n, d, [name])
    for key, row in satnotes.BEACONS.items():
        add(row[1], row[0], [row[2]])
    for n, names in EXTRA.items():
        add(n, EXTRA_DESIG.get(n, ""), names)
    return ids


def given_title(norad, ids):
    """The note title: the given name alone (Vladivostok-2); a satellite with no given name is titled by its designator.
    A survey name is never a given name."""
    d, names = ids[norad]
    given = [x for x in names if not re.match(r"(?i)surv", x)]
    return given[0].replace("_", " ") if given else (d or "NORAD %d" % norad)


def long_title(norad, ids):
    """The title earlier versions of this tool gave a merged note: '<designator> <name> (<NORAD>)'."""
    d, names = ids[norad]
    given = [x for x in names if not re.match(r"(?i)surv", x)]
    return " ".join(x for x in [d, given[0].replace("_", " ") if given else ""] if x) + " (%d)" % norad


def ids_line(norad, ids):
    """'NORAD 67277, 2025-313AF': the first line of a satellite note, so a title with only the given name stays searchable by number."""
    d = ids[norad][0]
    return "NORAD %d%s" % (norad, ", " + d if d else "")


def lacks_ids(body, norad, ids):
    """True when the note text has neither the NORAD number nor the designator."""
    d = ids[norad][0]
    return str(norad) not in body and not (d and d.lower() in body.lower())


def with_ids(body, norad, ids):
    return body if not lacks_ids(body, norad, ids) else ids_line(norad, ids) + "\n\n" + body


def retitle(notes, ids):
    """[(note, new title)] for notes still carrying the long '<designator> <name> (<NORAD>)' title."""
    out = []
    for note in notes:
        for n in ids:
            if note["title"].strip() == long_title(n, ids) and given_title(n, ids) != note["title"].strip():
                out.append((note, given_title(n, ids)))
                break
    return out


def name_re(name):
    """A name matches whatever separators (space, _ , -) the note used, and only as a whole word."""
    parts = [re.escape(p) for p in re.split(r"[\s_\-]+", name.strip()) if p]
    return re.compile(r"(?<![a-z0-9])" + r"[\s_\-]*".join(parts) + r"(?![a-z0-9])", re.I)


def satellites_in(title, ids, regs):
    """The set of NORAD numbers a note title points at."""
    found = set()
    for m in DESIG.finditer(title):
        for n, (d, _) in ids.items():
            if d and d.lower() == m.group(1).lower():
                found.add(n)
    for m in re.finditer(r"(?<![0-9])(\d{5,6})(?![0-9])", title):
        if int(m.group(1)) in ids:
            found.add(int(m.group(1)))
    for n, rs in regs.items():
        if any(r.search(title) for r in rs):
            found.add(n)
    return found


TX_NOTE = re.compile(r"\(\s*[\d.]+\s*(?:MHz\s*)?(?:frames|beacon)\s*\)\s*$", re.I)   # 'SM-3.1 (436.175 beacon)': one transmitter's note, never merged back


def groups(notes):
    """[[note, ...]] where notes share a satellite (or an identical title).  A note naming two satellites joins both groups."""
    ids = identities()
    regs = {n: [name_re(x) for x in v[1]] for n, v in ids.items()}
    by = {}
    for note in notes:
        if TX_NOTE.search(note["title"].strip()):
            continue
        keys = {("n", n) for n in satellites_in(note["title"], ids, regs)}
        if not keys:
            keys = {("t", re.sub(r"[^a-z0-9]", "", note["title"].lower()))}
        for k in keys:
            by.setdefault(k, []).append(note)
    seen, out = set(), []
    for k, lst in by.items():
        if len(lst) < 2:
            continue
        sig = tuple(sorted(n["id"] for n in lst))
        if sig in seen:
            continue
        seen.add(sig)
        out.append((k, sorted(lst, key=lambda n: -len(n.get("body") or ""))))
    out.sort(key=lambda g: (g[0][0] != "n", g[0][1]))
    return out


def fetch(j, notebook):
    nb = j.folder(notebook)
    if not nb:
        raise SystemExit("no notebook called %r in Joplin" % notebook)
    notes, page = [], 1
    while True:
        r = j.call("GET", "/folders/%s/notes" % nb["id"], page=page, fields="id,title,body,updated_time")
        notes += r["items"]
        if not r.get("has_more"):
            return notes
        page += 1


def label(key, ids):
    if key[0] == "n":
        d, names = ids[key[1]]
        return given_title(key[1], ids)
    return "same title"


def show(gs, ids):
    for i, (key, lst) in enumerate(gs, 1):
        print("group %d: becomes  %s" % (i, label(key, ids)))
        for k, n in enumerate(lst):
            body = n.get("body") or ""
            print("  %s %s  %5d chars, %d pictures/files, edited %s  %s" % (
                "keep ->" if k == 0 else "        ", n["id"][:6], len(body), len(re.findall(r"\(:/[0-9a-f]{32}\)", body)),
                time.strftime("%Y-%m-%d", time.gmtime((n.get("updated_time") or 0) / 1000)), n["title"]))


def split_section(notes, text, norad, ids):
    """(note, section text, heading line) for the first note holding a '## Merged from: ...text...' section, and the body without it."""
    pat = re.compile(r"\n*---\n+(## Merged from: ([^\n]*)\n.*?)(?=\n+---\n+## Merged from: |\Z)", re.S)
    for note in notes:
        body = note.get("body") or ""
        for m in pat.finditer(body):
            if text.lower() in m.group(2).lower():
                return note, m.group(1).strip(), m.group(2), (body[:m.start()] + body[m.end():]).rstrip() + "\n"
    return None


def chunks(body):
    """[(start, end, heading line or '')] : the text before the first '## ' heading, then one chunk per '## ' heading (its section,
    with the '---' separator in front of it)."""
    heads = [m.start() for m in re.finditer(r"(?m)^## ", body)]
    marks = [0] + heads
    out = []
    for i, st in enumerate(marks):
        en = marks[i + 1] if i + 1 < len(marks) else len(body)
        head = body[st:en].split("\n", 1)[0] if i else ""
        out.append((st, en, head))
    return out


def carve(body, takes):
    """(taken text, rest of body) : the sections whose heading holds one of the words in takes are moved out."""
    ch = chunks(body)
    keep, taken = [], []
    for st, en, head in ch:
        text = body[st:en]
        (taken if head and any(t.lower() in head.lower() for t in takes) else keep).append(text)
    clean = lambda t: re.sub(r"(\n\s*---\s*)+\Z", "\n", t.rstrip() + "\n")
    return "\n\n".join(clean(t).strip() for t in taken), "\n\n---\n\n".join(x for x in (clean(t).strip() for t in keep) if x) + "\n"


def merge(j, gs, picked, ids, rename=True):
    backup = {}
    for i, (key, lst) in enumerate(gs, 1):
        if i not in picked:
            continue
        keep, rest = lst[0], lst[1:]
        body = keep.get("body") or ""
        add = ""
        for n in rest:
            text = (n.get("body") or "").strip()
            backup[n["id"]] = {"title": n["title"], "body": n.get("body")}
            if text and text in body:
                continue
            add += "\n\n---\n\n## Merged from: %s\n\n%s\n" % (n["title"], text) if text else "\n\n---\n\n## Merged from: %s (no text)\n" % n["title"]
        backup[keep["id"]] = {"title": keep["title"], "body": keep.get("body")}
        put = {}
        if add:
            put["body"] = body.rstrip() + add
        if key[0] == "n":
            put["body"] = with_ids(put.get("body", body), key[1], ids)
            if put["body"] == body:
                del put["body"]
        if rename and key[0] == "n" and given_title(key[1], ids) != keep["title"]:
            put["title"] = given_title(key[1], ids)
        if put:
            j.call("PUT", "/notes/%s" % keep["id"], json.dumps(put).encode(), {"Content-Type": "application/json"})
        for n in rest:
            j.call("DELETE", "/notes/%s" % n["id"])
        print("merged group %d into %s: %s  (%d note(s) moved to the trash)" % (i, keep["id"][:6], put.get("title", keep["title"]), len(rest)))
    if backup:
        name = "joplin-merge-backup-%s-%d.json" % (time.strftime("%Y%m%d-%H%M%S"), time.time_ns() // 1000 % 1000000)
        with open(name, "w") as f:
            json.dump(backup, f, indent=1)
        print("original text of every merged note: %s" % os.path.abspath(name))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--joplin-token", required=True)
    ap.add_argument("--notebook", default="Satellite Decodes")
    ap.add_argument("--keep-title", action="store_true", help="do not rename the kept note to its given name")
    ap.add_argument("--retitle", action="store_true", help="give notes titled '<designator> <name> (<NORAD>)' the given name alone (shows; add --apply)")
    ap.add_argument("--ids", action="store_true", help="put 'NORAD n, designator' on the first line of each satellite note that has neither (shows; add --apply)")
    ap.add_argument("--apply", action="store_true", help="with --retitle or --ids: do it")
    ap.add_argument("--show", metavar="TEXT", help="print the notes whose title contains TEXT: size, the '## Merged from' headings and the first lines (changes nothing)")
    ap.add_argument("--split", metavar="TEXT", help="move the '## Merged from: ...TEXT...' section out of the note it was merged into, into the note for satellite --to (made if missing); add --apply")
    ap.add_argument("--to", type=int, metavar="NORAD", help="with --split: the satellite the section belongs to")
    ap.add_argument("--pictures", metavar="TEXT", help="save the pictures of the notes whose title contains TEXT to --out (changes nothing in Joplin)")
    ap.add_argument("--out", default="joplin-pictures", help="folder for --pictures (default joplin-pictures)")
    ap.add_argument("--carve", metavar="TITLE", help="list the sections ('## ' headings) of the note titled TITLE; with --take and --as, move those sections into a new note (add --apply)")
    ap.add_argument("--take", action="append", default=[], metavar="WORDS", help="with --carve: a heading holds these words (repeat for more sections)")
    ap.add_argument("--keep-as", metavar="TITLE", help="with --carve --take: also give the note that keeps the other sections this title")
    ap.add_argument("--as", dest="as_title", metavar="NEW TITLE", help="with --carve --take: the title of the new note")
    ap.add_argument("--merge", help="'all' or group numbers like 1,3 (without this, only list)")
    a = ap.parse_args(argv)
    j = satnotes.Joplin(a.joplin_token)
    notes = fetch(j, a.notebook)
    gs = groups(notes)
    ids = identities()
    if a.carve:
        hit = [n for n in notes if n["title"].strip().lower() == a.carve.strip().lower()]
        if len(hit) != 1:
            raise SystemExit("%d notes titled %r (need exactly one)" % (len(hit), a.carve))
        note = hit[0]
        body = note.get("body") or ""
        if not a.take:
            for k, (st, en, head) in enumerate(chunks(body)):
                print("%2d  %5d chars  %s" % (k, en - st, head or "(top of the note)"))
            print("(add --take WORDS --as 'NEW TITLE' to move sections out)")
            return 0
        if not a.as_title:
            raise SystemExit("--take needs --as 'NEW TITLE'")
        taken, rest = carve(body, a.take)
        if not taken.strip():
            raise SystemExit("no heading holds %s" % a.take)
        regs = {n: [name_re(x) for x in v[1]] for n, v in ids.items()}
        sats = satellites_in(note["title"], ids, regs)
        newbody = taken + "\n"
        if len(sats) == 1:
            newbody = with_ids(newbody, next(iter(sats)), ids)
        newbody = newbody.rstrip() + "\n\n---\n\nSame satellite, other transmitter: see the note '%s'.\n" % note["title"]
        rest = rest.rstrip() + "\n\n---\n\nSame satellite, other transmitter: see the note '%s'.\n" % a.as_title
        newbody = newbody.replace("see the note '%s'" % note["title"], "see the note '%s'" % (a.keep_as or note["title"]))
        print("move %d chars out of %r into a new note %r; %r keeps %d chars" % (len(taken), note["title"], a.as_title, note["title"], len(rest)))
        if not a.apply:
            print("(nothing changed; add --apply)")
            return 0
        name = "joplin-carve-backup-%s.json" % time.strftime("%Y%m%d-%H%M%S")
        with open(name, "w") as f:
            json.dump({note["id"]: {"title": note["title"], "body": body}}, f, indent=1)
        hdr = {"Content-Type": "application/json"}
        j.call("POST", "/notes", json.dumps({"title": a.as_title, "body": newbody, "parent_id": j.folder(a.notebook)["id"]}).encode(), hdr)
        put = {"body": rest}
        if a.keep_as:
            put["title"] = a.keep_as
        j.call("PUT", "/notes/%s" % note["id"], json.dumps(put).encode(), hdr)
        print("done; original in %s" % os.path.abspath(name))
        return 0
    if a.pictures:
        import urllib.parse
        import urllib.request
        os.makedirs(a.out, exist_ok=True)
        count = 0
        for note in notes:
            if a.pictures.lower() not in note["title"].lower():
                continue
            for k, rid in enumerate(dict.fromkeys(re.findall(r"\(:/([0-9a-f]{32})\)", note.get("body") or "")), 1):
                meta = j.call("GET", "/resources/%s" % rid, fields="id,mime,title")
                ext = (meta.get("mime") or "image/png").split("/")[-1].replace("jpeg", "jpg")
                name = os.path.join(a.out, "%s-%d.%s" % (re.sub(r"[^A-Za-z0-9]+", "-", note["title"])[:30].strip("-"), k, ext))
                url = "%s/resources/%s/file?%s" % (j.base, rid, urllib.parse.urlencode({"token": j.token}))
                with open(name, "wb") as f:
                    f.write(urllib.request.urlopen(url, timeout=60).read())
                print("saved", name)
                count += 1
        print("%d picture(s) in %s" % (count, os.path.abspath(a.out)))
        return 0
    if a.split:
        if a.to not in ids:
            raise SystemExit("--to needs a NORAD number I know, e.g. --to 101391")
        r = split_section(notes, a.split, a.to, ids)
        if not r:
            raise SystemExit("no '## Merged from' section matching %r" % a.split)
        src, sect, head, rest = r
        regs = {n: [name_re(x) for x in v[1]] for n, v in ids.items()}
        dest = next((n for n in notes if n["id"] != src["id"] and satellites_in(n["title"], ids, regs) == {a.to}), None)
        title = given_title(a.to, ids)
        print("take %d chars out of %r and put them in %s" % (len(sect), src["title"], ("the note %r" % dest["title"]) if dest else "a new note %r" % title))
        if not a.apply:
            print("(nothing changed; add --apply)")
            return 0
        name = "joplin-split-backup-%s.json" % time.strftime("%Y%m%d-%H%M%S")
        with open(name, "w") as f:
            json.dump({src["id"]: {"title": src["title"], "body": src.get("body")}, **({dest["id"]: {"title": dest["title"], "body": dest.get("body")}} if dest else {})}, f, indent=1)
        hdr = {"Content-Type": "application/json"}
        if dest:
            j.call("PUT", "/notes/%s" % dest["id"], json.dumps({"body": (dest.get("body") or "").rstrip() + "\n\n---\n\n" + sect + "\n"}).encode(), hdr)
        else:
            body = with_ids(sect.split("\n", 1)[1].strip() if "\n" in sect else "", a.to, ids)
            j.call("POST", "/notes", json.dumps({"title": title, "body": body, "parent_id": j.folder(a.notebook)["id"]}).encode(), hdr)
        j.call("PUT", "/notes/%s" % src["id"], json.dumps({"body": rest}).encode(), hdr)
        print("done; originals in %s" % os.path.abspath(name))
        return 0
    if a.show:
        for note in notes:
            if a.show.lower() in note["title"].lower():
                body = note.get("body") or ""
                print("== %s  %s  %d chars, edited %s" % (note["id"][:6], note["title"], len(body), time.strftime("%Y-%m-%d %H:%M", time.gmtime((note.get("updated_time") or 0) / 1000))))
                for line in body.splitlines()[:6]:
                    print("   | " + line[:110])
                for line in body.splitlines():
                    if line.startswith("## "):
                        print("   # " + line[:110])
        return 0
    if a.ids:
        regs = {n: [name_re(x) for x in v[1]] for n, v in ids.items()}
        todo = []
        for note in notes:
            sats = satellites_in(note["title"], ids, regs)
            if len(sats) == 1:
                n = next(iter(sats))
                if lacks_ids(note.get("body") or "", n, ids):
                    todo.append((note, n))
        for note, n in todo:
            if a.apply:
                j.call("PUT", "/notes/%s" % note["id"], json.dumps({"body": with_ids(note.get("body") or "", n, ids)}).encode(), {"Content-Type": "application/json"})
            print("%s  %-36s  %s" % ("added" if a.apply else "would add", note["title"][:36], ids_line(n, ids)))
        print("%d note(s)%s" % (len(todo), "" if a.apply else " (nothing changed; add --apply)"))
        return 0
    if a.retitle:
        todo = retitle(notes, ids)
        for note, new in todo:
            if a.apply:
                j.call("PUT", "/notes/%s" % note["id"], json.dumps({"title": new}).encode(), {"Content-Type": "application/json"})
            print("%s  %s  ->  %s" % ("retitled" if a.apply else "would retitle", note["title"], new))
        print("%d note(s)%s" % (len(todo), "" if a.apply else " (nothing changed; add --apply)"))
        return 0
    print("%d notes in %s; %d group(s) of notes about the same satellite" % (len(notes), a.notebook, len(gs)))
    show(gs, ids)
    if not gs:
        return 0
    if not a.merge:
        print("(nothing changed; the note marked keep stays, the others are appended to it. Add --merge all, or --merge 1,3)")
        return 0
    picked = set(range(1, len(gs) + 1)) if a.merge == "all" else {int(x) for x in a.merge.split(",") if x.strip().isdigit()}
    merge(j, gs, picked, ids, not a.keep_title)
    return 0


if __name__ == "__main__":
    sys.exit(main())
