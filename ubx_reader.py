"""
ubx_reader.py - read the receiver's own outputs from the .ubx file, used ONLY as a
reference to check our results (never as input to our SPP solution).
  NAV-PVT: receiver position solution
  NAV-SAT: receiver's azimuth / elevation / C/N0 per satellite
"""

import struct

import pandas as pd

GNSS_LETTER = {0: "G", 1: "S", 2: "E", 3: "C", 5: "J", 6: "R"}


def iter_frames(data):
    """Yield (class, id, payload) for each UBX frame with a valid checksum (see Stage 1)."""
    i, n = 0, len(data)
    while i < n - 8:
        if data[i] != 0xB5 or data[i + 1] != 0x62:
            i += 1
            continue
        length = struct.unpack_from("<H", data, i + 4)[0]
        end = i + 6 + length
        if end + 2 > n:
            break
        ck_a = ck_b = 0
        for b in data[i + 2:end]:
            ck_a = (ck_a + b) & 0xFF
            ck_b = (ck_b + ck_a) & 0xFF
        if ck_a == data[end] and ck_b == data[end + 1]:
            yield data[i + 2], data[i + 3], data[i + 6:end]
            i = end + 2
        else:
            i += 1


def read_reference(path):
    """Return (navpvt DataFrame, navsat DataFrame), both keyed by GPS time of week 'tow' (s)."""
    pvt, sat = [], []
    for cls, mid, p in iter_frames(open(path, "rb").read()):
        if (cls, mid) == (0x01, 0x07):
            lon, lat, h = struct.unpack_from("<iii", p, 24)
            pvt.append({"tow": struct.unpack_from("<I", p, 0)[0] / 1000.0, "fix_type": p[20],
                        "num_sv": p[23], "lat": lat * 1e-7, "lon": lon * 1e-7, "h": h / 1000.0,
                        "h_acc": struct.unpack_from("<I", p, 40)[0] / 1000.0,
                        "pdop": struct.unpack_from("<H", p, 76)[0] * 0.01})
        elif (cls, mid) == (0x01, 0x35):
            tow = struct.unpack_from("<I", p, 0)[0] / 1000.0
            for k in range(p[5]):
                o = 8 + 12 * k
                elev = struct.unpack_from("<b", p, o + 3)[0]
                flags = struct.unpack_from("<I", p, o + 8)[0]
                sat.append({"tow": tow, "sat": f"{GNSS_LETTER.get(p[o], '?')}{p[o + 1]:02d}",
                            "cno": p[o + 2], "elev": elev if abs(elev) <= 90 else None,
                            "azim": struct.unpack_from("<h", p, o + 4)[0],
                            "used": bool(flags & 0x08)})
    return pd.DataFrame(pvt), pd.DataFrame(sat)
