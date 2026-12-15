# Worked example: who are the unknown LoRa satellites of launch 2026-257?

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

A real case, as an illustration of how the tools fit together. On 14 Nov 2026 a Soyuz rideshare (international designator
**2026-257**) put 14 small objects (A to P) into one orbit. Several of them send LoRa in the 70 cm amateur band. Nobody published which
signal belongs to which object, and nobody expected the sponsor to. The goal is modest and well defined: **map each signal to a NORAD
catalogue number**, with a stated confidence. Names, missions and what the frames mean are out of reach unless the operator publishes them.

This is a snapshot (15 Dec 2026) from two home stations, each with an Airspy R2 and an antenna rotor: **A in Bristol, Rhode Island** (it shares its radio and rotor with
[groundtrack](https://github.com/N6RFM/groundtrack)) and **B in Southlake, Texas** (behind a spyserver). They are **about 2,470 km (1,540 miles) apart**, far enough that a satellite is
usually over one of them at a time, so each station gives an independent look. Commands use made-up station values (40.0 N, 90.0 W, 200 m): put in your own.
The live status is kept outside this repository.

```mermaid
flowchart LR
    A[1 Collect: blind scan, log every burst] --> B[2 Read the frames: first byte, boot time]
    B --> C[3 Doppler-fit against the catalogue]
    C --> D{margin big and<br/>repeated on other passes?}
    D -- yes --> E[confirmed]
    D -- no --> F[4 Chase one object: predict its passes,<br/>point the antenna, fit each pass alone]
    F --> C
    E --> G[5 Say what is confirmed, probable, open]
```

## The pages

| step | page | what is in it |
|---|---|---|
| 1, 2 | [Collecting blind, and reading the frames](example-collect.md) | the scan, the two frame families, first byte as a unit number, boot times |
| 3 | [Doppler-fitting against the catalogue](example-fit.md) | catalogue names and numbers, reading a fit, what helped |
| 3 | [Case files](example-cases.md) | the signals fitted pass by pass, with the numbers |
| 4 | [Chasing one object: 2026-257J](example-chase.md) | predict its passes, point the rotor, fit each pass alone |
| 5 | [Confidence, names and what is still open](example-results.md) | what is confirmed, likely, weak or open; the Names table |
| | [Neighbours that fit alike](example-neighbours.md) | the joint assignment; elements nearest in time |
| | [Other stations' data](example-other-stations.md) | PE2BZ and TA8WTF: what they gave and what we learned |

**Start with the [results](example-results.md)** if you want the answer; the other pages show how each part was reached.

## What to do with the result

Frames of a positively identified satellite can be uploaded to the SatNOGS DB (`docs/satnogs.md`); provisional names from `known-sats.json` are never uploaded.
