# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Synthetic LoRa transmitter, used ONLY by the simulator and self-tests.

`encode_symbols` / `modulate` are adapted from softlora 0.5.3 tests/tx_helpers.py
(MIT licence, LibreCube / Hamza Hassan). They need softlora.coding for the
whitening table and CRC; without softlora, `modulate` falls back to random data
symbols (detectable but not decodable).
"""
import numpy as np

from lora_detect import chirps

try:                                    # present on the machine that runs the scanner
    from softlora.coding import _WHITENING_BYTES, calc_lora_crc16
    HAVE_CODING = True
except Exception:                       # pragma: no cover
    HAVE_CODING = False


def _ungray(grayed):
    s = int(grayed)
    shift = 1
    while shift < 32:
        s ^= s >> shift
        shift <<= 1
    return s


def _hamming_encode(nibbles, cr):
    """Encode nibbles as (cr+4)-bit codewords (matches hamming_decode)."""
    out = np.zeros(len(nibbles), dtype=np.uint8)
    for i, nib in enumerate(nibbles):
        d = [(int(nib) >> b) & 1 for b in range(4)]
        cw = d[:]
        cw.append(d[0] ^ d[1] ^ d[2])
        cw.append(d[1] ^ d[2] ^ d[3])
        cw.append(d[0] ^ d[1] ^ d[3])
        if cr == 4:
            cw.append(sum(cw) % 2)
        val = 0
        for bit in cw:
            val = (val << 1) | bit
        out[i] = val
    return out


def _interleave_tx(coded_bytes, sf, cr, is_header=False):
    """Inverse of deinterleave: cw_len coded bytes -> cw_len symbols."""
    sf_app = (sf - 2) if is_header else sf
    cw_len = 8 if is_header else (cr + 4)
    deinter = np.zeros((sf_app, cw_len), dtype=np.uint8)
    for r in range(sf_app):
        for c in range(cw_len):
            deinter[r, c] = (int(coded_bytes[r]) >> (cw_len - 1 - c)) & 1
    symbols = np.zeros(cw_len, dtype=np.uint16)
    for c in range(cw_len):
        val = 0
        for j in range(sf_app):
            bit = int(deinter[(c - j - 1) % sf_app, c])
            val = (val << 1) | bit
        symbols[c] = val
    return symbols


def _gray_tx(symbols, sf, is_header=False, ldro=False):
    """Inverse of gray_coding_rx."""
    out = []
    for s in symbols:
        if is_header or ldro:
            out.append(4 * _ungray(int(s)))
        else:
            out.append((_ungray(int(s)) + 1) % (2 ** sf))
    return np.array(out, dtype=np.uint16)


def encode_symbols(payload_bytes, sf, cr=1, has_crc=True, impl_header=True):
    """Data-symbol bin indices for a packet (implicit-header framing, as in softlora's tests)."""
    data = np.frombuffer(bytes(payload_bytes), dtype=np.uint8)
    plist = [int(b) for b in data]
    if has_crc:
        crc = calc_lora_crc16(data)
        plist.extend([int(crc[0]), int(crc[1])])
    nibbles = []
    for i in range(len(data)):
        ws = _WHITENING_BYTES[i]
        nibbles.append((data[i] & 0x0F) ^ (ws & 0x0F))
        nibbles.append(((data[i] >> 4) & 0x0F) ^ (ws >> 4))
    for b in plist[len(data):]:
        nibbles.append(b & 0x0F)
        nibbles.append((b >> 4) & 0x0F)
    nibbles = np.array(nibbles, dtype=np.uint8)

    header_data_nibbles = (sf - 2) if impl_header else 3
    header_nib = nibbles[:header_data_nibbles]
    if len(header_nib) < header_data_nibbles:
        header_nib = np.concatenate(
            [header_nib, np.zeros(header_data_nibbles - len(header_nib), dtype=np.uint8)])
    hdr_cw = _hamming_encode(header_nib, 4)
    syms = list(_gray_tx(_interleave_tx(hdr_cw, sf, 1, is_header=True), sf, is_header=True))

    rest = nibbles[header_data_nibbles:]
    n_blocks = int(np.ceil(len(rest) / sf))
    for b in range(n_blocks):
        chunk = rest[b * sf:(b + 1) * sf]
        if len(chunk) < sf:
            chunk = np.concatenate([chunk, np.zeros(sf - len(chunk), dtype=np.uint8)])
        cw = _hamming_encode(chunk, cr)
        syms.extend(_gray_tx(_interleave_tx(cw, sf, cr, False), sf, False))
    return np.array(syms, dtype=np.uint16)


def modulate(payload_bytes, sf, cr=1, has_crc=True, impl_header=True,
             n_preamble=8, n_netid=2, n_sfd_down=2.25, rng=None):
    """Clean baseband packet at fs = BW. Falls back to random data symbols without softlora."""
    N = 2 ** sf
    up, down = chirps(sf)
    up, down = up.astype(np.complex128), down.astype(np.complex128)
    sig = [up] * (n_preamble + n_netid)
    sig += [down] * int(n_sfd_down)
    frac = n_sfd_down - int(n_sfd_down)
    if frac > 0:
        sig.append(down[:int(round(frac * N))])
    if HAVE_CODING:
        syms = encode_symbols(payload_bytes, sf, cr, has_crc, impl_header)
    else:
        rng = rng or np.random.default_rng(0)
        syms = rng.integers(0, N, size=24)
    for s in syms:
        sig.append(np.exp(1j * 2 * np.pi * s * np.arange(N) / N) * up)
    return np.concatenate(sig)
