# Investigations

The **Investigations** button on the scanner page opens `/investigate`.

## Picking satellites

- Type a NORAD number or a SatNOGS id (like `EVPS-3932-6760-8444-4986`) and press Add. The SatNOGS DB fills in the name and, when it lists exactly one downlink, the channel. Otherwise type the channel in MHz yourself; the scanner needs it to sit on the satellite.
- Or press **+investigate** beside a satellite on the scanner's next-passes list, on the pass-times page, or on the review page (per row, "Investigate").
- The list is saved in `investigations.json` next to the detection log.

- **Add the 2026-257 family** adds every object whose designator starts 2026-257 from your orbital elements file (a JSON one; update it on the Passes page).

Passes that overlap in time (the 257 family flies together) share one row, with the satellites listed in it. Your satellites show as small chips; every chip has a channel box. With a single slice (a band of 2 MHz or less) it is optional and only narrows the "heard" counts to bursts near that channel; with several slices the scanner needs it to know which slice to watch. The page prints cleanly (Ctrl+P).

## What the scanner heard

**Recent passes** lists your satellites' passes of the last 24 hours with the bursts logged during each (a minute either side, within 30 kHz of the channel when one is set) and how many were CRC ok. **Ignore passes below N°** hides low passes: they are not listed and the scanner does not park for them.

## Pointing the rotor

When the scanner is linked to groundtrack (`--groundtrack DIR`) and a station there has `rot_host`/`rot_port` in its `satellites.yaml`, the Passes box has a checkbox **Point the antenna rotor for passes the scanner owns**. It starts unticked (tick it on the page; `--rotor` starts it ticked), and the choice is remembered. Ticked, the scanner uses **groundtrack's own rotor code and settings**: its `Rotctld` client, lead-ahead search, drift thresholds and minimum interval, and its pre-positioning. The rotor is pointed at the rise position about 3 minutes before AOS, then tracked from AOS to LOS. It never moves while a running groundtrack pass has the rotor, and groundtrack's passes are not touched. If it cannot be used the page says why.

## Test the handover

**Test radio handover** (about 15 s) pretends a groundtrack pass has started: the scanner lets go of the radio, a second program tries to open it (SoapySDR radios), and the scanner takes it back. Green means another program could have used the radio. Run it once after setup; no pass or groundtrack is needed.

## Passes and conflicts

The page lists the targets' passes for the next 24, 72 or 168 hours (needs current orbital elements). Every pass goes to the scanner, which sits on the target's channel for it. A target with no channel shows "set a channel".

If the scanner was started with groundtrack's folder, the page also reads groundtrack's approved passes for the receivers that share this radio and shows whether `run_passes.py` is running:

```
python3 scan.py ... --groundtrack ~/Desktop/groundtrack --groundtrack-stations BEAM
```

While it is running, the scanner steps off the radio for every groundtrack pass. A target pass that overlaps one (with a minute of margin) is shaded and **goes to groundtrack by default**; use its menu to give it to the scanner instead. If you do, un-approve that pass in groundtrack (`plan_passes.py`) and restart `run_passes.py`, or groundtrack will still try it; the page reminds you. Groundtrack needs no changes for any of this.
