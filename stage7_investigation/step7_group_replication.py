"""
Stage 7, step 7 - The group's experiments, replicated in OUR (RTKLIB-verified) pipeline
======================================================================================
Our teammates ran several experiments in their own code (gnss-spp-python) or in RTKLIB.
Here every one of them runs in our code, on the same file, judged the same way, so the
whole deck rests on one implementation.

Part A  The group's table with the group's settings
        (GPS + BeiDou, 15 deg mask, elevation weights, Klobuchar + Saastamoinen)
        gps_only, baseline, no_ionosphere, equal_weights, signal_mask, mask_raim, hatch,
        EKF pseudorange, EKF + Doppler, EKF + Doppler + ZUPT,
        plus the two tests they ran in RTKLIB: + GLONASS, ionosphere-free (G, J, E)
Part B  The same ideas on top of OUR best pipeline
        (4 systems, 10 deg mask, C/N0 weights, calibrated FDE, EKF + Doppler)
Part C  Warm-up: what limits the first minutes
Part D  Slide 18 recomputed: does the error follow PDOP or signal strength?

Judged against NAV-PVT where the receiver reports hAcc < 3 m (as the ladder, step 4).

Run:
    python3 step7_group_replication.py
Outputs: replication_results.csv, warmup.csv, signal_vs_pdop.txt
"""

import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, "..")
from coords import enu_matrix, geodetic_to_ecef
from dual_frequency import SIGNALS, noise_factor, prepare_satellites_if
from ekf import DopplerEKF
from ekf_zupt import ZuptEKF, detect_stops
from glonass import F1_BASE, F1_STEP, prepare_glonass, read_glonass_nav
from gnss_time import gps_week_tow
from hatch import hatch_smooth
from rinex_nav import read_iono_params, read_rinex_nav
from rinex_obs import read_rinex_obs
from spp import prepare_satellites, solve_epoch, solve_epoch_fde
from ubx_reader import read_reference

DATA = "../data/"
OBS = DATA + "rinex_file/zedf9p_campus_20261216_164440.obs"
NAV = DATA + "rinex_file/zedf9p_campus_20261216_164440.nav"
UBX = DATA + "zedf9p_campus_20261216_164440.ubx"
VAR_FACTOR = 2.84                 # calibrated for C/N0 weights (step 1)
REF_HACC_MAX = 3.0
ALL = ("G", "J", "E", "C")

# the group's own numbers (README of gnss-spp-python, and their RTKLIB runs), H95 / V95 m
GROUP = {"gps_only": (14.6, 24.8), "baseline": (9.9, 19.4), "no_ionosphere": (14.8, 33.7),
         "equal_weights": (11.1, 21.5), "signal_mask": (7.0, 14.1), "mask_raim": (7.1, 14.2),
         "hatch": (7.2, 14.3), "ekf_pr": (6.9, 11.9), "ekf_doppler": (4.6, 8.5), "ekf_zupt": (4.6, 8.5)}


def cn0_ok(s, limit=30.0):
    return s.get("cn0") is not None and np.isfinite(s["cn0"]) and s["cn0"] >= limit


class Runner:
    def __init__(self, pvt_idx, n_epochs):
        self.pvt_idx, self.n_epochs = pvt_idx, n_epochs

    def evaluate(self, positions):
        dH, dU = [], []
        for t_rx, xyz in positions:
            k = round(t_rx)
            if k in self.pvt_idx.index:
                p = self.pvt_idx.loc[k]
                if p["fix_type"] == 3 and p["h_acc"] < REF_HACC_MAX:
                    d = enu_matrix(p["lat"], p["lon"]) @ (xyz - geodetic_to_ecef(p["lat"], p["lon"], p["h"]))
                    dH.append(np.hypot(d[0], d[1]))
                    dU.append(abs(d[2]))
        dH, dU = np.array(dH), np.array(dU)
        return dict(solved_pct=100 * len(positions) / self.n_epochs, n_compared=len(dH),
                    h_median=np.median(dH), h95=np.percentile(dH, 95), v95=np.percentile(dU, 95))

    def wls(self, epochs, select, opts, fde=False, var_factor=VAR_FACTOR):
        """epochs: [(t_rx, sats)]. Returns (positions, {t_rx: result})."""
        positions, results, prev = [], {}, None
        for t_rx, sats in epochs:
            use = [dict(s) for s in sats if select(s)]
            r = (solve_epoch_fde(use, x0=prev, var_factor=var_factor, **opts) if fde
                 else solve_epoch(use, x0=prev, **opts))
            if r is None or not r["converged"]:
                prev = None
                continue
            prev = r
            positions.append((t_rx, r["xyz"]))
            results[t_rx] = r
        return positions, results

    def ekf(self, epochs, select, init_opts, use_doppler=True, mask_deg=10.0, stops=None,
            var_factor=VAR_FACTOR):
        cls = ZuptEKF if stops is not None else DopplerEKF
        f = cls(init_opts["iono"], var_factor=var_factor, use_doppler=use_doppler, mask_deg=mask_deg)
        positions, prev, idle, n_zupt = [], None, 0, 0
        for t_rx, sats in epochs:
            use = [dict(s) for s in sats if select(s)]
            if f.x is None:
                w = solve_epoch_fde(use, x0=prev, var_factor=var_factor, **init_opts)
                prev = w if w is not None and w["converged"] else None
                if prev is not None and prev["test_passed_final"] and prev["n_sat"] >= 8:
                    f.initialise(prev, t_rx)
                    positions.append((t_rx, f.x[0:3].copy()))
                continue
            f.predict(t_rx)
            info = f.update(use)
            if stops is not None and stops.get(t_rx, False):
                f.zero_velocity_update()
                n_zupt += 1
            idle = idle + 1 if info["n_used"] == 0 else 0
            if idle >= 5:
                f.x, idle, prev = None, 0, None
                continue
            positions.append((t_rx, f.x[0:3].copy()))
        return positions, n_zupt


def main():
    t_start = time.time()
    obs, _ = read_rinex_obs(OBS, keep_lli=True)
    ephs = read_rinex_nav(NAV, systems=ALL)
    gephs = read_glonass_nav(NAV)
    klob = read_iono_params(NAV)
    pvt, _ = read_reference(UBX)
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")
    glo_freq = {sat: F1_BASE + e[0]["k"] * F1_STEP for sat, e in gephs.items()}
    smoothed, hatch_stats = hatch_smooth(obs, glo_freq)
    print(f"Hatch filter: {hatch_stats['pct_smoothed']:.0f} % of ranges smoothed, "
          f"median unbroken run {hatch_stats['median_run_s']:.0f} s, mean N {hatch_stats['mean_N']:.1f}")

    # ---- prepare every epoch once, in four versions ----
    ep_l1, ep_glo, ep_if, ep_hatch = [], [], [], []
    by_time_s = dict(tuple(smoothed.groupby("time_gps")))
    for t_epoch, ep in obs.groupby("time_gps"):
        _, t_rx = gps_week_tow(t_epoch)
        s, _ = prepare_satellites(ep, ephs, t_rx)
        g, _ = prepare_glonass(ep, gephs, t_rx)
        ep_l1.append((t_rx, s))
        ep_glo.append((t_rx, s + g))
        ep_if.append((t_rx, prepare_satellites_if(ep, ephs, t_rx)))
        hs, _ = prepare_satellites(by_time_s[t_epoch], ephs, t_rx)
        ep_hatch.append((t_rx, hs))
    run = Runner(pvt_idx, len(ep_l1))
    print(f"Prepared {len(ep_l1)} epochs in {time.time() - t_start:.0f} s\n")

    sysf = lambda systems: (lambda s: s["sat"][0] in systems)
    sysmask = lambda systems: (lambda s: s["sat"][0] in systems and cn0_ok(s))
    GC, GJE = ("G", "C"), ("G", "J", "E")
    rows = []

    def add(part, name, positions, note="", group_key=None, extra=None):
        m = run.evaluate(positions)
        m.update(part=part, name=name, note=note)
        if group_key:
            m["group_h95"], m["group_v95"] = GROUP[group_key]
        if extra:
            m.update(extra)
        rows.append(m)
        g = f"   group: {m['group_h95']:.1f} / {m['group_v95']:.1f}" if group_key else ""
        print(f"{part} {name:44s} solved {m['solved_pct']:5.1f} %  H med {m['h_median']:5.2f}  "
              f"H95 {m['h95']:5.2f}  V95 {m['v95']:6.2f}{g}")

    # =================== Part A: the group's settings ===================
    print("Part A - the group's experiments with the group's settings (GPS + BeiDou, 15 deg, elevation weights)")
    gopt = dict(iono=klob, tropo=True, mask_deg=15, weighting="elevation")
    pos, _ = run.wls(ep_l1, sysf(("G",)), gopt); add("A", "1 GPS only", pos, group_key="gps_only")
    pos, base_res = run.wls(ep_l1, sysf(GC), gopt); add("A", "2 GPS + BeiDou (baseline)", pos, group_key="baseline")
    pos, _ = run.wls(ep_l1, sysf(GC), dict(gopt, iono=None)); add("A", "3 baseline without Klobuchar", pos, group_key="no_ionosphere")
    pos, _ = run.wls(ep_l1, sysf(GC), dict(gopt, weighting="none")); add("A", "4 equal weights (OLS)", pos, group_key="equal_weights")
    pos, mask_res = run.wls(ep_l1, sysmask(GC), gopt); add("A", "7 C/N0 mask 30 dB-Hz", pos, group_key="signal_mask")
    # RAIM needs a variance factor that fits THESE weights: calibrate it as in step 1
    vf_elev = float(np.median([r["wssr"] / r["dof"] for r in mask_res.values() if r["dof"] > 0]))
    print(f"   variance factor for elevation weights (median WSSR/dof): {vf_elev:.1f}")
    pos, _ = run.wls(ep_l1, sysmask(GC), gopt, fde=True, var_factor=vf_elev)
    add("A", "8 C/N0 mask + RAIM", pos, group_key="mask_raim", note=f"var factor {vf_elev:.1f}")
    pos, _ = run.wls(ep_hatch, sysmask(GC), gopt, fde=True, var_factor=vf_elev)
    add("A", "9 + Hatch filter", pos, group_key="hatch")
    ekf_init = dict(gopt, weighting="cn0")
    pos, _ = run.ekf(ep_l1, sysmask(GC), ekf_init, use_doppler=False, mask_deg=15)
    add("A", "10 EKF, pseudorange", pos, group_key="ekf_pr", note="our EKF uses C/N0 weights")
    pos, _ = run.ekf(ep_l1, sysmask(GC), ekf_init, use_doppler=True, mask_deg=15)
    add("A", "11 EKF + Doppler", pos, group_key="ekf_doppler")
    stops_gc = detect_stops(mask_res)
    pos, nz = run.ekf(ep_l1, sysmask(GC), ekf_init, use_doppler=True, mask_deg=15, stops=stops_gc)
    add("A", "12 EKF + Doppler + ZUPT", pos, group_key="ekf_zupt", extra={"n_zupt": nz})
    print(f"   ZUPT applied in {nz} epochs ({sum(stops_gc.values())} still epochs detected)")
    pos, _ = run.wls(ep_glo, sysf(("G", "C", "R")), gopt); add("A", "5 baseline + GLONASS", pos, note="group: RTKLIB only")
    pos, _ = run.wls(ep_l1, sysf(GJE), gopt); add("A", "6a GPS + QZSS + Galileo, L1", pos)
    pos, _ = run.wls(ep_if, sysf(GJE), dict(gopt, iono=None)); add("A", "6b same, ionosphere-free", pos, note="group: RTKLIB only")

    # =================== Part B: on top of our best pipeline ===================
    print("\nPart B - the same ideas on top of our pipeline (4 systems, 10 deg, C/N0 weights)")
    atm = dict(iono=klob, tropo=True, mask_deg=10)
    our = dict(atm, weighting="cn0")
    pos, _ = run.wls(ep_l1, sysf(ALL), dict(atm, weighting="elevation")); add("B", "step 4: elevation weights", pos)
    pos, _ = run.wls(ep_l1, sysf(ALL), dict(atm, weighting="none")); add("B", "step 4 with equal weights (OLS)", pos)
    pos, _ = run.wls(ep_l1, sysf(ALL), our); add("B", "step 5: C/N0 weights", pos)
    pos, our_res = run.wls(ep_l1, sysf(ALL), our, fde=True); add("B", "step 6: + RAIM", pos)
    pos, _ = run.wls(ep_glo, sysf(ALL + ("R",)), our, fde=True); add("B", "step 6 + GLONASS (5 systems)", pos)
    pos, _ = run.wls(ep_l1, sysf(GJE), our, fde=True); add("B", "step 6, G + J + E only, L1", pos)
    k_if = noise_factor(1575.42e6, 1227.60e6) ** 2
    pos, _ = run.wls(ep_if, sysf(GJE), dict(our, iono=None), fde=True, var_factor=VAR_FACTOR * k_if)
    add("B", "step 6, G + J + E, ionosphere-free", pos, note=f"var factor x {k_if:.1f}")
    pos, _ = run.wls(ep_hatch, sysf(ALL), our, fde=True); add("B", "step 6 + Hatch filter", pos)
    pos, _ = run.ekf(ep_l1, sysf(ALL), our, use_doppler=True); add("B", "step 8: EKF + Doppler", pos)
    stops = detect_stops(our_res)
    pos, nz = run.ekf(ep_l1, sysf(ALL), our, use_doppler=True, stops=stops)
    add("B", "step 8 + ZUPT", pos, extra={"n_zupt": nz})
    best_sel = lambda s: s["sat"][0] in ALL and cn0_ok(s)
    pos, _ = run.ekf(ep_l1, best_sel, our, use_doppler=True); add("B", "best: step 8 + 30 dB-Hz mask", pos)
    pos, nz = run.ekf(ep_l1, best_sel, our, use_doppler=True, stops=stops)
    add("B", "best + ZUPT", pos, extra={"n_zupt": nz})
    pos, _ = run.ekf(ep_hatch, best_sel, our, use_doppler=True); add("B", "best + Hatch filter", pos)
    print(f"   ZUPT: {sum(stops.values())} still epochs detected")

    pd.DataFrame(rows).to_csv("replication_results.csv", index=False)

    # =================== Part C: warm-up ===================
    print("\nPart C - warm-up: tracked satellites vs satellites with a usable orbit")
    t0 = ep_l1[0][0]
    tracked = obs[obs["sys"].isin(ALL)].groupby("time_gps")["sat"].nunique().to_numpy()
    warm = pd.DataFrame({"t_s": [t - t0 for t, _ in ep_l1], "tracked": tracked,
                         "usable": [len(s) for _, s in ep_l1]})
    warm["has_fix"] = [t in our_res for t, _ in ep_l1]
    for m in (0, 1, 2, 3, 4, 5, 8):
        w = warm[(warm.t_s >= 60 * m) & (warm.t_s < 60 * m + 60)]
        print(f"   minute {m}: tracked {w.tracked.mean():4.1f}, usable orbit {w.usable.mean():4.1f}, "
              f"position solved {100 * w.has_fix.mean():5.1f} %")
    first_fix = warm[warm.has_fix].t_s.min()
    full = warm[warm.usable >= 0.9 * warm.tracked].t_s.min()
    print(f"   first position after {first_fix:.0f} s; 90 % of tracked satellites usable after {full:.0f} s")
    warm.to_csv("warmup.csv", index=False)

    # =================== Part D: slide 18 ===================
    print("\nPart D - slide 18: does the error follow PDOP or signal strength? (step 4 = elevation weights)")
    _, st4 = run.wls(ep_l1, sysf(ALL), dict(atm, weighting="elevation"))
    recs, res_rows = [], []
    for t_rx, r in st4.items():
        k = round(t_rx)
        for s in r["sats"]:
            if s.get("cn0") is not None and np.isfinite(s["cn0"]):
                res_rows.append((s["cn0"], abs(s["resid"])))
        if k in pvt_idx.index and pvt_idx.loc[k, "fix_type"] == 3 and pvt_idx.loc[k, "h_acc"] < REF_HACC_MAX:
            p = pvt_idx.loc[k]
            d = enu_matrix(p["lat"], p["lon"]) @ (r["xyz"] - geodetic_to_ecef(p["lat"], p["lon"], p["h"]))
            recs.append((np.hypot(d[0], d[1]), r["pdop"], np.mean([s["cn0"] for s in r["sats"] if s.get("cn0")])))
    recs, res = np.array(recs), np.array(res_rows)
    r_pdop = np.corrcoef(recs[:, 0], recs[:, 1])[0, 1]
    r_cn0 = np.corrcoef(recs[:, 0], recs[:, 2])[0, 1]
    lines = [f"epochs compared: {len(recs)}",
             f"correlation of horizontal difference with PDOP:      r = {r_pdop:+.2f}",
             f"correlation of horizontal difference with mean C/N0: r = {r_cn0:+.2f}",
             "95 % of |residual| per C/N0 bin (all satellites, all epochs):"]
    for lo, hi in [(15, 25), (25, 30), (30, 35), (35, 40), (40, 45), (45, 60)]:
        sel = (res[:, 0] >= lo) & (res[:, 0] < hi)
        if sel.sum() > 20:
            lines.append(f"   {lo}-{hi} dB-Hz: {np.percentile(res[sel, 1], 95):5.1f} m  ({sel.sum()} residuals)")
    print("\n".join("   " + x for x in lines))
    with open("signal_vs_pdop.txt", "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\nWrote replication_results.csv, warmup.csv, signal_vs_pdop.txt  ({time.time() - t_start:.0f} s)")


if __name__ == "__main__":
    main()
