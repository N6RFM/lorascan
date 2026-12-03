# Third-party notices

* `lora_tx.py` (`encode_symbols`, `modulate`) is adapted from the test helpers of **softlora**
  (`tests/tx_helpers.py`, MIT licence). It is used only by the simulator and self-tests.
* The scanner imports **softlora** at run time for decoding (MIT licence), and depends on numpy,
  scipy, skyfield and sgp4 under their own licences.
* The spyserver protocol constants follow the publicly documented Airspy spyserver client header.
