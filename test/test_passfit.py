# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/passfit.py: frames of one first byte are grouped into passes (no orbit fit needed)."""
import io, json, os, sys, tempfile
from contextlib import redirect_stdout
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import passfit

d = tempfile.mkdtemp()
p = os.path.join(d, "det.jsonl")
def row(t, f, byte, ok=True, n=260):
    return json.dumps(dict(t=t, f_hz=f * 1e6, payload_hex=(byte + "00" * 200)[:n], crc_ok=ok))
rows = [row("2026-01-01T03:00:00.000Z", 435.059, "4b"), row("2026-01-01T03:01:00.000Z", 435.058, "4b"),
        row("2026-01-01T03:02:00.000Z", 435.056, "4b"), row("2026-01-01T03:03:00.000Z", 435.054, "4b"),
        row("2026-01-01T03:03:30.000Z", 435.053, "4b", ok=False),          # bad CRC: listed in the frames, not fitted
        row("2026-01-01T09:00:00.000Z", 435.050, "4b"),                    # a lone frame hours later: its own pass
        row("2026-01-01T03:02:30.000Z", 435.200, "4c"),                    # another first byte
        row("2026-01-01T03:02:40.000Z", 435.060, "4b", n=136),             # not a 130-byte frame
        "not json"]
open(p, "w").write("\n".join(rows) + "\n")
fr = passfit.load_frames(p, "4b")
assert len(fr) == 6 and [f[2] for f in fr].count(False) == 1, fr
assert len(passfit.load_frames(p, "4C")) == 1                               # case does not matter
ps = passfit.split_passes([f for f in fr if f[2]], 20)
assert [len(x) for x in ps] == [4, 1], [len(x) for x in ps]
assert len(passfit.split_passes([f for f in fr if f[2]], 600)) == 1         # a long enough gap joins them
buf = io.StringIO()
with redirect_stdout(buf):
    assert passfit.main(["--byte", "4b", "--detections", p, "--list"]) == 0
out = buf.getvalue()
assert "4 frame(s)" in out and "skip" in out and "435.0540-435.0590" in out, out
with redirect_stdout(io.StringIO()):
    assert passfit.main(["--byte", "99", "--detections", p, "--list"]) == 1   # nothing to do
# a channel instead of a first byte: frames of any length, a first byte narrows it
beacon = json.dumps(dict(t="2026-01-01T05:00:00.000Z", f_hz=437.570e6, payload_hex="00027ec03e" + "00" * 63, crc_ok=True))
open(p, "a").write(beacon + "\n")
ch = passfit.load_frames(p, None, (437.5, 437.6))
assert len(ch) == 1 and ch[0][1] > 437.5, ch                                # the 68-byte beacon is taken
assert len(passfit.load_frames(p, "4b", (435.0, 435.1))) == 7               # every length on the channel, first byte 4b
assert len(passfit.load_frames(p, None, (435.0, 435.1))) == 7
assert len(passfit.load_frames(p, "00", (437.5, 437.6))) == 1
buf = io.StringIO()
with redirect_stdout(buf):
    assert passfit.main(["--mhz", "437.5", "437.6", "--detections", p, "--list"]) == 0
assert "1 frame(s)" in buf.getvalue(), buf.getvalue()
# --len separates the two kinds of frame on one channel
open(p, "a").write(row("2026-01-01T05:01:00.000Z", 437.571, "4b") + "\n")       # a 130-byte frame on the beacon channel
assert len(passfit.load_frames(p, None, (437.5, 437.6))) == 2
assert len(passfit.load_frames(p, None, (437.5, 437.6), 68)) == 1
assert len(passfit.load_frames(p, None, (437.5, 437.6), 130)) == 1
assert len(passfit.load_frames(p, "4b", None, 130)) == 7
assert len(passfit.load_frames(p, "4b", None, 68)) == 0
print("passfit OK")
