"""
coords.py - WGS-84 coordinate conversions (Stage 3C, steps 7-8)
"""

import math

import numpy as np

A_WGS84 = 6378137.0                    # semi-major axis (m)
F_WGS84 = 1 / 298.257223563            # flattening
E2_WGS84 = F_WGS84 * (2 - F_WGS84)     # first eccentricity squared


def geodetic_to_ecef(lat_deg, lon_deg, h):
    """Latitude, longitude (deg), ellipsoidal height (m) -> ECEF x, y, z (m). Closed form."""
    lat, lon = math.radians(lat_deg), math.radians(lon_deg)
    N = A_WGS84 / math.sqrt(1 - E2_WGS84 * math.sin(lat) ** 2)   # prime vertical radius
    return np.array([(N + h) * math.cos(lat) * math.cos(lon),
                     (N + h) * math.cos(lat) * math.sin(lon),
                     (N * (1 - E2_WGS84) + h) * math.sin(lat)])


def ecef_to_geodetic(xyz, tol=1e-12):
    """ECEF -> latitude, longitude (deg), height (m). Latitude needs iteration
    because the normal to an ellipsoid does not pass through the Earth's centre."""
    x, y, z = xyz
    lon = math.atan2(y, x)
    p = math.hypot(x, y)
    lat = math.atan2(z, p * (1 - E2_WGS84))          # first guess
    for _ in range(20):
        N = A_WGS84 / math.sqrt(1 - E2_WGS84 * math.sin(lat) ** 2)
        h = p / math.cos(lat) - N
        lat_new = math.atan2(z, p * (1 - E2_WGS84 * N / (N + h)))
        if abs(lat_new - lat) < tol:
            lat = lat_new
            break
        lat = lat_new
    N = A_WGS84 / math.sqrt(1 - E2_WGS84 * math.sin(lat) ** 2)
    h = p / math.cos(lat) - N
    return math.degrees(lat), math.degrees(lon), h


def enu_matrix(lat_deg, lon_deg):
    """Rotation matrix R: ECEF vector -> local East, North, Up vector."""
    lat, lon = math.radians(lat_deg), math.radians(lon_deg)
    sl, cl, sp, cp = math.sin(lon), math.cos(lon), math.sin(lat), math.cos(lat)
    return np.array([[-sl, cl, 0.0],
                     [-sp * cl, -sp * sl, cp],
                     [cp * cl, cp * sl, sp]])


def azimuth_elevation(rcv_xyz, sat_xyz, lat_deg, lon_deg):
    """Azimuth (deg, clockwise from North) and elevation (deg) of a satellite seen from rcv."""
    e, n, u = enu_matrix(lat_deg, lon_deg) @ (np.asarray(sat_xyz) - np.asarray(rcv_xyz))
    az = math.degrees(math.atan2(e, n)) % 360.0
    el = math.degrees(math.atan2(u, math.hypot(e, n)))
    return az, el
