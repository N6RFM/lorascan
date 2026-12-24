# Authors

* **N6RFM** (<https://github.com/N6RFM>): author and maintainer. Project concept and direction, the radio setup and
  all real-world testing (Airspy R2 / spyserver, captures of amateur-band LoRa satellites), and
  the identification of what the scanner heard.
* Code written with the assistance of **Claude** (Anthropic), which also appears as a co-author in the commit trailers.

## Contributors

* **Ben, PE2BZ**: independent identification data and analysis. His own TinyGS logs and Airspy scan gave the first-byte table for the 2026-257 objects, independent fits of D, E, H and J, and pass-by-pass fits of the 2025-155 objects (`3c` is CSTP-4.1, `3d` is CSTP-4.2), plus the lesson that old elements cannot separate the four CSTP-4 satellites. His results are weighed the same as ours in [docs/example.md](docs/example.md).
* **Vasilis Nazaris (nazarisb)** (Greece): found and diagnosed the channel-extraction failure for slow radios such as an RTL-SDR at 250 kS/s (issue #1), tested the fix on his own Tianqi recordings, and contributed a real IQ snippet and a regression test (`test/test_tianqi_rtlsdr.py`).
* **TA8WTF** (Turkey): the idea that the first byte is a unit number within a launch, first bytes `4b`, `4c`, `4d` and `45` from his own frames, and the name ANSAT-1 for first byte `45` (from his TinyGS log).

Third-party code and libraries are credited in [THIRD_PARTY.md](THIRD_PARTY.md); the LoRa decoder is
[softlora](https://pypi.org/project/softlora/) by LibreCube and Hamza Hassan.
