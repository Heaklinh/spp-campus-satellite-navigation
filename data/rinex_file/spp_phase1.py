"""
Phase 1 - Bare Single Point Positioning (SPP)
GPS only, L1 C/A pseudorange (RINEX code C1C), broadcast ephemeris.

Corrections applied in this phase (the minimum needed for a fix):
  - satellite clock polynomial (af0, af1, af2)
  - receiver clock (estimated as the 4th unknown)

NOT applied yet (these come one at a time in Phase 2):
  - Earth rotation (Sagnac), relativistic clock term, TGD,
    ionosphere (Klobuchar), troposphere (Saastamoinen),
    elevation mask and weighting.

Usage:
  python spp_phase1.py <file.obs> <file.nav> [ref_navpvt.csv]
"""
import sys
import math
from datetime import datetime
import numpy as np

# ---------------- constants (IS-GPS-200 values) ----------------
C = 299792458.0              # speed of light (m/s)
MU = 3.986005e14             # Earth gravitational constant for GPS (m^3/s^2)
OMEGA_E = 7.2921151467e-5    # Earth rotation rate (rad/s)
GPS_EPOCH = datetime(1980, 1, 6)


def gps_seconds_of_week(y, mo, d, h, mi, s):
    """Calendar date in GPS time -> (GPS week, seconds of week)."""
    dt = datetime(y, mo, d, h, mi, int(s)) - GPS_EPOCH
    total = dt.days * 86400 + dt.seconds + (s - int(s))
    return int(total // 604800), total % 604800


def fnum(txt):
    """RINEX numbers use 'D' as exponent (e.g. .1397D-07)."""
    txt = txt.strip().replace('D', 'E').replace('d', 'e')
    return float(txt) if txt else 0.0


# ---------------- RINEX 3 navigation file (GPS records) ----------------
def read_gps_nav(path):
    """Return a list of GPS ephemeris dicts and the Klobuchar alpha/beta."""
    ephs, alpha, beta = [], None, None
    with open(path) as f:
        lines = f.readlines()
    i = 0
    while 'END OF HEADER' not in lines[i]:
        if lines[i].startswith('GPSA'):
            alpha = [fnum(lines[i][5 + 12 * k:17 + 12 * k]) for k in range(4)]
        if lines[i].startswith('GPSB'):
            beta = [fnum(lines[i][5 + 12 * k:17 + 12 * k]) for k in range(4)]
        i += 1
    i += 1
    while i < len(lines):
        line = lines[i]
        sys_id = line[0]
        # number of continuation lines per record depends on the system
        n_more = {'G': 7, 'E': 7, 'C': 7, 'J': 7, 'I': 7, 'R': 3, 'S': 3}.get(sys_id, 7)
        if sys_id != 'G':
            i += 1 + n_more
            continue
        rec = lines[i:i + 8]
        prn = line[0:3]
        y, mo, d, h, mi, s = (int(line[4:8]), int(line[9:11]), int(line[12:14]),
                              int(line[15:17]), int(line[18:20]), int(line[21:23]))
        _, toc = gps_seconds_of_week(y, mo, d, h, mi, s)
        v = [fnum(line[23 + 19 * k:42 + 19 * k]) for k in range(3)]      # af0 af1 af2
        for r in rec[1:]:
            v += [fnum(r[4 + 19 * k:23 + 19 * k]) for k in range(4)]
        e = dict(prn=prn, toc=toc, af0=v[0], af1=v[1], af2=v[2],
                 IODE=v[3], Crs=v[4], dn=v[5], M0=v[6],
                 Cuc=v[7], e=v[8], Cus=v[9], sqrtA=v[10],
                 toe=v[11], Cic=v[12], OMEGA0=v[13], Cis=v[14],
                 i0=v[15], Crc=v[16], omega=v[17], OMEGAdot=v[18],
                 IDOT=v[19], week=v[21], health=v[24], TGD=v[25], IODC=v[26])
        ephs.append(e)
        i += 8
    return ephs, alpha, beta


# ---------------- RINEX 3 observation file ----------------
def read_obs(path, sys_id='G', code='C1C'):
    """Yield (epoch_tow, {prn: pseudorange}) for one system and one code."""
    with open(path) as f:
        lines = f.readlines()
    types, i = {}, 0
    while 'END OF HEADER' not in lines[i]:
        if 'SYS / # / OBS TYPES' in lines[i] and lines[i][0] != ' ':
            s = lines[i][0]
            n = int(lines[i][3:6])
            t = lines[i][7:60].split()
            while len(t) < n:                     # continuation lines
                i += 1
                t += lines[i][7:60].split()
            types[s] = t
        i += 1
    col = types[sys_id].index(code)
    epochs = []
    i += 1
    while i < len(lines):
        line = lines[i]
        if line.startswith('>'):
            y, mo, d, h, mi = (int(line[2:6]), int(line[7:9]), int(line[10:12]),
                               int(line[13:15]), int(line[16:18]))
            s = float(line[18:29])
            nsat = int(line[32:35])
            _, tow = gps_seconds_of_week(y, mo, d, h, mi, s)
            obs = {}
            for r in lines[i + 1:i + 1 + nsat]:
                if r[0] == sys_id:
                    field = r[3 + 16 * col:3 + 16 * col + 14]
                    if field.strip():
                        obs[r[0:3]] = float(field)
            epochs.append((tow, obs))
            i += 1 + nsat
        else:
            i += 1
    return epochs


# ---------------- satellite orbit and clock from broadcast ephemeris ----------------
def select_eph(ephs, prn, t):
    """Pick the healthy ephemeris of this satellite with toe closest to t."""
    cands = [e for e in ephs if e['prn'] == prn and e['health'] == 0]
    if not cands:
        return None
    return min(cands, key=lambda e: abs(wrap_week(t - e['toe'])))


def wrap_week(dt):
    """Keep time differences inside +-half a week (IS-GPS-200 rule)."""
    if dt > 302400:
        dt -= 604800
    elif dt < -302400:
        dt += 604800
    return dt


def sat_clock(e, t):
    """Satellite clock offset (s) from the polynomial only (Phase 1)."""
    dt = wrap_week(t - e['toc'])
    return e['af0'] + e['af1'] * dt + e['af2'] * dt ** 2


def sat_position(e, t):
    """Satellite ECEF position (m) at GPS time t, IS-GPS-200 Table 20-IV."""
    A = e['sqrtA'] ** 2
    n = math.sqrt(MU / A ** 3) + e['dn']              # corrected mean motion
    tk = wrap_week(t - e['toe'])                       # time from ephemeris epoch
    M = e['M0'] + n * tk                               # mean anomaly
    E = M
    for _ in range(10):                                # Kepler's equation
        E_new = M + e['e'] * math.sin(E)
        if abs(E_new - E) < 1e-13:
            E = E_new
            break
        E = E_new
    nu = math.atan2(math.sqrt(1 - e['e'] ** 2) * math.sin(E), math.cos(E) - e['e'])
    phi = nu + e['omega']                              # argument of latitude
    du = e['Cus'] * math.sin(2 * phi) + e['Cuc'] * math.cos(2 * phi)
    dr = e['Crs'] * math.sin(2 * phi) + e['Crc'] * math.cos(2 * phi)
    di = e['Cis'] * math.sin(2 * phi) + e['Cic'] * math.cos(2 * phi)
    u = phi + du
    r = A * (1 - e['e'] * math.cos(E)) + dr
    inc = e['i0'] + di + e['IDOT'] * tk
    xp, yp = r * math.cos(u), r * math.sin(u)          # position in orbital plane
    Om = e['OMEGA0'] + (e['OMEGAdot'] - OMEGA_E) * tk - OMEGA_E * e['toe']
    x = xp * math.cos(Om) - yp * math.cos(inc) * math.sin(Om)
    y = xp * math.sin(Om) + yp * math.cos(inc) * math.cos(Om)
    z = yp * math.sin(inc)
    return np.array([x, y, z])


# ---------------- coordinate helpers ----------------
def ecef2geodetic(p):
    """ECEF (m) -> latitude, longitude (deg), ellipsoidal height (m), WGS-84."""
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f)
    x, y, z = p
    lon = math.atan2(y, x)
    rho = math.hypot(x, y)
    lat = math.atan2(z, rho * (1 - e2))
    for _ in range(10):
        N = a / math.sqrt(1 - e2 * math.sin(lat) ** 2)
        h = rho / math.cos(lat) - N
        lat = math.atan2(z, rho * (1 - e2 * N / (N + h)))
    return math.degrees(lat), math.degrees(lon), h


def geodetic2ecef(lat, lon, h):
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f)
    la, lo = math.radians(lat), math.radians(lon)
    N = a / math.sqrt(1 - e2 * math.sin(la) ** 2)
    return np.array([(N + h) * math.cos(la) * math.cos(lo),
                     (N + h) * math.cos(la) * math.sin(lo),
                     (N * (1 - e2) + h) * math.sin(la)])


def ecef2enu(d, lat, lon):
    """Rotate an ECEF difference vector into East, North, Up at (lat, lon)."""
    la, lo = math.radians(lat), math.radians(lon)
    R = np.array([[-math.sin(lo), math.cos(lo), 0],
                  [-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la)],
                  [math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)]])
    return R @ d


# ---------------- the SPP solver ----------------
def spp_epoch(t_rx, prs, ephs, x0=None, max_iter=10):
    """
    Least-squares position at one epoch.
    t_rx : receiver time tag (GPS seconds of week)
    prs  : {prn: pseudorange in m}
    Returns (xyz, receiver clock bias in m, number of sats, residuals, PDOP) or None.
    """
    sats = []
    for prn, P in prs.items():
        e = select_eph(ephs, prn, t_rx)
        if e is None:
            continue
        # transmit time: the receiver clock error cancels here because P contains it
        t_tx = t_rx - P / C
        dts = sat_clock(e, t_tx)
        t_tx -= dts
        dts = sat_clock(e, t_tx)
        sats.append((prn, P, sat_position(e, t_tx), dts))
    if len(sats) < 4:
        return None
    x = np.zeros(4) if x0 is None else np.r_[x0, 0.0]
    for _ in range(max_iter):
        H, v = [], []
        for prn, P, xs, dts in sats:
            rho = np.linalg.norm(xs - x[:3])
            los = (x[:3] - xs) / rho                     # unit vector satellite -> receiver
            H.append(np.r_[los, 1.0])
            v.append(P - (rho + x[3] - C * dts))         # observed minus computed
        H, v = np.array(H), np.array(v)
        dx = np.linalg.lstsq(H, v, rcond=None)[0]
        x += dx
        if np.linalg.norm(dx[:3]) < 1e-3:
            break
    res = v - H @ dx
    Q = np.linalg.inv(H.T @ H)
    pdop = math.sqrt(Q[0, 0] + Q[1, 1] + Q[2, 2])
    return x[:3], x[3], len(sats), res, pdop


# ---------------- main ----------------
if __name__ == '__main__':
    obs_file, nav_file = sys.argv[1], sys.argv[2]
    ref_file = sys.argv[3] if len(sys.argv) > 3 else None

    ephs, alpha, beta = read_gps_nav(nav_file)
    epochs = read_obs(obs_file, 'G', 'C1C')
    print(f'{len(ephs)} GPS ephemerides, {len(epochs)} epochs')

    ref = {}
    if ref_file:
        import csv
        with open(ref_file) as f:
            for r in csv.DictReader(f):
                ref[round(float(r['gps_tow_s']))] = (float(r['lat_deg']), float(r['lon_deg']),
                                                     float(r['h_ellips_m']))

    # ---- 1) one test epoch, printed step by step ----
    test_tow = 290999        # 08:50:18 GPS time = 08:50:00 UTC
    t_rx, prs = next((t, o) for t, o in epochs if round(t) == test_tow)
    sol = spp_epoch(t_rx, prs, ephs)
    xyz, cdt, n, res, pdop = sol
    lat, lon, h = ecef2geodetic(xyz)
    print(f'\nTest epoch GPS TOW {t_rx:.3f} s, satellites: {sorted(prs)}')
    print(f'  ECEF  = {xyz.round(3)}')
    print(f'  LLH   = {lat:.7f}, {lon:.7f}, {h:.2f} m')
    print(f'  receiver clock = {cdt:.1f} m = {cdt / C * 1e3:.4f} ms, PDOP = {pdop:.2f}')
    print(f'  residuals (m) = {res.round(2)}')
    if test_tow in ref:
        rl = ref[test_tow]
        enu = ecef2enu(xyz - geodetic2ecef(*rl), rl[0], rl[1])
        print(f'  difference to NAV-PVT  E={enu[0]:.2f}  N={enu[1]:.2f}  U={enu[2]:.2f} m')

    # ---- 2) every epoch ----
    out = []
    x_prev = None
    for t_rx, prs in epochs:
        sol = spp_epoch(t_rx, prs, ephs, x0=x_prev)
        if sol is None:
            continue
        xyz, cdt, n, res, pdop = sol
        x_prev = xyz
        lat, lon, h = ecef2geodetic(xyz)
        row = [t_rx, lat, lon, h, cdt, n, pdop, float(np.sqrt(np.mean(res ** 2)))]
        k = round(t_rx)
        if k in ref:
            rl = ref[k]
            row += list(ecef2enu(xyz - geodetic2ecef(*rl), rl[0], rl[1]))
        else:
            row += [np.nan] * 3
        out.append(row)
    out = np.array(out)
    np.savetxt('spp_phase1_result.csv', out, delimiter=',', fmt='%.6f',
               header='gps_tow,lat,lon,h,rcv_clock_m,nsat,pdop,res_rms_m,dE,dN,dU', comments='')
    print(f'\nSolved {len(out)} of {len(epochs)} epochs -> spp_phase1_result.csv')

    ok = ~np.isnan(out[:, 8]) & (out[:, 0] >= 290789 + 0)    # after receiver convergence
    if ok.any():
        dE, dN, dU = out[ok, 8], out[ok, 9], out[ok, 10]
        hz = np.hypot(dE, dN)
        print(f'Compared with NAV-PVT over {ok.sum()} epochs:')
        print(f'  mean  dE={dE.mean():.2f}  dN={dN.mean():.2f}  dU={dU.mean():.2f} m')
        print(f'  horizontal RMS = {np.sqrt(np.mean(hz ** 2)):.2f} m, '
              f'vertical RMS = {np.sqrt(np.mean(dU ** 2)):.2f} m')
