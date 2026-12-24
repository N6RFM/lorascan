# Investigations

The **Investigations** button on the scanner page opens `/investigate`: pick the satellites you are chasing, see their passes, see what the scanner heard on recent passes, and share the radio (and the rotor) with [groundtrack](https://github.com/N6RFM/groundtrack).

## Picking satellites

- Type a NORAD number, a SatNOGS id (like `EVPS-3932-6760-8444-4986`) or a frequency in MHz (like `436.905`) and press **Add**. A NORAD number or SatNOGS id gets its name (from SatNOGS DB or your elements file) and, when SatNOGS lists exactly one downlink, the channel. A frequency alone watches that channel. The line under the box says which of the three it took, and the chip shows it too: name, `NORAD n` or the SatNOGS id, and the channel in MHz.
- Press **+investigate** beside a satellite on the scanner's next-passes list or the pass-times page, or **Investigate** on a row of the review page.
- **Add launch** adds every object whose international designator starts with what you type in the box (for example `2026-257`) from your orbital elements file (a JSON one; update it on the Passes page).
- **Remove all** clears the list. The list is saved in `investigations.json` next to the detection log.

Satellites show as small chips. Each chip has a **channel** box (MHz). With a single slice (a band of 2 MHz or less) it is optional: it only narrows the "heard" counts to bursts within 30 kHz of that channel. With several slices the scanner needs it to know which slice to watch.

## Passes

The Passes box lists your satellites' passes for the next 24, 72 or 168 hours (it needs current orbital elements). Passes that overlap in time, such as the 257 family, share one row. **Ignore passes below N°** hides low passes: they are not listed and the scanner does not park for them.

For each pass it owns, the scanner locks onto the slice holding the target for the pass (from a minute before rise to 30 s after set); on a single-slice band that changes nothing.

**Recent passes** lists the last 24 hours with the bursts logged during each pass and how many were CRC ok, per satellite, so you can see which passes were worth it.

The page prints cleanly (Ctrl+P).

## Sharing with groundtrack

Besides the radio, the two programs share one CelesTrak download of orbital elements: [Keeping elements fresh](elements.md#one-celestrak-download-for-every-program-on-the-computer).

The radio and rotor controller starts with the scanner (not when you first open this page), so the handover and rotor steering work whether or not the page is open, and the scanner page's **BEAM control** pill shows its state.

Start the scanner with groundtrack's folder:

```
python3 scan.py ... --groundtrack ~/groundtrack --groundtrack-stations NAME
```

`--groundtrack-stations` names the groundtrack stations that use this radio (the default is all of them, minus satellites whose flowgraph names another radio's serial). The page then shows whether `run_passes.py` is running and reads its approved passes.

- **The radio.** While groundtrack is running, the scanner lets go of the radio for every groundtrack pass, from a minute before AOS to 30 s after LOS, and takes it back afterwards. A satellite that groundtrack starts early (`record_lead_min`, or `record_from_elev_deg`, in its `satellites.yaml` entry) is handed the radio that much earlier: the minutes of `record_lead_min`, or 10 minutes for `record_from_elev_deg`.
- **The groundtrack list.** Under the status line, **Groundtrack passes in the next N h on this radio** lists every approved groundtrack pass the scanner will hand the radio over for (when, station, satellite, length, running or not), says how many overlap a pass of yours, and marks stations that have passes scheduled but are not running. It is there so that "no conflicts" can be checked against the passes themselves, even when you have no satellites of your own on the page.
- **Passes on another radio of the same station.** A station can have two radios on one rotor beam (for example a 70 cm receiver and a 2 m one). Passes that use the other radio are in the list too, marked as such. The scanner has nothing to release for them, but they take the beam, so the scanner is blind while one runs; an overlap is flagged all the same.
- **Conflicts.** A pass of yours that overlaps a groundtrack pass is shaded and goes to groundtrack by default; its menu lets you give it to the scanner. If you do, un-approve that pass in groundtrack (`plan_passes.py`) and restart `run_passes.py`, or groundtrack will still try it; the page reminds you. If groundtrack is not running, the radio is the scanner's.
- **Test radio handover** (about 15 s) pretends a groundtrack pass has started: the scanner lets go of the radio, a second program tries to open it (SoapySDR radios), and the scanner takes it back. Green means another program could have used the radio. Run it once after setup; no pass is needed.

Groundtrack needs no changes for any of this.

## Pointing the rotor

When a station in groundtrack's folder has `rot_host`/`rot_port` in its `satellites.yaml`, the Passes box shows a checkbox **Point the antenna rotor for passes the scanner owns**. Until you tick or untick it on the page, the `--rotor` flag decides: start without `--rotor` and it is off, so a restart without the flag turns it off again if you never saved a choice. Once you have set it on the page, your choice is remembered and the flag no longer matters. Check it any time: the scanner page's **BEAM control** pill, or `rotor_on` in `curl -s localhost:8080/api/investigate`. Ticked, the scanner uses groundtrack's own rotor code and settings (its `Rotctld` client, lead-ahead search, drift thresholds and minimum interval, and pre-positioning): it points the rotor at the rise position about 3 minutes before AOS, then tracks from AOS to LOS. It never moves the rotor while a running groundtrack pass has it. **Parking.** Boxes `Park at az / el` set where the antenna goes after a pass: once, when a pass has ended and nothing else is due (nothing within the 3-minute lead of a scanner pass or a running groundtrack pass), never at startup and never while a pass has the rotor. Blank turns parking off; **Park now** sends it there at once. `--park AZ EL` sets the starting value; what you save on the page wins. Parking works whether or not the rotor box above is ticked. **Test rotor** nudges the rotor 5° in azimuth through the same code, checks it arrived, and sends it back (up to 30 s). If the rotor cannot be used the page says why.

## From a shell

Everything the page does is also a small JSON interface on the scanner's port, handy on a machine with no browser. The example uses 2026-257J (NORAD 101396, channel 435.053 MHz):

```
curl -s localhost:8080/api/investigate        # targets, passes (decision, conflicts), rotor_on, rotor_available, park
curl -s -X POST localhost:8080/api/investigate/add    -H 'Content-Type: application/json' -d '{"id":"101396","f_mhz":435.053}'
curl -s -X POST localhost:8080/api/investigate/remove -H 'Content-Type: application/json' -d '{"norad":101396}'
curl -s -X POST localhost:8080/api/investigate/rotor  -H 'Content-Type: application/json' -d '{"on":true}'
curl -s -X POST localhost:8080/api/investigate/park   -H 'Content-Type: application/json' -d '{"az":"270","el":"45"}'
curl -s localhost:8080/api/beam               # is the scanner steering the antenna right now
```

Each pass in `/api/investigate` has `decision` (`scanner` or `groundtrack`) and `conflicts` (the groundtrack passes it overlaps). A pass that must be tracked needs the satellite on the list,
`rotor_on` true, and an empty `conflicts` (or `decision: scanner`).

## A worked chase

[Worked example, chasing J](example-chase.md) follows one object through these steps: predict its passes, add it here, point the rotor, check the `rotor:` lines
in `scan.err`, and fit every pass on its own with `tools/passfit.py`.
