# Choosing the radio

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

| You have | Command | Default rate |
|---|---|---|
| Airspy R2 behind a spyserver | `python3 scan.py --spy HOST:5555 --gain 21` | 2.5 MS/s (set by the server) |
| Airspy R2 on this computer | `python3 scan.py --radio r2 --gain 15` | 2.5 MS/s |
| Airspy Mini on this computer | `python3 scan.py --radio mini --gain 15` | 3 MS/s |
| Either Airspy, auto-detected | `python3 scan.py --radio airspy` | 2.5 / 3 MS/s |
| Anything SoapySDR drives | `python3 scan.py --radio soapy --soapy-args driver=airspy --gain 15` | 3 MS/s if offered, else 2.5 |
| No hardware | `python3 scan.py --sim` | 2.5 MS/s |

**Native Airspy (`--radio r2|mini|airspy`)** talks to libairspy directly; no extra Python package. Install the
system library (`sudo apt install libairspy0 airspy`) and make sure you have USB permission (the `airspy` package
usually installs the udev rule; unplug and replug). It refuses to start if you ask for `mini` and an R2 is plugged in.
Options: `--fs MSPS` (the radio must offer it, and fs divided by 62.5/125/250 kHz must be an integer),
`--gain 0-21` with `--gain-mode sensitivity|linearity`, `--serial HEX` if you have several, and `--bias-t` to power an
external LNA (off by default; leave it off unless your LNA needs it).

**SoapySDR (`--radio soapy`)** needs the Python bindings and a module for your radio
(`sudo apt install python3-soapysdr soapysdr-module-airspy`; create the venv with `--system-site-packages` so it can
see them). `--gain` is passed as the overall gain. Other Soapy radios should work but are untried.

**Spyserver (`--spy`)**: usually one client at a time, so close SDR# / SDR++ first ("connection closed by server"
means someone else is attached). Options: `--decim`, `--link-sps`, `--format int16|float|uint8`.

Stay at 2.5-3 MS/s. The usable width per slice is 80 % of the rate (2.0 MHz at 2.5, 2.4 MHz at 3 MS/s), and 6 or
10 MS/s makes the detector several times more expensive. Only one program can hold a native radio at a time.
