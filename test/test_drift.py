# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""The live decoder retries a header-OK / CRC-bad frame with a few steady Doppler rates removed."""
import os
import sys
import types

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lora_decode as L  # noqa: E402


def test_deramp_cancels_a_ramp():
    fs, rate = 125000.0, 100.0
    t = np.arange(20000) / fs
    ramp = np.exp(1j * np.pi * rate * t * t).astype(np.complex64)
    z = L.deramp(ramp, rate, fs)
    assert np.allclose(z, 1.0, atol=1e-3)


def test_try_drift_stops_at_first_good_rate(monkeypatch):
    seen = []

    def fake(y, sf, bw, f, opts, algs, tried, label):
        seen.append(1)
        ok = len(seen) == 3                                  # the third rate in the grid works
        return (types.SimpleNamespace(crc_valid=ok), "xhonneux", 8, "hard", sf, bw), (sf, bw)

    monkeypatch.setattr(L, "_try", fake)
    tried = []
    best, rate = L.try_drift(np.zeros(1000, np.complex64), 8, 62500, 436.35e6, 125000.0, {}, tried)
    assert rate == L.DRIFT_GRID[2] and best is not None and len(seen) == 3
    assert "CRC ok" in tried[-1]


def test_try_drift_gives_up(monkeypatch):
    def fake(*a, **k):
        return (types.SimpleNamespace(crc_valid=False), "x", 8, "hard", 8, 62500), (8, 62500)
    monkeypatch.setattr(L, "_try", fake)
    tried = []
    assert L.try_drift(np.zeros(1000, np.complex64), 8, 62500, 436e6, 125000.0, {}, tried) == (None, None)
    assert "still bad" in tried[-1]


def test_clock_grid_gives_up_when_out_of_time(monkeypatch):
    calls = []

    def fake(*a, **k):
        calls.append(1)
        return (types.SimpleNamespace(crc_valid=False), "x", 8, "hard", 8, 62500), (8, 62500)
    monkeypatch.setattr(L, "_try", fake)
    tried = []
    assert L.try_ppm(np.zeros(1000, np.complex64), 8, 62500, 436e6, {}, tried, budget_s=-1.0) == (None, None)
    assert not calls and "out of time" in tried[-1]


def test_retries_use_the_alias_that_decoded_the_header(monkeypatch):
    """Detected as SF10/125k, header decodes only as the same-slope SF8/62.5k: drift/clock retries run at SF8/62.5k."""
    pkt = types.SimpleNamespace(crc_valid=False, payload_bytes=[1, 2, 3], payload_text="", snr_est=None, freq_offset_hz=None)
    bad = (pkt, "xhonneux", 8, "hard", 8, 62500)
    calls = {}

    def fake_try(y, sf, bw, f, opts, algs, tried, label):
        return (None, None) if label is None else (bad, (8, 62500))

    def fake_drift(y, sf, bw, f, fs, opts, tried):
        calls["drift"] = (sf, bw, fs)
        return None, None

    def fake_ppm(y, sf, bw, f, opts, tried, ldro=False, budget_s=None):
        calls.setdefault("ppm", []).append((sf, bw, ldro))
        return None, None

    monkeypatch.setattr(L, "HAVE_SOFTLORA", True)
    monkeypatch.setattr(L, "_try", fake_try)
    monkeypatch.setattr(L, "try_drift", fake_drift)
    monkeypatch.setattr(L, "try_ppm", fake_ppm)
    monkeypatch.setattr(L, "extract_channel", lambda iq, fs, c, f, out_fs: np.zeros(1000, np.complex64))
    out = L.decode(np.zeros(1000, np.complex64), 250000.0, 436e6, 436.35e6, 10, 125000, dict(ldro=False))
    assert calls["drift"] == (8, 62500, 125000.0)
    assert calls["ppm"][0][:2] == (8, 62500)
    assert out["decoded"] and out["crc_ok"] is False


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
