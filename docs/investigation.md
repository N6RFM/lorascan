# Investigations

The **Investigations** button on the scanner page opens `/investigate`.

## Picking satellites

- Type a NORAD number or a SatNOGS id (like `EVPS-3932-6760-8444-4986`) and press Add. The SatNOGS DB fills in the name and, when it lists exactly one downlink, the channel. Otherwise type the channel in MHz yourself; the scanner needs it to sit on the satellite.
- Or press **+investigate** beside a satellite on the scanner's next-passes list, on the pass-times page, or on the review page (per row, "Investigate").
- The list is saved in `investigations.json` next to the detection log.

## Test the handover

**Test radio handover** (about 15 s) pretends a groundtrack pass has started: the scanner lets go of the radio, a second program tries to open it (SoapySDR radios), and the scanner takes it back. Green means another program could have used the radio. Run it once after setup; no pass or groundtrack is needed.

## Passes and conflicts

The page lists the targets' passes for the next 24, 72 or 168 hours (needs current orbital elements). Every pass goes to the scanner, which sits on the target's channel for it. A target with no channel shows "set a channel".

If the scanner was started with groundtrack's folder, the page also reads groundtrack's approved passes for the receivers that share this radio and shows whether `run_passes.py` is running:

```
python3 scan.py ... --groundtrack ~/Desktop/groundtrack --groundtrack-stations BEAM
```

While groundtrack is running, **groundtrack always gets the radio for its own passes**. The scanner steps off from a minute before each one until 30 s after. A target pass that overlaps one is shaded and says "Groundtrack", with the groundtrack pass that is in the way. Nothing to decide.

To have the scanner take such a pass instead, un-approve the groundtrack pass (`plan_passes.py`) and restart `run_passes.py`; the page then shows the target pass as the scanner's. Groundtrack needs no changes for any of this.
