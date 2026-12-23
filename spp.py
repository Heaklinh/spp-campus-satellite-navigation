"""
spp.py - single-epoch Single Point Positioning by iterative (weighted) least squares

Model per satellite (Stage 3A):
    P + c*dts - I - T  =  || R(theta) * r_sat - r_rcv ||  +  b_sys  +  v
      dts      : satellite clock polynomial + relativity - group delay   (sat_orbit.py)
      R(theta) : Earth rotation during signal travel (Sagnac)
      I        : ionosphere, Klobuchar          (optional, Stage 5)
      T        : troposphere, Saastamoinen      (optional, Stage 5)
      b_sys    : receiver clock, one per system (GPS, QZSS, Galileo, BeiDou)
Options (Stage 5): elevation mask and weighting.

With all options off, the results are identical to Stage 4.
"""

import math

import numpy as np

from atmosphere import klobuchar, saastamoinen
from coords import azimuth_elevation, ecef_to_geodetic, enu_matrix
from gnss_constants import C, FREQ, PRIMARY_CODE
from rinex_nav import select_ephemeris
from sat_orbit import BDS_GEO, OMEGA_E, transmit_time_and_state

PR_MIN, PR_MAX = 19.0e6, 43.0e6       # physically possible pseudorange (Stage 2 design rule 1)
CLOCK_GROUP = {"G": "G", "J": "J", "E": "E", "C": "C"}
# QZSS gets its OWN clock unknown, as in RTKLIB-EX (QZSDT in pntpos.c). QZSS time is aligned
# to GPS time, but receiver delays can differ per system. Found with the RTKLIB check in
# Stage 7: sharing the GPS clock made our results differ from RTKLIB by about 2 m. With our
# weights the estimated QZSS-GPS offset is small (-0.9 +- 2.4 m), so the choice matters little.


def sagnac_rotate(sat_xyz, travel_time):
    """Rotate the satellite position from the ECEF frame at transmit time into the
    ECEF frame at receive time: the Earth turned by theta = OMEGA_E * travel_time."""
    theta = OMEGA_E * travel_time
    c, s = math.cos(theta), math.sin(theta)
    x, y, z = sat_xyz
    return np.array([c * x + s * y, -s * x + c * y, z])


def prepare_satellites(epoch_rows, ephs, t_rx):
    """For each satellite: pseudorange, satellite position at transmit time, clock (m).
    Applies Stage 2 design rules 1 and 2. Returns (list of dicts, list of rejections)."""
    sats, rejected = [], []
    for _, r in epoch_rows.iterrows():
        sat = r["sat"]
        if sat[0] not in CLOCK_GROUP:
            continue                                   # GLONASS / SBAS not used
        code = PRIMARY_CODE[sat[0]]
        P = r.get(code)
        if P is None or not np.isfinite(P):
            continue
        if not (PR_MIN <= P <= PR_MAX):
            rejected.append((sat, "impossible pseudorange"))
            continue
        if sat in BDS_GEO:
            rejected.append((sat, "BeiDou GEO not supported"))
            continue
        tow_sys = t_rx - 14.0 if sat[0] == "C" else t_rx  # BeiDou ephemerides use BDT
        eph = select_ephemeris(ephs, sat, tow_sys)
        if eph is None:
            rejected.append((sat, "no usable ephemeris"))
            continue
        t_tx, pos, dts, _ = transmit_time_and_state(eph, t_rx, P)
        sats.append({"sat": sat, "group": CLOCK_GROUP[sat[0]], "P": P, "pos_tx": pos,
                     "clk_m": dts * C, "cn0": r.get("S" + code[1:]), "t_rx": t_rx,
                     "ura": eph["sv_accuracy"],
                     "eph": eph, "t_tx": t_tx,                       # for the Kalman filter
                     "doppler": r.get("D" + code[1:])})              # Doppler (Hz), RINEX sign
    return sats, rejected


def sigma_for(s, weighting):
    """Standard deviation (m) assumed for one pseudorange.
      'none'      : all equal
      'elevation' : sigma^2 = a^2 + (b / sin el)^2   (low satellites: longer path, more multipath)
      'cn0'       : sigma^2 = a^2 + b^2 * 10^(-C/N0 / 10)   (weak signals: noisier, Stage 2 evidence)
    Only the RATIOS between satellites change the solution, not the absolute scale."""
    if weighting == "elevation":
        return math.hypot(0.3, 0.3 / max(math.sin(math.radians(s["el"])), 0.1))
    if weighting == "cn0" and s.get("cn0") and np.isfinite(s["cn0"]):
        return math.sqrt(0.3 ** 2 + 1e4 * 10 ** (-s["cn0"] / 10.0))
    if weighting == "rtklib":
        return math.sqrt(rtklib_variance(s))
    return 1.0


# GPS URA table (m): RTKLIB stores the broadcast accuracy as an index into this table
URA_TABLE = [2.4, 3.4, 4.85, 6.85, 9.65, 13.65, 24.0, 48.0, 96.0, 192.0, 384.0, 768.0, 1536.0, 3072.0, 6144.0]


def sisa_quantised(v):
    """Galileo SISA (m) rounded the way RTKLIB stores it (index steps of 1, 2, 4, 16 cm)."""
    if v <= 0.49:
        return round(v / 0.01) * 0.01
    if v <= 0.98:
        return 0.5 + round((v - 0.5) / 0.02) * 0.02
    if v <= 1.96:
        return 1.0 + round((v - 1.0) / 0.04) * 0.04
    if v <= 6.0:
        return 2.0 + round((v - 2.0) / 0.16) * 0.16
    return 6144.0


def rtklib_variance(s):
    """Pseudorange variance as RTKLIB-EX pntpos.c computes it with default options.
    ONLY for the implementation check against RTKLIB (Stage 7 step 2), not our model.
      0.9^2 * (1 + 1/sin el)            varerr: eratio 300 x err 0.003 m, el >= 5 deg
      + 0.3^2                           code bias (ERR_CBIAS)
      + URA^2                           broadcast orbit/clock accuracy (rounded up to the table)
      + (0.5 * I)^2                     Klobuchar model error (ERR_BRDCI)
      + (0.3 / (sin el + 0.1))^2        Saastamoinen model error (ERR_SAAS)"""
    sin_el = math.sin(math.radians(max(s["el"], 5.0)))
    if s["sat"][0] == "E":
        ura = sisa_quantised(s.get("ura", 3.12))     # Galileo: SISA value, RTKLIB sisa_index steps
    else:
        ura = next((u for u in URA_TABLE if u >= s.get("ura", 2.4)), URA_TABLE[-1])
    return (0.81 * (1 + 1 / sin_el) + 0.09 + ura ** 2 + (0.5 * s.get("I", 0.0)) ** 2
            + (0.3 / (sin_el + 0.1)) ** 2)


def solve_epoch(sats, x0=None, max_iter=10, tol=1e-3, iono=None, tropo=False,
                mask_deg=None, weighting="none"):
    """Iterative least squares for one epoch.

    iono      : None, or (alpha, beta) Klobuchar coefficients -> apply ionosphere
    tropo     : True -> apply Saastamoinen troposphere
    mask_deg  : None, or elevation mask in degrees
    weighting : 'none', 'elevation' or 'cn0'
    x0        : optional previous result dict (warm start)

    Corrections, mask and weights need the satellite elevation, which needs a position.
    They are therefore only applied once the current estimate is near the Earth's
    surface (|height| < 50 km). Starting from the Earth's centre, the first iterations
    run without them; with a warm start they apply from the first iteration.
    """
    pos = np.zeros(3) if x0 is None else np.array(x0["xyz"], dtype=float)
    clocks = {} if x0 is None else dict(x0["clocks"])
    history = []
    near_surface = False
    for _ in range(max_iter):
        lat, lon, h = ecef_to_geodetic(pos) if np.linalg.norm(pos) > 1e6 else (0.0, 0.0, -6.4e6)
        near_surface = abs(h) < 50e3
        active, dy_list, rows = [], [], []
        for s in sats:
            rho0 = np.linalg.norm(s["pos_tx"] - pos)
            sat_rx = sagnac_rotate(s["pos_tx"], rho0 / C)
            vec = sat_rx - pos
            rho = np.linalg.norm(vec)
            s["sat_rx"], s["e"], s["rho"] = sat_rx, vec / rho, rho
            s["I"] = s["T"] = 0.0
            if near_surface:
                s["az"], s["el"] = azimuth_elevation(pos, sat_rx, lat, lon)
                if mask_deg is not None and s["el"] < mask_deg:
                    continue
                if iono is not None:
                    s["I"] = klobuchar(lat, lon, s["az"], s["el"], s["t_rx"], iono[0], iono[1],
                                       s.get("freq") or FREQ[s["sat"][0]])   # GLONASS: own frequency
                if tropo:
                    s["T"] = saastamoinen(lat, h, s["el"])
            active.append(s)
        groups = sorted({s["group"] for s in active}, key="GJECR".index)   # R = GLONASS (Stage 7 step 7)
        n, m = len(active), 3 + len(groups)
        if n < m:
            return None
        col = {g: 3 + k for k, g in enumerate(groups)}
        G = np.zeros((n, m))
        dy = np.zeros(n)
        w = np.ones(n)
        for i, s in enumerate(active):
            b = clocks.get(s["group"], clocks.get("G", 0.0))
            G[i, :3] = -s["e"]
            G[i, col[s["group"]]] = 1.0
            dy[i] = (s["P"] + s["clk_m"] - s["I"] - s["T"]) - (s["rho"] + b)
            if near_surface:
                w[i] = 1.0 / sigma_for(s, weighting)          # sqrt of weight = 1/sigma
        dx, *_ = np.linalg.lstsq(G * w[:, None], dy * w, rcond=None)   # weighted least squares
        pos = pos + dx[:3]
        for g in groups:
            clocks[g] = clocks.get(g, clocks.get("G", 0.0)) + dx[col[g]]
        history.append(float(np.linalg.norm(dx[:3])))
        if np.linalg.norm(dx) < tol and near_surface:
            break

    resid = dy - G @ dx                                         # post-fit residuals (unweighted, m)
    wssr = float(np.sum((w * resid) ** 2))                      # weighted sum of squared residuals
    lat, lon, h = ecef_to_geodetic(pos)
    Q = np.linalg.inv(G.T @ G)                                  # geometry only (unweighted) -> DOP
    R = enu_matrix(lat, lon)
    Q_enu = R @ Q[:3, :3] @ R.T
    for s, v in zip(active, resid):
        s["resid"] = float(v)
        s["az"], s["el"] = azimuth_elevation(pos, s["sat_rx"], lat, lon)
    clocks = {g: float(clocks[g]) for g in groups}
    return {
        "xyz": pos, "clocks": clocks, "b": clocks.get("G", float("nan")),
        "lat": lat, "lon": lon, "h": h,
        "n_sat": n, "n_unknowns": m, "iterations": len(history), "step_norms": history,
        "converged": history[-1] < tol,
        "sigma0": float(math.sqrt(resid @ resid / (n - m))) if n > m else float("nan"),
        "hdop": math.sqrt(Q_enu[0, 0] + Q_enu[1, 1]), "vdop": math.sqrt(Q_enu[2, 2]),
        "pdop": math.sqrt(np.trace(Q_enu)), "sats": active,
        "mean_iono": float(np.mean([s["I"] for s in active])),
        "mean_tropo": float(np.mean([s["T"] for s in active])),
        "wssr": wssr, "dof": n - m,
    }


# ---------------------------------------------------------------------------
# Stage 7: fault detection and exclusion (FDE)
# ---------------------------------------------------------------------------

def chi2_threshold(dof, z=3.09):
    """Upper chi-square quantile by the Wilson-Hilferty approximation (no SciPy needed).
    z = 3.09 is the standard-normal value for a false-alarm probability of 0.001."""
    k = float(dof)
    return k * (1.0 - 2.0 / (9.0 * k) + z * math.sqrt(2.0 / (9.0 * k))) ** 3


def solve_epoch_fde(sats, x0=None, max_exclude=3, z=3.09, var_factor=1.0, **opts):
    """Solve, test, and if the test fails remove the most likely faulty satellite.

    1. GLOBAL TEST: if the weights describe the noise correctly, the weighted sum of
       squared residuals (WSSR) follows a chi-square distribution with n - m degrees
       of freedom. WSSR above the 99.9 % quantile -> "something is inconsistent".
    2. EXCLUSION by LEAVE-ONE-OUT: solve again without each satellite in turn and keep
       the solution with the smallest WSSR. This finds the satellite whose removal makes
       the REST consistent. It does NOT simply drop the largest residual, because least
       squares smears one bad measurement over all residuals (Stage 4: G19 vs G07).
    3. Repeat (up to max_exclude) while the test still fails and redundancy remains.

    var_factor: the weights only give RELATIVE precision. If real errors are larger than
    the weighting model assumes (campus multipath), WSSR/dof is larger than 1 even when
    nothing is faulty, and the test fires all the time. var_factor = typical WSSR/dof in
    clean data scales the threshold (a calibrated a-priori variance factor).
    Returns the result dict with extra keys 'excluded' (list) and 'test_failed_first' (bool)."""
    res = solve_epoch(sats, x0=x0, **opts)
    if res is None:
        return None
    excluded, first_fail = [], False
    current = list(sats)
    limit = lambda dof: var_factor * chi2_threshold(dof, z)
    while res["dof"] >= 1 and res["wssr"] > limit(res["dof"]):
        first_fail = first_fail or not excluded
        if len(excluded) >= max_exclude or res["dof"] < 2:
            break                                      # keep at least 1 dof after removing one
        best = None
        for i, s in enumerate(current):
            trial = current[:i] + current[i + 1:]
            r = solve_epoch(trial, x0=res, **opts)
            if r is not None and r["converged"] and (best is None or r["wssr"] < best[1]["wssr"]):
                best = (i, r)
        if best is None:
            break
        excluded.append(current[best[0]]["sat"])
        current = current[:best[0]] + current[best[0] + 1:]
        res = best[1]
    res["excluded"] = excluded
    res["test_failed_first"] = first_fail
    res["test_passed_final"] = res["dof"] < 1 or res["wssr"] <= limit(res["dof"])
    return res
