# Tianqi RTL-SDR regression test

Reference: https://github.com/N6RFM/lorascan/issues/1

Recorded by Vasilis Nazaris (nazarisb), Greece.

- UTC: 2026-12-07 15:05:36.524
- Receiver: RTL-SDR V3, R820T
- Antenna: Homemade QFH
- Sample rate: 250000 S/s
- Slice center: 400285000 Hz
- Detector offset: -24581.788 Hz
- LoRa: SF10, BW125 kHz, LDRO enabled
- SNR: -10.08 dB
- Expected payload: 100 bytes, valid CRC
- Format: NumPy complex64

The recording contains real satellite IQ samples saved
after baseband translation. The test reconstructs the
original detector frequency offset before exercising
channel extraction and decoding.

Validated against upstream commit:
5d7577d8e9a92f9b288d68f83d8e7ad359e529cc

SoftLoRa version: 0.5.3

Run with the LoRaScan repository on PYTHONPATH:

PYTHONPATH=/path/to/lorascan python test_tianqi_rtlsdr.py

Added to the lorascan test suite as `test/test_tianqi_rtlsdr.py` (the test is Vasilis's, with the data folder changed).
Checksums of the data files: `sha256sum -c SHA256SUMS` in this folder.
