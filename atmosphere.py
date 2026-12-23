"""
atmosphere.py - broadcast ionosphere (Klobuchar) and troposphere (Saastamoinen) delay models

Both return a delay in METRES that must be SUBTRACTED from the pseudorange,
because both media make the signal arrive later (pseudorange too long).
"""

import math

from gnss_constants import C, FREQ

F_L1 = 1575.42e6


def klobuchar(lat_deg, lon_deg, az_deg, el_deg, tow, alpha, beta, freq=F_L1):
    """GPS broadcast ionospheric model (IS-GPS-200, 20.3.3.5.2.5).

    lat, lon     receiver geodetic position (deg)
    az, el       satellite azimuth / elevation seen from the receiver (deg)
    tow          GPS seconds of week
    alpha, beta  the 8 broadcast coefficients (nav header lines GPSA / GPSB)
    freq         signal frequency; the delay scales as (f_L1 / f)^2

    The model works in SEMICIRCLES (1 semicircle = 180 deg) because the broadcast
    coefficients are defined that way. It assumes all electrons sit in a thin shell
    350 km up, finds where the signal pierces that shell, and gives a delay that
    follows a half-cosine peaking at 14:00 local time.
    """
    phi_u, lam_u = lat_deg / 180.0, lon_deg / 180.0          # semicircles
    A = math.radians(az_deg)
    E = el_deg / 180.0
    psi = 0.0137 / (E + 0.11) - 0.022                         # Earth-centred angle to the pierce point
    phi_i = max(-0.416, min(0.416, phi_u + psi * math.cos(A)))   # pierce-point latitude
    lam_i = lam_u + psi * math.sin(A) / math.cos(phi_i * math.pi)  # pierce-point longitude
    phi_m = phi_i + 0.064 * math.cos((lam_i - 1.617) * math.pi)  # geomagnetic latitude
    t = (4.32e4 * lam_i + tow) % 86400.0                        # local time at the pierce point (s)
    F = 1.0 + 16.0 * (0.53 - E) ** 3                            # obliquity (slant) factor
    amp = max(0.0, sum(a * phi_m ** k for k, a in enumerate(alpha)))
    per = max(72000.0, sum(b * phi_m ** k for k, b in enumerate(beta)))
    x = 2.0 * math.pi * (t - 50400.0) / per                     # phase; peak at 14:00 local
    if abs(x) < 1.57:
        delay = F * (5e-9 + amp * (1 - x * x / 2 + x ** 4 / 24))
    else:
        delay = F * 5e-9                                        # night-time constant 5 ns
    return C * delay * (F_L1 / freq) ** 2


def saastamoinen(lat_deg, h, el_deg, humidity=0.7):
    """Tropospheric delay (m) with the Saastamoinen model and a standard atmosphere.

    Pressure P (hPa), temperature T (K) and water-vapour pressure e (hPa) are not
    measured, so they come from a standard atmosphere at height h. Guangzhou is humid,
    so relative humidity 0.7 is used.
      hydrostatic (dry) part ~ 2.3 m at zenith, well modelled
      wet part               ~ 0.1-0.4 m at zenith, poorly modelled (weather)
    Divided by cos(z) = sin(elevation): the lower the satellite, the longer the path.
    """
    if el_deg <= 0 or h < -100.0 or h > 1e4:
        # Outside the troposphere model's range. Happens only while least squares is
        # still converging (estimate temporarily km above the surface). RTKLIB uses the
        # same guard; the next iteration, near the surface, gets the full correction.
        return 0.0
    h = max(0.0, h)
    P = 1013.25 * (1.0 - 2.2557e-5 * h) ** 5.2568
    T = 15.0 - 6.5e-3 * h + 273.16
    e = 6.108 * humidity * math.exp((17.15 * T - 4684.0) / (T - 38.45))
    z = math.radians(90.0 - el_deg)                             # zenith angle
    lat = math.radians(lat_deg)
    dry = 0.0022768 * P / (1.0 - 0.00266 * math.cos(2 * lat) - 0.00028e-3 * h) / math.cos(z)
    wet = 0.002277 * (1255.0 / T + 0.05) * e / math.cos(z)
    return dry + wet
