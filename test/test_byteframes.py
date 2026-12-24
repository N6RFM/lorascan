# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
def test_byteframes():
    rows = [dict(t='2026-12-18T05:31:03.000Z', f_hz=435.42e6, snr=-5.0, crc_ok=True, payload_hex='49' + '07' + '0' * 256),
            dict(t='2026-12-18T05:32:03.000Z', f_hz=435.90e6, snr=-5.0, crc_ok=True, payload_hex='48' + '03' + '0' * 256),
            dict(t='2026-12-18T05:33:03.000Z', f_hz=435.42e6, snr=-5.0, crc_ok=False, payload_hex='49' + '07' + '0' * 256)]
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'd.jsonl')
        open(p, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
        out = subprocess.run([sys.executable, os.path.join(HERE, '..', 'tools', 'byteframes.py'), p, '49'], capture_output=True, text=True).stdout
    assert '1 CRC-ok frames with first byte 49' in out and '2026-12-18 05:31:03' in out and '1 frames' in out
    assert '2026-12-18  1' in out.replace('  ', '  ')
if __name__ == '__main__':
    test_byteframes(); print('ok')
