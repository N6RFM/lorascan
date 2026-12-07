# Investigation mode

lorascan scans. Sometimes you want to find out one thing: *is this beacon that satellite?* Investigation mode is the set of
tools for that. It adds no rotor code: scheduling, beam pointing and Doppler stay in
[N6RFM/groundtrack](https://github.com/N6RFM/groundtrack), which already does them, and lorascan gives the radio back to it.

| Tool | What it does |
|---|---|
| `targets.json` + `tools/targets.py` | the questions you are asking: channel, frame header, candidate NORAD numbers, goal |
| `tools/scoreboard.py` | per target, which candidate explains the bursts and how clearly (SUPPORTED / LEADING / OPEN) |
| `tools/calib.py` | this receiver's frequency offset, measured on a satellite you are sure of |
| `tools/advise.py` | which passes are worth having, and the one fixed pointing that holds the most pass-time |
| `tools/lorascan_hold.py` | frees the radio for a groundtrack pass and hands it back afterwards |

## 1. Targets

Copy `targets.example.json` to `targets.json` and edit it (it is not tracked by git). One entry per question:
`name`, `norad` (candidate objects), `f0_mhz`, `span_khz`, `hdr` (frame header to fit on a shared channel), `goal`, `note`.
`python3 tools/targets.py list` shows them.

## 2. Scoreboard

```
python3 tools/scoreboard.py active.json detections.jsonl --lat 32.94 --lon -97.13 --alt 210 [--name 257F] [--since ISO]
```

Every candidate is fitted per pass with one free frequency offset (the transmitter's plus the receiver's error). Columns:
`rms` is the scatter about that offset (a right answer gives roughly 3-25 Hz), `offset` is what is left after the
calibration, `spread` is how far the offset moves between passes, `wins` is the passes in which that object had the smallest rms.

SUPPORTED needs two or more passes, 8+ bursts, the leader winning every pass it is in, the runner-up at least 3 times worse
in rms, and an offset that repeats within 1.5 kHz. A pass needs 3 bursts above the horizon; two bursts fit anything.
One pass is never SUPPORTED. The thresholds are in `tools/fitlib.py`; they are a convention, not a proof.

## 3. Calibration

```
python3 tools/calib.py active.json detections.jsonl --lat .. --lon .. --alt .. --norad <ref> --f0 <MHz> [--hdr HEX] --station Texas
```

Writes `calibration.json` (per station: run it in each station's folder). The reference must be a satellite you are certain
of: the offset is the receiver clock plus that transmitter's own error. `scoreboard.py` subtracts it, so a target's offset is
its transmitter's error and two stations can be compared.

## 4. Pointing advisor

```
python3 tools/advise.py active.json --lat .. --lon .. --alt .. --hours 72 --az 85 --el 35
```

Lists the passes of every target's candidates with the time in your current fixed beam, then the three best single
pointings for the window. For a rotor, groundtrack points at AOS and leads the pass; approve the passes you want with its
`plan_passes.py`.

## 5. Sharing the radio with groundtrack

lorascan and groundtrack use the same Airspy, so only one can have it. The scanner has a radio lease:

```
curl -s -X POST localhost:8080/api/hold -d '{"action":"hold","lease_s":90,"by":"me"}'    # scanner lets go of the radio
curl -s -X POST localhost:8080/api/hold -d '{"action":"release"}'                          # and takes it back
curl -s localhost:8080/api/hold                                                              # {"held": true, ...}
```

A hold lapses after `lease_s` unless renewed, so a crashed program cannot lock the scanner out. When it lapses the scanner
reopens the radio (retrying every 5 s while the other program is still letting go) and resumes on the same slice. The
heartbeat log marks held minutes `HELD`.

To do this automatically for a groundtrack pass, make a shim and use it as the satellite's script:

```
python3 tools/targets.py shim --name 257F --real flowgraphs/record_257f.py
```

It prints the `satellites.yaml` entry to paste into the groundtrack station. groundtrack launches the shim at AOS; the shim
asks the scanner to release the radio, waits for confirmation (`--wait`, 45 s), runs your flowgraph, forwards groundtrack's
SIGTERM at LOS, and hands the radio back. `--help` passes straight through to the flowgraph, so groundtrack can still ask it
which flags it accepts. If no scanner is running the flowgraph just starts.

Texas reaches the Airspy through a spyserver, which allows one client at 2.5 MS/s. The scanner disconnects when it holds, so
groundtrack's flowgraph must use the spyserver too (`spyserver=10.10.10.3:5555` in its osmosdr source). If the flowgraph fails
to open the radio right after AOS, raise the shim's settle time (`lorascan_hold.run(..., settle_s=5)`). On Bristol the
scanner closes the SoapySDR device.

Not yet tried on real hardware: the lease and the wrapper are tested against the simulator and a fake scanner.
