# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""extract_channel moves a channel to baseband, also when no decimation is needed (input rate = decoder rate)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lora_decode as L


def tone(fs, f_off, n=100000):
    t = np.arange(n) / fs
    return np.exp(2j * np.pi * f_off * t).astype(np.complex64)


def peak_hz(y, out_fs):
    Y = np.abs(np.fft.fftshift(np.fft.fft(y)))
    return (np.argmax(Y) - len(y) // 2) * out_fs / len(y)


def test_no_decimation_offsets():                 # 250 kS/s in, 250 kS/s out (BW 125 kHz, decoder rate 2 x BW)
    fs = 250000.0
    for off in (-23900.0, -60000.0, 0.0, 12345.0, 60000.0):
        y = L.extract_channel(tone(fs, off), fs, 400.285e6, 400.285e6 + off, 250000.0)
        assert len(y) == 100000
        assert abs(peak_hz(y, fs)) < 5.0, off


def test_no_decimation_edge_refused():            # channel edge would pass the edge of the sampled band
    fs = 250000.0
    try:
        L.extract_channel(tone(fs, 80000.0), fs, 400.285e6, 400.285e6 + 80000.0, 250000.0)
    except ValueError as e:
        assert "outside the slice" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_decimation_still_works():                # the old path, 500 kS/s -> 250 kS/s
    fs = 500000.0
    y = L.extract_channel(tone(fs, 40000.0, 200000), fs, 400.0e6, 400.0e6 + 40000.0, 250000.0)
    assert len(y) == 100000
    assert abs(peak_hz(y, 250000.0)) < 5.0
