# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
import os, sys, time, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import engine as eng, simsource, spyserver as ss

srv = simsource.FakeSpyServer(port=5599)
srv.start()
src = ss.SpyServerSource('127.0.0.1', 5599, link_max_sps=2.5e6)
info = src.connect()
print("device info:", info)
src.start(435e6)
print(src.describe(), "| stage", src.stage)
got = src.measure_rate(2.0)
print(f"measured {got/1e6:.3f} MS/s vs expected {src.fs/1e6:.3f}")

cfg = eng.Config(); cfg.fs = src.fs
cfg.centers = [431.0e6, 435.79e6, 437.438e6]; cfg.dwell_s = 6; cfg.do_decode = False
cfg.log_path = '/tmp/spy_det.jsonl'; open(cfg.log_path, 'w').close()
e = eng.Engine(src, cfg); e.start()
time.sleep(38)
st = e.status(); e.close()
print("server saw retunes (Hz):", srv.retunes)
print("settings:", {k: v for k, v in srv.settings.items()})
print("status:", {k: (round(v,2) if isinstance(v,float) else v) for k,v in st.items() if k in ('rx_sps','load','dropped_s','retunes','n_det')})
for d in e.dets.values():
    print(f"  {d['iso'][11:23]} {d['f_hz']/1e6:.4f} SF{d['sf']} BW{d['bw']/1e3:g}k {d['f_src']} slice={d['slice_center']/1e6:.3f}")
print("seq gaps:", src.seq_gaps, "error:", st['error'] or '-')
