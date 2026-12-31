#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Give the Joplin survey notes that are the same satellite one common name.

TinyGS survey entries (SURV-251c, Surve-260827-K4KDR, ...) are placeholders for frames nobody had a name for.  Once a channel is matched
to an identified satellite, the survey note is renamed to  <satellite> (NORAD) = <survey names>, <MHz>  so it sorts and searches under
one name.  A "?" after a name marks a lead, not an identification.  The body of the note is not touched.

    python3 tools/joplin_alias.py --joplin-token TOKEN            # shows what it would rename
    python3 tools/joplin_alias.py --joplin-token TOKEN --apply    # renames them

Safe to repeat: a note already carrying its new title is left alone, and a note that is not there is reported, not made.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import satnotes  # noqa: E402

# old title -> new title.  Channels come from the Joplin survey notes; matches from docs/example-results.md.
RENAMES = [
    ("SURV-251c", "Polytech Universe-4 (61747) = SURV-251c = Surve-260827-K4KDR, 435.25"),
    ("SURV-251b", "2026-257D Germes 4 (101391) = SURV-251b = Surve-260213, 436.35"),
    ("SURVE-251228-K4KDR", "2025-313AF Vladivostok-2 (67277) = SURVE-251228-K4KDR = Surve-251228C-K4KDR, 436.08"),
    ("Surve-251228B-K4KDR", "2025-313AD SM-3.1 (67275) beacon = Surve-251228B-K4KDR, 436.175"),
    ("Surve-251230-K4KDR", "2025-313V (67267) = Surve-251230-K4KDR, 436.995"),
    ("Surve-260427-K4KDR", "COSMOS 2607"),
    ("Surve-260425-K4KDR", "COSMOS 2608"),
    ("Surve-260423-K4KDR", "COSMOS 2605"),
    ("Surve-250803-K4KDR", "AstroLine-3? (64886) second TX = Surve-250803-K4KDR, 437.36"),
]


def plan(titles):
    """[(old, new, state)] with state 'rename', 'done' (new title already there) or 'missing'; titles = set of lower-case titles."""
    out = []
    for old, new in RENAMES:
        if new.lower() in titles:
            out.append((old, new, "done"))
        elif old.lower() in titles:
            out.append((old, new, "rename"))
        else:
            out.append((old, new, "missing"))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--joplin-token", required=True)
    ap.add_argument("--notebook", default="Satellite Decodes")
    ap.add_argument("--apply", action="store_true", help="rename (without this, only show)")
    a = ap.parse_args(argv)
    j = satnotes.Joplin(a.joplin_token)
    nb = j.folder(a.notebook)
    if not nb:
        raise SystemExit("no notebook called %r in Joplin" % a.notebook)
    notes, page = {}, 1
    while True:
        r = j.call("GET", "/folders/%s/notes" % nb["id"], page=page, fields="id,title")
        for n in r["items"]:
            notes.setdefault(n["title"].strip().lower(), n["id"])
        if not r.get("has_more"):
            break
        page += 1
    import json
    for old, new, state in plan(set(notes)):
        if state == "rename" and a.apply:
            j.call("PUT", "/notes/%s" % notes[old.lower()], json.dumps({"title": new}).encode(), {"Content-Type": "application/json"})
            print("renamed   %s  ->  %s" % (old, new))
        elif state == "rename":
            print("would rename  %s  ->  %s" % (old, new))
        elif state == "done":
            print("already       %s" % new)
        else:
            print("not found     %s" % old)
    if not a.apply:
        print("(nothing changed; add --apply to rename)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
