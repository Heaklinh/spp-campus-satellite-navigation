"""
rinex_nav.py - read broadcast ephemerides from a RINEX 3 navigation file

Each GPS / Galileo / BeiDou / QZSS record is 8 lines:
  line 0: satellite, clock reference time toc (yyyy mm dd hh mm ss), af0, af1, af2
  lines 1-7: four numbers each, 19 characters wide, written with 'D' as exponent
GLONASS and SBAS records are 4 lines (a different kind of orbit model) and are
skipped for now.

The order of the numbers is fixed by the RINEX 3 standard (Table A6 for GPS):
  1: IODE  Crs  Delta_n  M0
  2: Cuc   e    Cus      sqrtA
  3: toe   Cic  OMEGA0   Cis
  4: i0    Crc  omega    OMEGA_DOT
  5: IDOT  L2_codes  GPS_week  L2P_flag
  6: SV_accuracy  health  TGD  IODC
  7: transmission_time  fit_interval
"""

from datetime import datetime

from gnss_time import gps_week_tow, wrap_week

ORBIT_FIELDS = [
    "IODE", "Crs", "delta_n", "M0",
    "Cuc", "e", "Cus", "sqrtA",
    "toe", "Cic", "OMEGA0", "Cis",
    "i0", "Crc", "omega", "OMEGA_DOT",
    "IDOT", "codes_L2", "week", "L2P_flag",
    "sv_accuracy", "health", "TGD", "IODC",
    "transmit_time", "fit_interval",
]
LINES_PER_RECORD = {"G": 8, "E": 8, "C": 8, "J": 8, "I": 8, "R": 4, "S": 4}


def rnx_float(text):
    text = text.strip().replace("D", "E").replace("d", "e")
    return float(text) if text else 0.0


def read_rinex_nav(path, systems=("G",)):
    """Return {satellite: [ephemeris dict, ...]} for the requested systems."""
    with open(path) as f:
        lines = f.read().splitlines()
    i = next(k for k, line in enumerate(lines) if "END OF HEADER" in line) + 1

    ephs = {}
    while i < len(lines):
        line = lines[i]
        sys_id = line[0]
        n_lines = LINES_PER_RECORD.get(sys_id)
        if n_lines is None:                  # blank or unknown line
            i += 1
            continue
        if sys_id in systems:
            block = lines[i:i + n_lines]
            sat = line[0:3].replace(" ", "0")
            y, mo, d, h, mi, s = (int(x) for x in line[4:23].split())
            toc_week, toc = gps_week_tow(datetime(y, mo, d, h, mi, s))
            eph = {"sat": sat, "toc": toc, "toc_week": toc_week,
                   "af0": rnx_float(line[23:42]), "af1": rnx_float(line[42:61]),
                   "af2": rnx_float(line[61:80])}
            values = []
            for b in block[1:]:
                values += [rnx_float(b[4 + 19 * j: 4 + 19 * (j + 1)]) for j in range(4)]
            eph.update(zip(ORBIT_FIELDS, values))
            # The fields keep GPS names, but some mean something else for other systems:
            #  Galileo line 6: SISA, health, BGD(E5a/E1), BGD(E5b/E1). u-blox logs I/NAV,
            #    whose clock is referred to E1/E5b, so an E1-only user subtracts BGD(E5b/E1).
            #  BeiDou  line 6: accuracy, SatH1 (health), TGD1 (B1I/B3I), TGD2. B1I users subtract TGD1.
            #    BeiDou times (toc, toe) are in BeiDou Time (BDT), 14 s behind GPS time.
            if sys_id == "E":
                eph["TGD"] = eph["IODC"]          # 4th number of line 6 = BGD E5b/E1
            ephs.setdefault(sat, []).append(eph)
        i += n_lines
    return ephs


def read_iono_params(path):
    """GPS Klobuchar coefficients from the header lines labelled IONOSPHERIC CORR:
        GPSA  alpha0 alpha1 alpha2 alpha3
        GPSB  beta0  beta1  beta2  beta3
    Returns (alpha list, beta list), or (None, None) if they are missing."""
    alpha = beta = None
    with open(path) as f:
        for line in f:
            if "END OF HEADER" in line:
                break
            if "IONOSPHERIC CORR" in line:
                vals = [rnx_float(line[5 + 12 * k: 5 + 12 * (k + 1)]) for k in range(4)]
                if line.startswith("GPSA"):
                    alpha = vals
                elif line.startswith("GPSB"):
                    beta = vals
    return alpha, beta


def select_ephemeris(ephs, sat, tow, max_age=7200.0):
    """Pick the healthy ephemeris whose toe is closest to tow (seconds of week).
    Returns None if the satellite has no usable ephemeris (Stage 2 design rule 2)."""
    best, best_age = None, max_age
    for eph in ephs.get(sat, []):
        health = int(eph["health"])
        if sat[0] == "J":
            # QZSS: bit 0 of the health word reports the L6 signal (formerly LEX) only,
            # not L1 C/A, which we use. RTKLIB masks it the same way (rtkcmn.c satexclude).
            # Found by the RTKLIB check in Stage 7: before this fix QZSS was never used.
            health &= 0xFE
        if health != 0:
            continue
        age = abs(wrap_week(tow - eph["toe"]))
        if age <= best_age:
            best, best_age = eph, age
    return best
