# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
# Test and IQ recording by Vasilis Nazaris (nazarisb), issue #1; recorded with an RTL-SDR V3 at 250 kS/s.
"""Regression test for N6RFM/lorascan issue #1."""

import json
from pathlib import Path
import numpy as np
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lora_decode as L

ROOT = Path(__file__).resolve().parent / "data" / "tianqi_rtlsdr"


def test_tianqi_rtlsdr():
    meta = json.loads(
        (ROOT / "tianqi_metadata.json").read_text()
    )
    y = np.load(ROOT / "tianqi_baseband.npy",
                allow_pickle=False)
    expected = (ROOT / "expected_payload.hex").read_text().strip()

    fs = meta["fs"]
    bw = meta["bw"]
    sf = meta["sf"]
    center = meta["slice_center_hz"]
    f_est = meta["f_est_hz"]

    # Restore the original detector frequency offset.
    n = np.arange(len(y), dtype=np.float64)
    x = (y * np.exp(
        2j * np.pi * (f_est - center) * n / fs
    )).astype(np.complex64)

    recovered = L.extract_channel(
        x, fs, center, f_est, 2 * bw
    )

    assert recovered.shape == y.shape
    np.testing.assert_allclose(
        recovered, y, rtol=1e-5, atol=1e-6
    )

    result = L.decode(
        x, fs, center, f_est, sf, bw, {"ldro": True}
    )

    assert result["decoded"]
    assert result["crc_ok"]
    assert result["payload_hex"].lower() == expected.lower()


if __name__ == "__main__":
    test_tianqi_rtlsdr()
    print("PASS: Tianqi RTL-SDR regression test")
