# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
HIGH = '00027ec03eb98d7a2a6bc2040200dbad00a9fffac6e0320021e004009c1fd505025077022901100014010016090a1905050014122f00000000a8463046a91f45fecd0f5f'
LOW = '00027ec03e5b9b4b2a6b28070200e5b20097ff006bf9a602979b08007820b400124007000000000000000173004700500001515170080808080808083e0000008c2b0000'
def test_ibus():
    rows = [dict(t='2026-12-22T16:25:34.268Z', f_hz=436.5618e6, crc_ok=True, payload_hex=HIGH),
            dict(t='2026-12-22T16:26:24.000Z', f_hz=436.5617e6, crc_ok=True, payload_hex=HIGH),
            dict(t='2026-12-22T10:06:11.206Z', f_hz=436.7334e6, crc_ok=True, payload_hex=LOW),
            dict(t='2026-12-22T16:27:00.000Z', f_hz=436.5617e6, crc_ok=False, payload_hex=HIGH)]
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'd.jsonl')
        open(p, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
        r = subprocess.run([sys.executable, os.path.join(HERE, '..', 'tools', 'ibus.py'), p], capture_output=True, text=True)
        out = r.stdout
        out2 = subprocess.run([sys.executable, os.path.join(HERE, '..', 'tools', 'ibus.py'), p, '--mhz', '436.7', '436.8'], capture_output=True, text=True).stdout
    assert '3 CRC-ok telemetry frames; 2 with Ibus >= 500 mA in 1 run(s)' in out, r.stdout + r.stderr
    assert '16:25..16:26' in out and '1493' in out
    assert '1 CRC-ok telemetry frames; 0 with' in out2
def test_hours():
    rows = [dict(t='2026-12-22T16:25:34.268Z', f_hz=436.5618e6, crc_ok=True, payload_hex=HIGH),
            dict(t='2026-12-21T16:30:00.000Z', f_hz=436.5617e6, crc_ok=True, payload_hex=LOW),
            dict(t='2026-12-20T05:30:00.000Z', f_hz=436.5617e6, crc_ok=True, payload_hex=LOW)]
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'd.jsonl')
        open(p, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
        out = subprocess.run([sys.executable, os.path.join(HERE, '..', 'tools', 'ibus.py'), p, '--hours', '15', '18'], capture_output=True, text=True).stdout
    assert '2026-12-22    1  16:25..16:25   1493-1493   HIGH' in out and '2026-12-21    1  16:30..16:30' in out and 'normal' in out
    assert '2026-12-20  none heard in this window' in out
if __name__ == '__main__':
    test_ibus(); test_hours(); print('ok')
