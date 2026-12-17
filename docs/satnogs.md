# Uploading to the SatNOGS DB

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

The scanner can send the frames it decoded from **positively identified** satellites to the
[SatNOGS DB](https://db.satnogs.org). It is off until you press the button, and it needs your callsign and station
position.

## What counts as positively identified

Nothing else is ever offered for upload.

| Source | Rule |
|---|---|
| Doppler identification | graded IDENTIFIED: 3 or more frames, fit within 50 Hz, runner-up at least 3 times worse |
| Tianqi (400.265 MHz) | byte 7 resolves to a single TIANQI satellite over two or more passes (see [Tianqi frames](how-it-works.md#tianqi-frames)) |

PROBABLE matches, ambiguous groups, single frames and anything whose CRC failed are never uploaded.

## Using it

1. Start the scanner with the position (and, if you like, your callsign so the box is pre-filled):
   `scan.py ... --elements active.json --lat 40.0 --lon -90.0 --alt 200 --callsign N0CALL/5`
2. Run identification in the Identify panel (the Tianqi satellites need no run).
3. In **SatNOGS DB upload** check the callsign and press **Preview upload**. It lists each satellite with the
   number of new frames and the callsign and position that will be sent.
4. Press **Upload N frames**. Progress is shown; the first errors are listed if any frame is refused.

## Identification is cross-checked with TinyGS too

TinyGS publishes the list of satellites its network tracks (LoRa and FSK). Identify downloads it once a day and treats
a candidate as a known LoRa satellite when **either** the SatNOGS DB lists LoRa near the frequency **or** TinyGS tracks
it. The summary names both sources next to each object. The TinyGS list has names and catalogue numbers only, so it
confirms that a satellite is a LoRa/FSK one, not the frequency; the per-satellite modem settings on TinyGS are not
reachable from a script.

## Identification is cross-checked with the DB too

Identify looks every candidate up in the SatNOGS DB (names and transmitters, downloaded once a day) and shows the
SatNOGS name beside the CelesTrak designator. A satellite is only CONFIRMED (graded IDENTIFIED), and so only offered for upload, when the
DB also lists a **LoRa** transmitter within 60 kHz of where it was heard. A good Doppler fit whose DB entry lists no
LoRa there is shown as FIT IS GOOD BUT NOT LISTED (a neighbour in the same orbit, a satellite not in the DB yet, or not LoRa at all).
When the Doppler fit cannot separate several objects but only one is listed with LoRa on that frequency, it appears
under RESOLVED FROM CLOSE CALLS, which is shown but never uploaded.

## The SatNOGS ids are checked first

The SatNOGS DB does not always use the real NORAD number. A new object can sit under a *temporary* id
(`norad_cat_id`) with the real one in `norad_follow_id` until its identity is settled, and the DB files a frame
under the entry whose id was sent. So before anything is offered, each satellite is looked up in the DB
(`/api/satellites/`, public and read-only):

| What the DB has | What lorascan does |
|---|---|
| an entry with this NORAD id | sends to that id (the community advice when a temporary entry also follows it) |
| no such entry, but a temporary entry that follows it | sends to the temporary id and says so in the preview |
| no entry at all | held back: "not in the SatNOGS DB" |
| the entry is decayed or re-entered | held back |
| a Tianqi satellite whose DB entry is not named Tianqi | held back: the DB entry is not what was identified |
| the DB cannot be reached | held back: "could not check" |

The preview shows, for each satellite, the SatNOGS entry's name and the id that will be sent, and lists what was
held back with the reason. Lookups are cached for a day in `satnogs-ids.json`. A held-back satellite is never
uploaded, and a frame is always filed under the id the DB uses.

## What is sent

One request per frame to `https://db.satnogs.org/api/telemetry/`: the NORAD id the DB uses, your callsign, the UTC time of
reception, the frame as hex, your longitude and latitude, and `lorascan <version>`. No login is used. The DB shows
your callsign with a Maidenhead grid square, not the exact position.

## Safeguards

* A ledger, `satnogs-sent.jsonl` next to the detection log, records every frame sent, so no frame goes twice.
* After five failures in a row the upload stops.
* A satellite the DB cannot place is never uploaded (see above).

Frames are sent exactly as received (for Tianqi that is the full 100-byte frame including the zero padding).

A PROBABLE fit (within 150 Hz, runner-up at least 2 times worse) on a satellite that TinyGS tracks or SatNOGS lists as LoRa there counts as verified: it is shown under CONFIRMED, marked as a looser fit, and offered like any other.

Frame layout and modem settings are checked as well: a Grifon winner whose frames lack the Grifon header (8E FF FF FF FF 0A 06 01), or a group whose SF or bandwidth differs from the nearby SatNOGS LoRa transmitter, is shown under LISTED, BUT THE FRAMES DO NOT FIT and never uploaded.

## Satellites the DB files under another id

A satellite with no DB entry under its NORAD number is held back. If the DB has exactly one entry with the same name
(case and punctuation ignored; the TinyGS name and the DB name count too) that follows no NORAD number, it is a
temporary id and the preview offers it: a checkbox per satellite under the preview, with the id, the DB name and the
number of frames. Nothing goes there unless you tick it. An entry that follows a *different* NORAD number is never
offered, and neither is a name with several matches.

## Held-back satellites: sending under an id you choose

A satellite the DB has no entry for under its NORAD number is held back. On the Review page it gets a "send as id" box. If you know the SatNOGS id the DB files it under (for example the temporary id the DB gave a new satellite; the DB's own suggestion is offered as a button), type it and press Preview ticked again. The preview names the DB entry behind that id and counts the frames; Upload then sends them under that id. The id must exist in the DB and must not be listed as decayed. Only use an id whose entry you are sure is the same satellite: the DB does not link the two numbers, and frames sent to the wrong entry are wrong data for everyone.

To compare our identifications with what the DB holds, run `python3 tools/satnogs_check.py`: per object it shows whether the DB has the NORAD number, a name, and a LoRa transmitter near the channel we hear, and lists the DB transmitters that sit near a different object's channel. The result for 2024 and 2025 is in [Confidence, names and what is still open](example-results.md).
