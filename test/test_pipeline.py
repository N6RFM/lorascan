# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
import os, sys, time, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
import engine as eng, simsource

cfg = eng.Config()
cfg.centers = [435.79e6]; cfg.do_decode = False; cfg.log_path = '/tmp/pipe_det.jsonl'
open(cfg.log_path, 'w').close()
src = simsource.SimSource(fs=2.5e6)
e = eng.Engine(src, cfg)
e.start()
T = 40
time.sleep(T)
e.close()
txs = {t.name: t for t in src.txs}
inband = [(st, n, k) for (st, n, k) in src.sent_log
          if abs(txs[n].freq - 435.79e6) < 0.9e6 and st < T - 2.5 and st > 1.5]
print(f"sim sent {len(inband)} packets in band (excluding first/last 2 s)")
dets = list(e.dets.values())
print(f"engine detected {len(dets)}  (stats {e.stats['n_det']}), dropped {e.stats['dropped_samples']}")
matched = 0; terr = []; ferr = []
for (st, n, k) in inband:
    tx = txs[n]; t_true = src.t_wall0 + st
    best = None
    for d in dets:
        if abs(d['f_hz'] - tx.freq) < 3e3 and abs(d['t'] - t_true) < 0.3:
            best = d; break
    if best:
        matched += 1; terr.append(best['t'] - t_true)
        # truth: mid-preamble frequency incl. Doppler
        ferr.append(best['f_hz'] - tx.freq)
    else:
        print("  MISSED", n, k, f"t={st:.2f}")
print(f"matched {matched}/{len(inband)}")
if terr:
    print(f"time error: mean {np.mean(terr)*1e3:+.1f} ms, max |{np.max(np.abs(terr))*1e3:.1f}| ms")
    print(f"freq error vs nominal tx freq: mean {np.mean(ferr):+.0f} Hz, max |{np.max(np.abs(ferr)):.0f}| Hz (includes Doppler drift during packet)")
extra = [d for d in dets if not any(abs(d['f_hz']-t.freq) < 3e3 for t in src.txs)]
print("extra/false detections:", [(round(d['f_hz']/1e6,4), d['sf'], d['f_src']) for d in extra])
print("f_src counts:", collections.Counter(d['f_src'] for d in dets))
