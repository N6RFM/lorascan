# Authors

* **N6RFM** (<https://github.com/N6RFM>): author and maintainer. Project concept and direction, the radio setup and
  all real-world testing (Airspy R2 / spyserver, captures of amateur-band LoRa satellites), and
  the identification of what the scanner heard.
* Code written with the assistance of **Claude** (Anthropic), which also appears as a co-author in the commit trailers.

## Contributors

* **Ben, PE2BZ**: independent identification data and analysis. His own TinyGS logs and Airspy scan gave the first-byte table for the 2026-257 objects, independent fits of D, E, H and J, and pass-by-pass fits of the 2025-155 objects (`3c` is CSTP-4.1, `3d` is CSTP-4.2), plus the lesson that old elements cannot separate the four CSTP-4 satellites. His results are weighed the same as ours in [the survey](https://github.com/N6RFM/lora-sat-survey-435-438mhz).
* **Scott, K4KDR**: heard and filed many of the LoRa signals this project identifies as TinyGS survey entries (`Surve-<date>-K4KDR`: Polytech Universe-4 on 435.25, 2025-313V on 436.995, the SM-3.1 beacon channel, COSMOS 2605 and 2608, CSTP-2.1 and others, plus Surv_CSTP_261114_D). Matching those entries to satellites by first byte is the work in [the survey results](https://github.com/N6RFM/lora-sat-survey-435-438mhz/blob/main/docs/results.md).
* **PE0SAT**: the channel list for the COSMOS 2026-023 satellites on the Libre Space forum (430.492 to 431.052 MHz) and the TinyGS survey entries Surv_CSTP_261114_A and _C, which gave 2026-257F and 2025-313AF their beacon identifications.
* **Vasilis Nazaris (nazarisb)** (Greece): found and diagnosed the channel-extraction failure for slow radios such as an RTL-SDR at 250 kS/s (issue #1), tested the fix on his own Tianqi recordings, and contributed a real IQ snippet and a regression test (`test/test_tianqi_rtlsdr.py`).
* **TA8WTF** (Turkey): the idea that the first byte is a unit number within a launch, first bytes `4b`, `4c`, `4d` and `45` from his own frames, and the name ANSAT-1 for first byte `45` (from his TinyGS log).

Third-party code and libraries are credited in [THIRD_PARTY.md](THIRD_PARTY.md); the LoRa decoder is
[softlora](https://pypi.org/project/softlora/) by LibreCube and Hamza Hassan.
