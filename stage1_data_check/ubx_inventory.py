"""
Stage 1 - UBX data inventory
============================
Goal: find out WHAT is inside a u-blox .ubx log before writing any SPP code.

A .ubx file is a stream of binary "frames". Every frame looks like this:

    0xB5 0x62 | class | id | length (2 bytes, little-endian) | payload | CK_A CK_B

  - class + id say which message it is (e.g. 0x02 0x15 = RXM-RAWX)
  - CK_A/CK_B is an 8-bit Fletcher checksum, used to reject corrupted frames

This script uses only the Python standard library, so you can see exactly how
the bytes are decoded. Later we may use pyubx2 or RINEX, but it is worth
seeing the raw structure once.

Run:
    python3 ubx_inventory.py ../zedf9p_campus_20261216_164440.ubx
"""

import math
import struct
import sys
from collections import Counter, defaultdict

# Names of the messages we care about (class, id) -> name
MSG_NAMES = {
    (0x01, 0x07): "NAV-PVT  (receiver's own position solution)",
    (0x01, 0x35): "NAV-SAT  (satellite elevation/azimuth/C/N0)",
    (0x01, 0x03): "NAV-STATUS",
    (0x01, 0x04): "NAV-DOP  (receiver's own DOP values)",
    (0x01, 0x01): "NAV-POSECEF",
    (0x01, 0x02): "NAV-POSLLH",
    (0x01, 0x20): "NAV-TIMEGPS",
    (0x01, 0x21): "NAV-TIMEUTC",
    (0x01, 0x43): "NAV-SIG",
    (0x02, 0x15): "RXM-RAWX (raw pseudorange / phase / Doppler)",
    (0x02, 0x13): "RXM-SFRBX (broadcast navigation message words)",
    (0x0A, 0x04): "MON-VER",
    (0x0A, 0x09): "MON-HW",
}

# u-blox gnssId -> constellation name
GNSS = {0: "GPS", 1: "SBAS", 2: "Galileo", 3: "BeiDou", 5: "QZSS", 6: "GLONASS", 7: "NavIC"}


def iter_frames(data):
    """Yield (cls, mid, payload) for every frame with a valid checksum."""
    i, n, bad = 0, len(data), 0
    while i < n - 8:
        if data[i] != 0xB5 or data[i + 1] != 0x62:   # look for sync chars
            i += 1
            continue
        cls, mid = data[i + 2], data[i + 3]
        length = struct.unpack_from("<H", data, i + 4)[0]
        end = i + 6 + length
        if end + 2 > n:
            break
        # Fletcher checksum over class, id, length and payload
        ck_a = ck_b = 0
        for b in data[i + 2:end]:
            ck_a = (ck_a + b) & 0xFF
            ck_b = (ck_b + ck_a) & 0xFF
        if ck_a == data[end] and ck_b == data[end + 1]:
            yield cls, mid, data[i + 6:end]
            i = end + 2
        else:
            bad += 1
            i += 1
    iter_frames.bad_frames = bad


def main(path):
    data = open(path, "rb").read()
    print(f"File: {path}\nSize: {len(data)/1e6:.2f} MB\n")

    counts = Counter()
    rawx_tow, rawx_nmeas = [], []
    meas_by_sys = Counter()          # all RAWX measurements per constellation
    prvalid_by_sys = Counter()       # of those, how many have a valid pseudorange
    cno_by_sys = defaultdict(list)
    sats_by_sys = defaultdict(set)
    sigs = Counter()
    sfrbx_by_sys = Counter()
    sfrbx_sats = defaultdict(set)
    pvt = []                         # (iTOW, fixType, numSV, lat, lon, h, hAcc, vAcc, pDOP)
    leap = None
    has_navsat = False

    for cls, mid, p in iter_frames(data):
        counts[(cls, mid)] += 1

        if (cls, mid) == (0x02, 0x15):                      # RXM-RAWX
            rcv_tow, week, leap_s, nmeas = struct.unpack_from("<dHbB", p, 0)
            leap = leap_s
            rawx_tow.append(rcv_tow)
            rawx_nmeas.append(nmeas)
            for k in range(nmeas):
                o = 16 + 32 * k
                gnss_id, sv_id, sig_id = p[o + 20], p[o + 21], p[o + 22]
                cno, trk = p[o + 26], p[o + 30]
                s = GNSS.get(gnss_id, str(gnss_id))
                meas_by_sys[s] += 1
                sats_by_sys[s].add(sv_id)
                sigs[(s, sig_id)] += 1
                cno_by_sys[s].append(cno)
                if trk & 0x01:                               # bit 0 = prValid
                    prvalid_by_sys[s] += 1

        elif (cls, mid) == (0x02, 0x13):                    # RXM-SFRBX
            s = GNSS.get(p[0], str(p[0]))
            sfrbx_by_sys[s] += 1
            sfrbx_sats[s].add(p[1])

        elif (cls, mid) == (0x01, 0x07):                    # NAV-PVT
            itow = struct.unpack_from("<I", p, 0)[0]
            fix, numsv = p[20], p[23]
            lon, lat, h = struct.unpack_from("<iii", p, 24)
            hacc, vacc = struct.unpack_from("<II", p, 40)
            pdop = struct.unpack_from("<H", p, 76)[0]
            pvt.append((itow, fix, numsv, lat * 1e-7, lon * 1e-7, h / 1000,
                        hacc / 1000, vacc / 1000, pdop * 0.01))

        elif (cls, mid) == (0x01, 0x35):
            has_navsat = True

    # ---------------- report ----------------
    print("1) Message types found")
    for key, c in sorted(counts.items(), key=lambda kv: -kv[1]):
        name = MSG_NAMES.get(key, "other")
        print(f"   0x{key[0]:02X} 0x{key[1]:02X}  {name:52s} {c:7d}")
    print(f"   frames rejected by checksum: {iter_frames.bad_frames}\n")

    if rawx_tow:
        dt = [b - a for a, b in zip(rawx_tow, rawx_tow[1:])]
        dtc = Counter(round(x, 3) for x in dt)
        print("2) RXM-RAWX (raw measurements)")
        print(f"   epochs: {len(rawx_tow)},  GPS time of week {rawx_tow[0]:.3f} -> {rawx_tow[-1]:.3f} s")
        print(f"   duration: {(rawx_tow[-1]-rawx_tow[0])/60:.1f} min,  leap seconds reported: {leap}")
        print(f"   epoch interval counts: {dict(dtc.most_common(5))}")
        print(f"   measurements per epoch: min {min(rawx_nmeas)}, mean {sum(rawx_nmeas)/len(rawx_nmeas):.1f}, max {max(rawx_nmeas)}")
        print("   per constellation:  #sats  #meas  %prValid  mean C/N0 (dB-Hz)")
        for s in sorted(meas_by_sys):
            pv = 100 * prvalid_by_sys[s] / meas_by_sys[s]
            mc = sum(cno_by_sys[s]) / len(cno_by_sys[s])
            print(f"     {s:8s} {len(sats_by_sys[s]):5d} {meas_by_sys[s]:7d} {pv:8.1f}  {mc:6.1f}")
        print(f"   signals (constellation, sigId): {dict(sorted(sigs.items()))}\n")
    else:
        print("2) NO RXM-RAWX found -> no raw pseudoranges, SPP from this file is impossible\n")

    print("3) RXM-SFRBX (navigation message for ephemeris)")
    if sfrbx_by_sys:
        for s in sorted(sfrbx_by_sys):
            print(f"     {s:8s} {sfrbx_by_sys[s]:6d} subframes from {len(sfrbx_sats[s])} satellites")
    else:
        print("     none -> ephemeris must come from another source (e.g. IGS broadcast file)")
    print()

    print("4) NAV-PVT (receiver's own solution - useful as a REFERENCE, not as our answer)")
    if pvt:
        fixc = Counter(r[1] for r in pvt)
        print(f"   records: {len(pvt)},  fixType counts: {dict(fixc)}  (3 = 3D fix)")
        good = [r for r in pvt if r[1] >= 3]
        if good:
            lat0, lon0 = good[0][3], good[0][4]
            k_n = 111320.0
            k_e = 111320.0 * math.cos(math.radians(lat0))
            dist = [math.hypot((r[3]-lat0)*k_n, (r[4]-lon0)*k_e) for r in good]
            path_len = sum(math.hypot((b[3]-a[3])*k_n, (b[4]-a[4])*k_e) for a, b in zip(good, good[1:]))
            print(f"   first 3D fix: lat {lat0:.6f}, lon {lon0:.6f}, h {good[0][5]:.1f} m")
            print(f"   max distance from first fix: {max(dist):.1f} m,  summed path length: {path_len:.0f} m")
            print(f"   numSV used: min {min(r[2] for r in good)}, max {max(r[2] for r in good)}")
            print(f"   receiver hAcc (m): median {sorted(r[6] for r in good)[len(good)//2]:.2f}, max {max(r[6] for r in good):.2f}")
            print(f"   receiver PDOP: min {min(r[8] for r in good):.2f}, max {max(r[8] for r in good):.2f}")
    else:
        print("   none")
    print(f"\n5) NAV-SAT (elevation/azimuth) present: {has_navsat}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 ubx_inventory.py <file.ubx>")
    main(sys.argv[1])
