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

**SoapySDR (`--radio soapy`)** drives any radio that SoapySDR has a module for. Step by step, in [its own section
below](#using-soapysdr-step-by-step).

**Spyserver (`--spy`)**: usually one client at a time, so close SDR# / SDR++ first ("connection closed by server"
means someone else is attached). Options: `--decim`, `--link-sps`, `--format int16|float|uint8`.

Stay at 2.5-3 MS/s. The usable width per slice is 80 % of the rate (2.0 MHz at 2.5, 2.4 MHz at 3 MS/s), and 6 or
10 MS/s makes the detector several times more expensive. Only one program can hold a native radio at a time.

## Using SoapySDR step by step

Use this when you have a radio other than an Airspy, or an Airspy you would rather reach through SoapySDR. **Untested on
real hardware** so far: the code is checked against a fake SoapySDR object only, and reports are welcome.

**1. Install SoapySDR and the module for your radio** (Debian/Ubuntu names; other systems differ):

```bash
sudo apt install python3-soapysdr soapysdr-tools soapysdr-module-airspy     # Airspy R2 / Mini
# other radios: soapysdr-module-rtlsdr, soapysdr-module-hackrf, soapysdr-module-sdrplay, soapysdr-module-all
```

**2. Let the virtual environment see the system bindings.** The Python bindings come from apt, not pip, so the venv must
be created with `--system-site-packages` (an existing venv can be recreated; `pip install -r requirements.txt` again):

```bash
cd ~/lorascan
rm -rf .venv && python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -c "import SoapySDR; print(SoapySDR.getAPIVersion())"     # must print a version, not an error
```

**3. Find the radio and read what it offers:**

```bash
SoapySDRUtil --find                       # lists devices, e.g.  driver=airspy,serial=...
SoapySDRUtil --probe="driver=airspy"      # sample rates, gain range and gain names
```

**4. Run it.** `--soapy-args` is the device string from step 3 (default `driver=airspy`):

```bash
.venv/bin/python scan.py --radio soapy --soapy-args "driver=airspy" --gain 15
.venv/bin/python scan.py --radio soapy --soapy-args "driver=airspy,serial=0123456789ABCDEF" --gain 15   # several radios
.venv/bin/python scan.py --radio soapy --soapy-args "driver=hackrf" --fs 2.5 --gain 20                  # another driver
```

What to know:

- **Sample rate.** lorascan picks 3 MS/s if the radio offers it, otherwise 2.5 MS/s. Force one with `--fs MSPS`. The rate
  must be one the radio lists in `--probe`, and the rate divided by 62.5, 125 and 250 kHz must be a whole number, which
  is true for 2.5 and 3 MS/s but not for 2.4 or 2.56 MS/s (so many RTL-SDR default rates do not work). It exits with the
  list of rates the device offers when you ask for one it lacks. Stay at 2.5-3 MS/s.
- **Gain.** `--gain` is applied as the device's *overall* gain with automatic gain off. The scale differs between drivers,
  so take the range from `--probe` rather than copying the Airspy numbers (0-21 is the native Airspy scale). If the band
  looks flat or the load is very high, change the gain first.
- **Bias-T.** For an LNA that needs power from the radio; otherwise leave it off. `--bias-t` adds `biastee=true` to the device
  string and also tries the `biastee` setting. You can set it yourself, e.g. `--soapy-args "driver=airspy,biastee=true"`.
  If the driver has no such setting, the start-up line says so, and bias-T may not be on. Check it with a meter or by watching
  the LNA's effect. With stock SoapyAirspy the bias tee is applied when the device is created and can be lost before
  streaming; the fork [N6RFM/SoapyAirspy_n6rfm](https://github.com/N6RFM/SoapyAirspy_n6rfm) re-applies it as streaming starts
  and reads `biastee`, `gains` (linearity / sensitivity / manual), `bitpack` and `bufsize` from the device string, so with
  it, put them in `--soapy-args`.
- **Everything else is the same** as with the other radios: `--centers`, `--usable`, `--elements`, `--lat`, `--lon`, `--alt`
  and the web UI work unchanged.
- **One program at a time** can hold the radio, so close SDR++, GQRX or `rtl_*` tools first.
- **If it does not start**, the message says why: missing bindings (step 2), no device (`SoapySDRUtil --find` shows nothing:
  check the cable, the udev rule and the module), or an unsupported rate.

