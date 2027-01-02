# lorascan: blind LoRa band scanner

lorascan listens to a whole slice of the radio spectrum, any range your SDR can receive, finds LoRa packets **without
being told where they are**, decodes them, and shows everything live in a browser. The default plan is 430-440 MHz
(`--band LO HI`, repeatable, picks any other range, e.g. `--band 400 403 --band 435 440`). It was built to see what the small
LoRa satellites in the 400-440 MHz region are doing, from a home station.
Identifying *which* satellite sent a packet is a separate step (Doppler fit against orbital elements), run from the
Review page or the command line.

> **LoRa decoding is done by [softlora](https://pypi.org/project/softlora/)**, a third-party library by
> **LibreCube and Hamza Hassan** (MIT licence, <https://gitlab.com/librecube/prototypes/gsoc-lora-sat-receiver>).
> lorascan does the wideband detection, sweeping, UI and identification around it. See [Credits](#credits).

Works with an **Airspy R2 behind a spyserver**, an **Airspy R2 or Mini plugged into the computer**, or any
**SoapySDR** device. Python 3, Linux (other systems untested).

## Documentation

| page | what is in it |
|---|---|
| [Quick start](#quick-start) | install and first run (below) |
| [Choosing the radio](docs/radios.md) | Airspy through a spyserver, native Airspy R2 / Mini, SoapySDR |
| [Using the scanner](docs/usage.md) | everyday commands, sweeping versus sitting on one channel, the web UI |
| [Investigations](docs/investigation.md) | pick satellites to investigate, see their passes, share the radio and the rotor with groundtrack |
| [Worked example](docs/example.md) | the method on a real case: collect blind, read the frames, Doppler-fit against the catalogue, chase one object. The survey results are in [lora-sat-survey-435-438mhz](https://github.com/N6RFM/lora-sat-survey-435-438mhz) |
| [Keeping elements fresh](docs/elements.md) | refreshing orbital elements, the stale-elements warning, and the one CelesTrak download shared with [groundtrack](https://github.com/N6RFM/groundtrack), and a TLE file for Gpredict |
| [After a pass: reports and identification](docs/identification.md) | reports, Doppler identification, spacecraft IDs in frames |
| [Troubleshooting](docs/troubleshooting.md) | common problems and fixes |
| [How it works](docs/how-it-works.md) | sweep, detector, decoder, log format, frame decoders |
| [SatNOGS DB upload](docs/satnogs.md) | sending frames of positively identified satellites to the SatNOGS DB |
| [What is verified](docs/verified.md) | what was tested on real hardware, and what was not |
| [Files](docs/files.md) | what each source file does |
| [Releasing](docs/releasing.md) | version numbers, how to cut a release, author headers |
| [Credits](#credits) · [CHANGELOG](CHANGELOG.md) · [THIRD_PARTY](THIRD_PARTY.md) | softlora and other attributions |

## Quick start

```bash
git clone https://github.com/N6RFM/lorascan.git && cd lorascan
python3 -m venv .venv && . .venv/bin/activate        # Debian/Ubuntu need a venv (PEP 668)
pip install -r requirements.txt                       # numpy, scipy, softlora, skyfield, sgp4

python3 scan.py --sim --implicit 16                   # try the UI with synthetic signals, no hardware
```

Open <http://localhost:8080/>. With a radio:

```bash
python3 scan.py --spy 192.168.1.50:5555 --gain 21                       # Airspy R2 behind a spyserver
python3 scan.py --radio r2 --gain 15                                    # Airspy R2 on this computer
python3 scan.py --radio mini --gain 15                                  # Airspy Mini on this computer
python3 scan.py --radio soapy --soapy-args driver=airspy --gain 15      # any SoapySDR radio (see docs/radios.md)
```

Your station settings can live in a file: copy `station.example.json` to `station.json` (option names without the dashes) and start with `./lorascan.sh restart`; see docs/cheatsheet.md.

Add `--elements active.json --lat 40.0 --lon -90.0 --alt 200` (your own position, metres) to enable the
Identify button and the "who" hints. Get elements from CelesTrak and keep them fresh (see [Keeping elements fresh](docs/elements.md#keeping-elements-fresh)).

## What is verified

Tested on a real Airspy R2 through a spyserver with real satellites: blind detection, 125 kHz and 62.5 kHz LoRa decodes
with valid CRCs, and Doppler identification. **Not yet verified:** the native Airspy and SoapySDR
sources on real hardware, and softlora's frequency-offset sign. Details: [docs/verified.md](docs/verified.md).
Reports of what happens on your hardware are the most useful contribution.

## Credits

**Authors:** N6RFM (author and maintainer) with Claude (Anthropic). See [AUTHORS.md](AUTHORS.md).

**The LoRa decoding is not ours.** Packet synchronisation, demodulation, Hamming/CRC decoding and Chase soft decoding are
done by **[softlora](https://pypi.org/project/softlora/)** ("LoRa satellite receiver - sync, demodulate, and decode",
version 0.5.3 when this was written) by **LibreCube and Hamza Hassan**, MIT licence, project page
<https://gitlab.com/librecube/prototypes/gsoc-lora-sat-receiver>. lorascan installs it unmodified from PyPI
(`pip install softlora`) and calls its `LoRaDecoder`. softlora offers synchronisation options named `xhonneux` and
`gr-lora-sdr`; see softlora's own documentation for where those come from. Without softlora, lorascan still detects
packets but cannot decode them. `lora_tx.py` (the synthetic transmitter used by the simulator and tests) is adapted
from softlora's test helpers.

**Other people's data.** The identification work in [the survey](https://github.com/N6RFM/lora-sat-survey-435-438mhz) uses fits and first-byte tables from **PE2BZ (Ben)**, who identified several of the 2026-257 objects independently from his own TinyGS logs, and the first-byte unit-number idea and frame comparisons of **TA8WTF**. The TinyGS survey entries matched to satellites in [the survey results](https://github.com/N6RFM/lora-sat-survey-435-438mhz/blob/main/docs/results.md) were mostly found and filed by **K4KDR (Scott)** and **PE2BZ**, with **PE0SAT**'s channel list for the COSMOS 2026-023 group and his entries Surv_CSTP_261114_A and _C. Their results are weighed the same as ours.

**What lorascan adds:** the blind wideband detector, the sweep and retune engine, the spyserver / native Airspy /
SoapySDR sources, the web UI, logging, the same-slope alias retry, the frame decoders in `classify.py`, and the offline
Doppler identification (`identify.py`, using skyfield and sgp4). Orbital elements come from CelesTrak or similar and
are not included. Channel hints come from amateur-radio community reports (TinyGS, SatNOGS, project documentation).
Licences and notices: [THIRD_PARTY.md](THIRD_PARTY.md). lorascan itself is MIT licensed, copyright N6RFM and contributors ([LICENSE](LICENSE)).
