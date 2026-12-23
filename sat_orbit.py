"""
sat_orbit.py - satellite position and clock from broadcast ephemeris
Algorithm: IS-GPS-200, Table 20-IV (orbit) and 20.3.3.3.3 (clock). See Stage 3B.
Galileo, BeiDou (MEO/IGSO) and QZSS use the same algorithm with their own constants.
BeiDou GEO satellites (C01-C05, C59-C62) need an extra rotation and are NOT supported.
"""

import math

import numpy as np

from gnss_constants import C
from gnss_time import wrap_week

# (gravitational constant mu in m^3/s^2, Earth rotation rate in rad/s) per system
SYS_CONST = {
    "G": (3.986005e14, 7.2921151467e-5),      # GPS, IS-GPS-200
    "J": (3.986005e14, 7.2921151467e-5),      # QZSS uses the GPS values
    "E": (3.986004418e14, 7.2921151467e-5),   # Galileo OS SIS ICD
    "C": (3.986004418e14, 7.292115e-5),       # BeiDou, CGCS2000
}
MU_GPS, OMEGA_E = SYS_CONST["G"]              # used for the Sagnac rotation
BDT_OFFSET = 14.0                             # GPS time - BeiDou time (s)
BDS_GEO = {"C01", "C02", "C03", "C04", "C05", "C59", "C60", "C61", "C62"}


def solve_kepler(M, e, tol=1e-12, max_iter=30):
    """Solve Kepler's equation M = E - e*sin(E) for E by fixed-point iteration."""
    E = M
    for _ in range(max_iter):
        E_new = M + e * math.sin(E)
        if abs(E_new - E) < tol:
            return E_new
        E = E_new
    raise RuntimeError("Kepler's equation did not converge")


def sat_position(eph, t):
    """ECEF position (m) of the satellite at time t (seconds of week, in the SATELLITE
    SYSTEM's time scale, i.e. BDT for BeiDou). Also returns the eccentric anomaly E."""
    mu, omega_e = SYS_CONST[eph["sat"][0]]
    A = eph["sqrtA"] ** 2
    n = math.sqrt(mu / A ** 3) + eph["delta_n"]               # corrected mean motion
    tk = wrap_week(t - eph["toe"])                            # time since reference epoch
    M = eph["M0"] + n * tk                                    # mean anomaly
    E = solve_kepler(M, eph["e"])                             # eccentric anomaly
    e = eph["e"]
    nu = math.atan2(math.sqrt(1 - e * e) * math.sin(E), math.cos(E) - e)   # true anomaly
    phi = nu + eph["omega"]                                   # argument of latitude
    s2, c2 = math.sin(2 * phi), math.cos(2 * phi)
    u = phi + eph["Cus"] * s2 + eph["Cuc"] * c2               # corrected argument of latitude
    r = A * (1 - e * math.cos(E)) + eph["Crs"] * s2 + eph["Crc"] * c2   # corrected radius
    i = eph["i0"] + eph["Cis"] * s2 + eph["Cic"] * c2 + eph["IDOT"] * tk  # corrected inclination
    x_orb, y_orb = r * math.cos(u), r * math.sin(u)           # position in the orbital plane
    Omega = eph["OMEGA0"] + (eph["OMEGA_DOT"] - omega_e) * tk - omega_e * eph["toe"]
    X = x_orb * math.cos(Omega) - y_orb * math.cos(i) * math.sin(Omega)
    Y = x_orb * math.sin(Omega) + y_orb * math.cos(i) * math.cos(Omega)
    Z = y_orb * math.sin(i)
    return np.array([X, Y, Z]), E


def sat_clock(eph, t, E):
    """Satellite clock offset (s) for a single-frequency user: polynomial + relativity - group delay.
    Group delay = TGD (GPS/QZSS L1), BGD E5b/E1 (Galileo E1), TGD1 (BeiDou B1I).
    Returns (total, relativistic part)."""
    mu, _ = SYS_CONST[eph["sat"][0]]
    dt = wrap_week(t - eph["toc"])
    poly = eph["af0"] + eph["af1"] * dt + eph["af2"] * dt * dt
    rel = -2.0 * math.sqrt(mu) / C ** 2 * eph["e"] * eph["sqrtA"] * math.sin(E)
    return poly + rel - eph["TGD"], rel


def transmit_time_and_state(eph, t_rx, pseudorange, n_iter=2):
    """Transmit time, satellite ECEF position at that time, and clock offset.

        t_tx = t_rx - P/c - dts      (Stage 3B, step 7)

    t_rx is GPS seconds of week. For BeiDou it is first converted to BDT (minus 14 s),
    because BeiDou ephemerides are referenced to BDT. Returns t_tx in that system's time."""
    if eph["sat"] in BDS_GEO:
        raise ValueError("BeiDou GEO satellites are not supported")
    if eph["sat"][0] == "C":
        t_rx = t_rx - BDT_OFFSET
    t_sv = t_rx - pseudorange / C          # transmit time on the satellite's own clock
    dts = 0.0
    for _ in range(n_iter):
        t = t_sv - dts                      # current estimate of transmit time
        pos, E = sat_position(eph, t)
        dts, rel = sat_clock(eph, t, E)
    t_true = t_sv - dts
    pos, E = sat_position(eph, t_true)
    dts, rel = sat_clock(eph, t_true, E)
    return t_true, pos, dts, rel
