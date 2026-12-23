"""
ekf_zupt.py - zero-velocity update (ZUPT) for our EKF (lecture Ch. 11.3)
========================================================================
When we know we are standing still, we can tell the filter "velocity = 0" as an extra,
very precise pseudo-measurement:   z = 0,  H = [0 0 0 | I3 | 0 ...],  sigma = 0.02 m/s

How do we know we stand still? From Doppler alone, as in the group's StopDetector:
    1. per epoch, a least-squares VELOCITY from all Doppler measurements
           -lambda D + c dts_dot - e.v_sat = -e.v + d      (unknowns v (3) and clock drift d)
       accepted only with >= 5 satellites and residual RMS <= 1 m/s
    2. "slow" = horizontal speed < 0.2 m/s
    3. still = slow for at least 3 consecutive seconds
Same settings as the group, so the results compare.
"""

import numpy as np

from coords import ecef_to_geodetic, enu_matrix
from ekf import DopplerEKF, N_STATE, sat_velocity_and_clock_rate
from gnss_constants import C, FREQ
from spp import sagnac_rotate

STOP_SPEED, STOP_SECONDS, ZUPT_SIGMA = 0.2, 3, 0.02


def doppler_velocity(wls):
    """Velocity (ECEF m/s) from the Doppler of one least-squares epoch, or None."""
    pos = wls["xyz"]
    rows, y = [], []
    for s in wls["sats"]:
        if s.get("doppler") is None or not np.isfinite(s["doppler"]) or "eph" not in s:
            continue
        v_sat, clk_rate = sat_velocity_and_clock_rate(s)
        v_sat = sagnac_rotate(v_sat, s["rho"] / C)
        lam = C / FREQ[s["sat"][0]]
        rows.append(np.r_[-s["e"], 1.0])
        y.append(-lam * s["doppler"] + clk_rate - s["e"] @ v_sat)
    if len(rows) < 5:
        return None
    A, y = np.array(rows), np.array(y)
    sol, *_ = np.linalg.lstsq(A, y, rcond=None)
    if np.sqrt(np.mean((y - A @ sol) ** 2)) > 1.0:
        return None
    return sol[:3]


def detect_stops(wls_by_tow):
    """{tow: True/False} - standing still for >= STOP_SECONDS consecutive seconds."""
    tows = sorted(wls_by_tow)
    slow = []
    for t in tows:
        v = doppler_velocity(wls_by_tow[t])
        if v is None:
            slow.append(False)
            continue
        lat, lon, _ = ecef_to_geodetic(wls_by_tow[t]["xyz"])
        e, n, _ = enu_matrix(lat, lon) @ v
        slow.append(np.hypot(e, n) < STOP_SPEED)
    still = [False] * len(tows)
    start = None
    for k, val in enumerate(slow + [False]):
        if val and start is None:
            start = k
        elif not val and start is not None:
            if k - start >= STOP_SECONDS:
                still[start:k] = [True] * (k - start)
            start = None
    return dict(zip(tows, still))


class ZuptEKF(DopplerEKF):
    def zero_velocity_update(self):
        H = np.zeros((3, N_STATE))
        H[:, 3:6] = np.eye(3)
        Rm = np.eye(3) * ZUPT_SIGMA ** 2
        nu = -self.x[3:6]
        S = H @ self.P @ H.T + Rm
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ nu
        I_KH = np.eye(N_STATE) - K @ H
        self.P = I_KH @ self.P @ I_KH.T + K @ Rm @ K.T
