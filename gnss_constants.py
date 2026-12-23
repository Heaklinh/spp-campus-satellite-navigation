"""
gnss_constants.py - physical constants and signal frequencies used across the project.
Values from the interface control documents (IS-GPS-200, Galileo OS SIS ICD, BDS-SIS-ICD).
"""

C = 299792458.0                  # speed of light in vacuum (m/s), exact by definition

# Carrier frequencies (Hz) of the primary signals we use
FREQ = {
    "G": 1575.42e6,              # GPS L1
    "E": 1575.42e6,              # Galileo E1 (same frequency as GPS L1)
    "J": 1575.42e6,              # QZSS L1
    "C": 1561.098e6,             # BeiDou B1I
    # GLONASS is left out on purpose: it uses FDMA, every satellite has its own
    # frequency 1602 MHz + k * 0.5625 MHz, so it needs the channel number k per satellite.
}

# Wavelength lambda = c / f  (about 0.19 m on L1)
WAVELENGTH = {s: C / f for s, f in FREQ.items()}

SYS_NAME = {"G": "GPS", "R": "GLONASS", "E": "Galileo", "C": "BeiDou", "J": "QZSS", "S": "SBAS"}

# Primary (first-frequency) observation codes in Linh's RINEX file
PRIMARY_CODE = {"G": "C1C", "R": "C1C", "E": "C1X", "C": "C2I", "J": "C1C", "S": "C1C"}

LEAP_SECONDS = 18                # GPS time - UTC, valid since 1 Jan 2017
