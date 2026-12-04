# Third-party notices

## softlora (the LoRa decoder)

* Package: `softlora` on PyPI, version 0.5.3 when this was written. "LoRa satellite receiver - sync, demodulate, and decode".
* Authors: LibreCube (info@librecube.org) and Hamza Hassan.
* Project: https://gitlab.com/librecube/prototypes/gsoc-lora-sat-receiver
* Licence: MIT.
* Use here: installed unmodified from PyPI; `lora_decode.py` calls `softlora.LoRaDecoder` for synchronisation,
  demodulation, header/payload/CRC decoding and Chase soft decoding. All LoRa packet decoding in lorascan is softlora's.
* `lora_tx.py` (`encode_symbols`, `modulate`) is adapted from softlora's test helpers (`tests/tx_helpers.py`, MIT).
  It is used only by the simulator and self-tests, and needs `softlora.coding` for the whitening table and CRC.

## Other runtime dependencies (own licences)

numpy, scipy (numerics); skyfield and sgp4 (orbit propagation, only for identify.py); libairspy / SoapySDR
(only if you use `--radio`, loaded from your system).

## Protocol and data sources

* The spyserver protocol constants follow the publicly documented Airspy spyserver client header.
* Orbital elements (TLE/OMM) are downloaded by the user, for example from CelesTrak, and are not included.
* Satellite channel and frame information used as hints in `classify.py` comes from the amateur-radio community
  (TinyGS, SatNOGS, project documentation) and was checked against captured packets; it is not an official specification.
