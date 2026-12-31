# Collecting blind, and reading the frames

[← worked example](example.md) · [lorascan README](../README.md)

Steps 1 and 2 of the [worked example](example.md): log every burst without knowing where to look, then read what the frames say (first byte, boot time).

## Collect without knowing where to look

The scanner ran over 435 to 437 MHz and logged every LoRa detection, CRC good or bad, with the IQ snippet (`--save-iq`). Nothing was
tuned to a known channel. In a few days that gave SF8 / 62.5 kHz LoRa on about a dozen channels (435.05, 435.14, 435.41,
436.35, 436.55, 436.89, 436.99, 437.57, 437.88 MHz and others).

## Read what the frames say

Two frame families turned up, and each says something different:

- **130-byte frames.** One layout shared by all transmitters, but the **first byte differs per satellite** (`4d`, `4c`, `4a`, `4b`, `49`, ...) with a
  small counter and a three-letter tag. `tools/firstbyte.py` lists which first bytes went with which Doppler fits. A first byte is a name
  only once a fit agrees; frames with a bad CRC are never named from their first byte (one flipped bit turns `3e` into `3f`).
- **68-byte beacons** carry the satellite's own clock, a frame number and its uptime. They carry **no satellite number**, but receive time minus
  uptime is the **boot time**, which stays fixed for one spacecraft until it reboots (`tools/boots.py`). Receive time minus *total* uptime is the
  **power-on time**, which names the launch: every 2026-257 beacon powers on within minutes of 14 Nov 02:15 UTC, other launches on other dates
  (give the dates in `launches.json`, see `launches.example.json`).

**The first byte looks like a unit number within a launch.** The first bytes named so far fall into runs, one run per launch:

| launch | first bytes and objects |
|---|---|
| 2026-257 | `49` G, `4a` H, `4b` J, `4c` E, `4d` D |
| 2025-313 | `40` AD, `41` AG, `43` AE, `42` AF, `45` Q, `46` AA, `47` V, `44` AL |
| 2025-155 | `3c` to `3f`, CSTP-4.1 to 4.4 |
| 2024-199 | `36` CSTP-2.1, `38` Polytech Universe-4 (2024-199N), `3b` K (CSTP-2.11); `35` CSTP-1.1 (2023-091AN, 57202) |

(The idea came from TA8WTF, a station operator in Turkey, comparing his own frames.) If it holds, an unnamed first byte inside a run belongs to that launch, which narrows the Doppler search; it is a pattern in the named bytes so far, not a rule, and a fit still decides. The edge of a run is where it goes wrong: `3b` sits right next to the 2025-155 bytes `3c` to `3f`, and was first guessed to belong to them, but the fit put it in 2024-199.

The 2026-257 beacons reboot in **two weekly batches**: one on **Saturday at about 02:15 UTC** and one on **Friday at about 23:39 UTC**, 2 h 36 min apart. Both repeated
over two weeks, so a boot time can be joined to the next week's, which is how a beacon is followed across reboots. The clock in a beacon is sometimes right and
sometimes three hours behind UTC or not set at all; that does not matter for the boot time. `tools/clockcheck.py` confirms a decode is real: the frame's own clock tracks the
receive time, whereas noise gives random values.

---
next: [Doppler-fitting against the catalogue](example-fit.md) →
