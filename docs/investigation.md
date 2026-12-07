# Investigations

The **Investigations** button on the scanner page opens `/investigate`.

## Picking satellites

- Type a NORAD number or a SatNOGS id (like `EVPS-3932-6760-8444-4986`) and press Add. The SatNOGS DB fills in the name and, when it lists exactly one downlink, the channel. Otherwise type the channel in MHz yourself; the scanner needs it to sit on the satellite.
- Or press **+investigate** beside a satellite on the scanner's next-passes list, on the pass-times page, or on the review page (per row, "Investigate").
- The list is saved in `investigations.json` next to the detection log.

## Passes and conflicts

The page lists the targets' passes for the next 24, 72 or 168 hours (needs current orbital elements). Tick **investigate** on a pass to have the scanner sit on that channel for it.

If the scanner was started with groundtrack's folder, the page also reads groundtrack's approved passes for the receivers that share this radio and shows whether `run_passes.py` is running:

```
python3 scan.py ... --groundtrack ~/Desktop/groundtrack --groundtrack-stations BEAM
```

A target pass that overlaps a groundtrack pass (with a minute of margin) is shaded, and you choose **Scanner gets it** or **Groundtrack gets it**. Undecided conflicts go to groundtrack: the scanner stays off the radio for them.

If you give a pass to the scanner, groundtrack will still try it unless you un-approve it there (`plan_passes.py`) and restart `run_passes.py`; the page reminds you. Groundtrack needs no changes for any of this.

The checkbox "scanner stays off the radio during groundtrack passes" lets the scanner release the Airspy automatically while groundtrack runs a pass, and take it back afterwards (radio lease: `POST /api/hold`, `{"action":"release"}` to end early).
