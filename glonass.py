"""
glonass.py - GLONASS broadcast orbit, clock and frequency (Stage 7, replication of the group's GLONASS test)
==========================================================================================================
GLONASS is different from GPS / Galileo / BeiDou in three ways:

1. ORBIT: the broadcast message does not give Kepler elements. It gives the satellite
   STATE at time toe in the PZ-90 Earth-fixed frame: position (km), velocity (km/s) and
   lunar-solar acceleration (km/s^2). The user INTEGRATES the equation of motion from toe
   to the wanted time (GLONASS ICD, Appendix A.3.1.2):

       r'' = -mu/r^3 r  +  J2 term  +  Earth-rotation terms  +  lunar-solar acceleration

   We use 4th-order Runge-Kutta with 60-s steps, the same as RTKLIB (glorbit in ephemeris.c).
   Validity: |t - toe| <= 15 min (the ephemeris is updated every 30 min).

2. CLOCK: dts = -tauN + gammaN (t - toe). RINEX stores -tauN directly as "clock bias".
   The relativity correction is already inside the broadcast clock, and there is no TGD.

3. FREQUENCY (FDMA): every satellite transmits on its own frequency
       f1 = 1602 MHz + k * 0.5625 MHz,   k = -7 ... +6 (channel number in the message)
   The receiver's hardware delay depends on frequency, so each GLONASS satellite has a
   slightly different bias (inter-frequency bias, IFB). One receiver clock for all of
   GLONASS cannot absorb that. This is the expected reason why GLONASS did not help.

Time: RINEX 3 GLONASS navigation epochs are in UTC. GPS time = UTC + 18 s.
"""

import math
from datetime import datetime, timedelta

import numpy as np

from gnss_constants import C, LEAP_SECONDS
from gnss_time import gps_week_tow, wrap_week

MU_GLO = 3.9860044e14          # m^3/s^2   (PZ-90)
J2_GLO = 1.0826257e-3
RE_GLO = 6378136.0             # m
OMGE_GLO = 7.292115e-5         # rad/s
TSTEP = 60.0                   # s, integration step
MAX_DTOE = 1800.0              # s
F1_BASE, F1_STEP = 1602.0e6, 0.5625e6


def rnx_float(text):
    return float(text.replace("D", "E").replace("d", "e")) if text.strip() else 0.0


def read_glonass_nav(path):
    """Return {sat: [ephemeris dict, ...]} for every GLONASS record (4 lines each)."""
    with open(path) as f:
        lines = f.read().splitlines()
    i = next(k for k, line in enumerate(lines) if "END OF HEADER" in line) + 1
    out = {}
    while i < len(lines):
        line = lines[i]
        if not line.startswith("R"):
            i += 1
            continue
        sat = line[0:3].replace(" ", "0")
        y, mo, d, h, mi, s = (int(line[4:8]), int(line[9:11]), int(line[12:14]),
                              int(line[15:17]), int(line[18:20]), int(line[21:23]))
        epoch_utc = datetime(y, mo, d, h, mi, s)
        vals = [rnx_float(line[23 + 19 * k:42 + 19 * k]) for k in range(3)]
        for k in range(1, 4):
            body = lines[i + k]
            vals += [rnx_float(body[4 + 19 * j:23 + 19 * j]) for j in range(4)]
        # vals: 0 -tauN, 1 gammaN, 2 tk | 3 X, 4 Xdot, 5 Xacc, 6 health | 7 Y, 8 Ydot, 9 Yacc, 10 k
        #       | 11 Z, 12 Zdot, 13 Zacc, 14 age
        _, toe = gps_week_tow(epoch_utc + timedelta(seconds=LEAP_SECONDS))
        out.setdefault(sat, []).append({
            "sat": sat, "toe": toe, "clk_bias": vals[0], "gamma": vals[1],
            "pos": np.array([vals[3], vals[7], vals[11]]) * 1e3,
            "vel": np.array([vals[4], vals[8], vals[12]]) * 1e3,
            "acc": np.array([vals[5], vals[9], vals[13]]) * 1e3,
            "health": int(vals[6]), "k": int(vals[10])})
        i += 4
    return out


def select_glonass(gephs, sat, tow):
    best = None
    for e in gephs.get(sat, []):
        dt = abs(wrap_week(tow - e["toe"]))
        if e["health"] == 0 and dt <= MAX_DTOE and (best is None or dt < best[0]):
            best = (dt, e)
    return None if best is None else best[1]


def _deriv(x, acc):
    """Time derivative of the state [r, v] (GLONASS ICD A.3.1.2, as RTKLIB deq)."""
    r2 = x[0] ** 2 + x[1] ** 2 + x[2] ** 2
    r3 = r2 * math.sqrt(r2)
    omg2 = OMGE_GLO ** 2
    a = 1.5 * J2_GLO * MU_GLO * RE_GLO ** 2 / r2 / r3
    b = 5.0 * x[2] ** 2 / r2
    c = -MU_GLO / r3 - a * (1.0 - b)
    return np.array([x[3], x[4], x[5],
                     (c + omg2) * x[0] + 2.0 * OMGE_GLO * x[4] + acc[0],
                     (c + omg2) * x[1] - 2.0 * OMGE_GLO * x[3] + acc[1],
                     (c - 2.0 * a) * x[2] + acc[2]])


def _rk4(t, x, acc):
    k1 = _deriv(x, acc)
    k2 = _deriv(x + k1 * t / 2, acc)
    k3 = _deriv(x + k2 * t / 2, acc)
    k4 = _deriv(x + k3 * t, acc)
    return x + (k1 + 2 * k2 + 2 * k3 + k4) * t / 6


def glonass_state(geph, t):
    """Satellite position, velocity (ECEF m, m/s) and clock (s) at GPS time-of-week t."""
    dt = wrap_week(t - geph["toe"])
    x = np.r_[geph["pos"], geph["vel"]]
    step = -TSTEP if dt < 0 else TSTEP
    while abs(dt) > 1e-9:
        h = step if abs(dt) > TSTEP else dt
        x = _rk4(h, x, geph["acc"])
        dt -= h
    dts = geph["clk_bias"] + geph["gamma"] * wrap_week(t - geph["toe"])
    return x[0:3], x[3:6], dts


def prepare_glonass(epoch_rows, gephs, t_rx, code="C1C"):
    """Same output format as spp.prepare_satellites, for the GLONASS rows of one epoch."""
    sats, rejected = [], []
    for _, r in epoch_rows.iterrows():
        sat = r["sat"]
        if sat[0] != "R":
            continue
        P = r.get(code)
        if P is None or not np.isfinite(P) or not (19.0e6 <= P <= 43.0e6):
            continue
        geph = select_glonass(gephs, sat, t_rx)
        if geph is None:
            rejected.append((sat, "no usable ephemeris"))
            continue
        t_tx = t_rx - P / C
        for _ in range(2):                                  # transmit time, same as other systems
            _, _, dts = glonass_state(geph, t_tx)
            t_tx = t_rx - P / C - dts
        pos, vel, dts = glonass_state(geph, t_tx)
        freq = F1_BASE + geph["k"] * F1_STEP
        sats.append({"sat": sat, "group": "R", "P": P, "pos_tx": pos, "clk_m": dts * C,
                     "cn0": r.get("S" + code[1:]), "t_rx": t_rx, "t_tx": t_tx, "freq": freq,
                     "vel_tx": vel, "ura": 5.0, "doppler": r.get("D" + code[1:])})
    return sats, rejected
