"""
ekf.py - Extended Kalman filter (EKF) with pseudorange AND Doppler (lecture Ch. 11)

Why: least squares solves every second from scratch and forgets the past. The EKF
carries the state from one second to the next, PREDICTS where we should be, and then
CORRECTS that prediction with the new measurements.

State (11 unknowns)
    x = [ r (3, ECEF m),  v (3, ECEF m/s),  b (m),  d (m/s),  dJ, dE, dC (m) ]
      r, v      receiver position and velocity
      b         receiver clock bias x c (GPS time)
      d         receiver clock DRIFT x c (about 110 m/s for this receiver, Stage 4)
      dJ, dE, dC inter-system biases of QZSS, Galileo, BeiDou relative to GPS

Prediction (constant-velocity model, time step dt = 1 s)
    r <- r + v dt        v <- v        b <- b + d dt        d, dJ, dE, dC unchanged
    P <- F P F^T + Q     Q: random accelerations (walking) and clock noise

Measurements
    pseudorange:  P + c*dts - I - T = |R(theta) r_sat - r| + b + d_sys          (as in WLS)
    Doppler:      -lambda*D + c*dts_dot = e . (v_sat - v) + d                     (range RATE)
       e = unit line of sight (receiver -> satellite). Doppler measures how fast the
       distance changes, so it observes the receiver VELOCITY directly, with about
       0.05-0.3 m/s noise instead of metres. Sign: RINEX D > 0 when approaching (Stage 2).

Update
    S = H P H^T + R,  K = P H^T S^-1,  x <- x + K (z - h(x)),  P <- (I - K H) P
    Innovation gate: a measurement whose innovation is larger than 4 sqrt(S_ii) is not used.
"""

import math

import numpy as np

from atmosphere import klobuchar, saastamoinen
from coords import azimuth_elevation, ecef_to_geodetic, enu_matrix
from gnss_constants import C, FREQ
from sat_orbit import SYS_CONST, sat_position
from spp import OMEGA_E, sagnac_rotate, sigma_for
from gnss_time import wrap_week

ISB_INDEX = {"J": 8, "E": 9, "C": 10}
N_STATE = 11


def sat_velocity_and_clock_rate(s):
    """Satellite ECEF velocity (m/s) by central difference of the broadcast orbit, and the
    satellite clock drift x c (m/s): af1 + 2 af2 (t - toc) + derivative of the relativity term."""
    eph, t = s["eph"], s["t_tx"]
    p1, _ = sat_position(eph, t - 0.5)
    p2, E = sat_position(eph, t + 0.5)
    vel = p2 - p1
    mu, _ = SYS_CONST[eph["sat"][0]]
    A = eph["sqrtA"] ** 2
    n = math.sqrt(mu / A ** 3) + eph["delta_n"]
    E_dot = n / (1 - eph["e"] * math.cos(E))
    rel_dot = -2.0 * math.sqrt(mu) / C ** 2 * eph["e"] * eph["sqrtA"] * math.cos(E) * E_dot
    clk_dot = eph["af1"] + 2 * eph["af2"] * wrap_week(t - eph["toc"]) + rel_dot
    return vel, clk_dot * C


class DopplerEKF:
    def __init__(self, iono, var_factor=2.84, q_h=1.0, q_v=0.1, gate=4.0, mask_deg=10.0,
                 use_doppler=True):
        self.iono, self.var_factor, self.gate, self.mask = iono, var_factor, gate, mask_deg
        self.q_h, self.q_v = q_h, q_v            # acceleration noise (m^2/s^3), horizontal / vertical
        self.use_doppler = use_doppler
        self.x, self.P, self.t = None, None, None

    # ---------------- initialisation from a least-squares solution ----------------
    def initialise(self, wls, t):
        x = np.zeros(N_STATE)
        x[0:3] = wls["xyz"]
        x[6] = wls["clocks"].get("G", 0.0)
        for g, k in ISB_INDEX.items():
            if g in wls["clocks"] and "G" in wls["clocks"]:
                x[k] = wls["clocks"][g] - wls["clocks"]["G"]
        x[7] = 110.0                                   # clock drift: rough start (Stage 4: ~109 m/s)
        self.x = x
        self.P = np.diag([10.0 ** 2] * 3 + [2.0 ** 2] * 3 + [10.0 ** 2, 50.0 ** 2] + [10.0 ** 2] * 3)
        self.t = t

    # ---------------- prediction ----------------
    def predict(self, t):
        dt = t - self.t
        F = np.eye(N_STATE)
        F[0:3, 3:6] = np.eye(3) * dt
        F[6, 7] = dt
        lat, lon, _ = ecef_to_geodetic(self.x[0:3])
        R = enu_matrix(lat, lon)
        q_acc = R.T @ np.diag([self.q_h, self.q_h, self.q_v]) @ R     # ENU noise -> ECEF
        Q = np.zeros((N_STATE, N_STATE))
        Q[0:3, 0:3] = q_acc * dt ** 3 / 3
        Q[0:3, 3:6] = Q[3:6, 0:3] = q_acc * dt ** 2 / 2
        Q[3:6, 3:6] = q_acc * dt
        Q[6, 6], Q[7, 7] = 1.0 * dt, 1.0 * dt          # clock bias and drift noise (m^2/s, m^2/s^3)
        Q[8:, 8:] = np.eye(3) * 1e-4 * dt              # inter-system biases: almost constant
        self.x = F @ self.x
        self.P = F @ self.P @ F.T + Q
        self.t = t

    # ---------------- measurement update ----------------
    def update(self, sats):
        r, v = self.x[0:3], self.x[3:6]
        lat, lon, h = ecef_to_geodetic(r)
        rows, z, hx, var, kinds = [], [], [], [], []
        for s in sats:
            rho0 = np.linalg.norm(s["pos_tx"] - r)
            sat_rx = sagnac_rotate(s["pos_tx"], rho0 / C)
            vec = sat_rx - r
            rho = np.linalg.norm(vec)
            e = vec / rho
            az, el = azimuth_elevation(r, sat_rx, lat, lon)
            if el < self.mask:
                continue
            s["el"], s["az"] = el, az
            I = klobuchar(lat, lon, az, el, s["t_rx"], self.iono[0], self.iono[1], FREQ[s["sat"][0]])
            T = saastamoinen(lat, h, el)
            isb = self.x[ISB_INDEX[s["group"]]] if s["group"] in ISB_INDEX else 0.0
            # pseudorange row
            Hrow = np.zeros(N_STATE)
            Hrow[0:3], Hrow[6] = -e, 1.0
            if s["group"] in ISB_INDEX:
                Hrow[ISB_INDEX[s["group"]]] = 1.0
            rows.append(Hrow)
            z.append(s["P"] + s["clk_m"] - I - T)
            hx.append(rho + self.x[6] + isb)
            var.append(self.var_factor * sigma_for(s, "cn0") ** 2)
            kinds.append(("P", s["sat"]))
            # Doppler row
            if self.use_doppler and s.get("doppler") is not None and np.isfinite(s["doppler"]):
                v_sat, clk_rate = sat_velocity_and_clock_rate(s)
                v_sat = sagnac_rotate(v_sat, rho0 / C)
                lam = C / FREQ[s["sat"][0]]
                Hd = np.zeros(N_STATE)
                Hd[3:6], Hd[7] = -e, 1.0
                rows.append(Hd)
                z.append(-lam * s["doppler"] + clk_rate)
                hx.append(e @ (v_sat - v) + self.x[7])
                cn0 = s["cn0"] if s.get("cn0") and np.isfinite(s["cn0"]) else 30.0
                var.append(0.03 ** 2 + 30.0 * 10 ** (-cn0 / 10.0))
                kinds.append(("D", s["sat"]))
        if len(rows) < 4:
            return {"n_used": 0, "n_rejected": 0}
        H, z, hx, Rm = np.array(rows), np.array(z), np.array(hx), np.diag(var)
        nu = z - hx                                     # innovations
        S = H @ self.P @ H.T + Rm
        ok = np.abs(nu) <= self.gate * np.sqrt(np.diag(S))
        n_rej = int((~ok).sum())
        if ok.sum() < 4:
            return {"n_used": 0, "n_rejected": n_rej}
        H, nu, Rm = H[ok], nu[ok], Rm[np.ix_(ok, ok)]
        S = H @ self.P @ H.T + Rm
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ nu
        I_KH = np.eye(N_STATE) - K @ H
        self.P = I_KH @ self.P @ I_KH.T + K @ Rm @ K.T  # Joseph form: keeps P symmetric and positive
        return {"n_used": int(ok.sum()), "n_rejected": n_rej,
                "n_pr": sum(1 for k, o in zip(kinds, ok) if o and k[0] == "P")}
