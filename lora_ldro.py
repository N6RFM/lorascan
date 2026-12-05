# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Decode LoRa packets that were sent with low data rate optimisation (LDRO) on.

LDRO makes each payload symbol carry SF-2 bits instead of SF.  The standard turns it on by itself when a symbol lasts
more than 16 ms (SF11/SF12 at 125 kHz), but a transmitter can force it on at any SF: the Tianqi satellites do, at
SF10 / 125 kHz, so a normal decoder reads the header fine and then gets the payload wrong every time (CRC bad).

softlora 0.5.3 has the LDRO building blocks in softlora.coding but its LoRaDecoder never turns them on.  This module
makes a private copy of softlora.decoder whose two coding calls are LDRO versions, so it can run beside the normal
decoder (nothing global is patched, so it is safe in the decode threads).
"""
import functools
import importlib.util

import numpy as np

try:
    from softlora import coding as _C
    HAVE = True
except Exception:                                       # pragma: no cover
    HAVE = False


def decode_ldro(data_symbols, sf=10, impl_header=False,
                forced_payload_len=None, forced_has_crc=True, forced_cr=1):
    """softlora.coding.decode with the payload blocks read as LDRO (SF-2 bits per symbol)."""
    if impl_header:
        if forced_payload_len is None or forced_payload_len < 1 or forced_payload_len > 255:
            raise ValueError(f"Invalid forced_payload_len={forced_payload_len}")
        if forced_cr < 1 or forced_cr > 4:
            raise ValueError(f"Invalid forced_cr={forced_cr}")
        data_nibbles = list(_C.decode_symbols(data_symbols[:8], sf, cr=1, is_header=True))
        payload_len, has_crc, cr = forced_payload_len, forced_has_crc, forced_cr
    else:
        payload_len, has_crc, cr, hdr_nib = _C.decode_header(data_symbols[:8], sf)
        data_nibbles = list(hdr_nib[5:])
    rdd = cr + 4
    for i in range(0, len(data_symbols[8:]) - rdd + 1, rdd):
        block = data_symbols[8 + i:8 + i + rdd]
        data_nibbles.extend(_C.decode_symbols(block, sf, cr, is_header=False, ldro=True))
    return _C.dewhiten(np.array(data_nibbles, dtype=np.uint8), payload_len, has_crc) + (
        {"payload_len": payload_len, "has_crc": has_crc, "cr": cr},)


def _sym_num_ldro(*a, **k):
    k["ldro"] = True
    return _C.calc_payload_sym_num(*a, **k)


@functools.lru_cache(maxsize=1)
def decoder_module():
    """A private copy of softlora.decoder that uses the LDRO coding calls."""
    spec = importlib.util.find_spec("softlora.decoder")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)                        # not put in sys.modules: the real module is untouched
    mod.decode = decode_ldro
    mod.calc_payload_sym_num = _sym_num_ldro
    return mod


def make_decoder(sf, bw, fs, fc, algorithm="xhonneux", preamble=8):
    m = decoder_module()
    return m.LoRaDecoder(sf=sf, bw=bw, fs=fs, fc=fc, preamble_len=preamble, implicit_header=False,
                         crc_enabled=True, code_rate=1,
                         settings=m.DecoderSettings(sync_algorithm=algorithm, decode_mode="hard"))
