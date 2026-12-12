# Worked example: who is that unknown LoRa satellite?

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

This page shows how the tools fit together on a typical question: *several small satellites have just been launched, they
transmit LoRa in the amateur 70 cm band, nobody has published which signal belongs to which satellite. What can one home
station say?* It describes the method, not any particular satellite. Findings about specific launches are kept outside this repository.

The honest end point of this method is a **mapping from signals to catalogue numbers** (NORAD ids), with a stated confidence. It does
not give names, mission details or what a frame means unless the satellite's operator publishes them.

## 1. Collect, without knowing where to look

Run the scanner over the band and leave it. It finds LoRa packets anywhere in the slice, decodes them, and logs every detection
(CRC good or bad) to `detections.jsonl`. Keep `--save-iq` on so a weak burst can be looked at again later.
Keep the orbital elements fresh (`docs/elements.md`): a few days old is fine, weeks is not.

## 2. Group the detections into signals

A satellite is heard as a *track*: detections on a nearly constant frequency that drifts by a few kHz over a pass (Doppler).
The **Detections over time** plot shows these as lines; hover for the details, drag a box to zoom. Detections with the same spreading
factor and bandwidth on one channel are probably one transmitter, but a channel can be shared by several satellites.

## 3. Read what the frames say

- **Decode.** CRC-valid frames carry real bytes. Check them with `tools/clockcheck.py`: if the layout has a clock, a real frame's clock is close to the
  time you received it, and noise gives random values.
- **First byte, layout, tag.** Some families put a per-satellite value in the first byte. `tools/firstbyte.py` lists which first bytes
  went with which Doppler fits. A byte is a name only after a Doppler fit confirms it.
- **Counters and uptime.** Beacons that carry an uptime let you compute *boot time = receive time - uptime*. One satellite keeps one boot time until it
  reboots, so frames from different passes and channels can be tied to one physical satellite with no orbit fit (`tools/boots.py`).
  Satellites rebooted in one batch have boot times minutes apart: treat those as siblings, not as one satellite.
- **Power-on time.** Receive time minus total uptime names the *launch* (the satellites switch on soon after release).

## 4. Fit the Doppler curve

`identify.py` (the Identify button) fits the observed frequency of a pass against the predicted Doppler curve of each catalogue object that
was above your horizon:

```bash
LAT=40.0 LON=-90.0 ALT=200 tools/ident.sh active.json detections.jsonl
```

Read the **margin**, not just the winner. A good fit is a few Hz rms and several times better than the runner-up. With one to three detections, or
with satellites released into one orbit, the ranking means nothing, so:

- use a pass with many detections, high in the sky (a fit of a few Hz separates objects minutes apart in one orbit);
- combine passes on different days (`fit_group.py`, `tools/single.py` for rule-outs);
- allow a time offset only when the elements are old (`--dt`), and believe it only when it is small and the same on every pass.

## 5. State the confidence

| Evidence | Say |
|---|---|
| a frame that carries its own ID | identified |
| Doppler fit several times better than the runner-up, on two or more passes, and consistent frame layout / boot time | confirmed |
| one pass, or margin under about 3x, or a first-byte name from a third party only | probable / weak |
| nothing fits | unknown (and say how many passes were tried) |

## 6. What to do with the result

Frames of a positively identified satellite can be sent to the SatNOGS DB (`docs/satnogs.md`); names from `known-sats.json` are
provisional and are never uploaded. Keep the list of open items outside the repository, next to your own pass logs, and update it as passes accumulate.
