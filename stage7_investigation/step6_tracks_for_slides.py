"""
Stage 7, step 6 - Per-epoch tracks of the main solutions, for the presentation figures
=====================================================================================
Saves one table with, per epoch and solution: local ENU position, difference to NAV-PVT,
satellites used; plus the receiver clock and inter-system biases from least squares.

  WLS + FDE        ladder step 6
  EKF, PR only     ladder step 7
  EKF + Doppler    ladder step 8
  Best model       ladder step 8 + 30 dB-Hz mask (side test S7)

Run:
    python3 step6_tracks_for_slides.py
Outputs: tracks_for_slides.csv, clocks_for_slides.csv
"""

import sys
from datetime import timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, "..")
from coords import enu_matrix, geodetic_to_ecef
from ekf import DopplerEKF
from gnss_constants import LEAP_SECONDS
from gnss_time import gps_week_tow
from rinex_nav import read_iono_params, read_rinex_nav
from rinex_obs import read_rinex_obs
from spp import prepare_satellites, solve_epoch_fde
from ubx_reader import read_reference

DATA = "../data/"
OBS = DATA + "rinex_file/zedf9p_campus_20261216_164440.obs"
NAV = DATA + "rinex_file/zedf9p_campus_20261216_164440.nav"
UBX = DATA + "zedf9p_campus_20261216_164440.ubx"
GPS_TO_BEIJING = timedelta(hours=8) - timedelta(seconds=LEAP_SECONDS)
ALL = ("G", "J", "E", "C")
VAR_FACTOR = 2.84


def cn0_mask(sats):
    return [s for s in sats if s.get("cn0") is not None and s["cn0"] >= 30]


def main():
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=ALL)
    klob = read_iono_params(NAV)
    opts = dict(iono=klob, tropo=True, mask_deg=10, weighting="cn0")
    pvt, _ = read_reference(UBX)
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")
    first = pvt[(pvt["fix_type"] == 3) & (pvt["h_acc"] < 5)].iloc[0]
    origin = geodetic_to_ecef(first["lat"], first["lon"], first["h"])
    R0 = enu_matrix(first["lat"], first["lon"])

    epochs = []
    for t_epoch, ep in obs[obs["sys"].isin(ALL)].groupby("time_gps"):
        _, t_rx = gps_week_tow(t_epoch)
        sats, _ = prepare_satellites(ep, ephs, t_rx)
        epochs.append((t_epoch, t_rx, sats))

    rows, clocks, wls_by_tow = [], [], {}
    prev = None
    for t_epoch, t_rx, sats in epochs:
        r = solve_epoch_fde([dict(s) for s in sats], x0=prev, var_factor=VAR_FACTOR, **opts)
        prev = r if r is not None and r["converged"] else None
        if prev is None:
            continue
        wls_by_tow[t_rx] = prev
        rows.append(("WLS + FDE", t_epoch, t_rx, prev["xyz"], prev["n_sat"]))
        c = prev["clocks"]
        clocks.append({"time_gps": t_epoch, "b_G": c.get("G"), "isb_J": c.get("J", np.nan) - c["G"] if "G" in c else np.nan,
                       "isb_E": c.get("E", np.nan) - c["G"] if "G" in c else np.nan,
                       "isb_C": c.get("C", np.nan) - c["G"] if "G" in c else np.nan})

    for name, use_dop, mask in [("EKF, PR only", False, False), ("EKF + Doppler", True, False), ("Best model", True, True)]:
        f, idle = DopplerEKF(klob, var_factor=VAR_FACTOR, use_doppler=use_dop), 0
        for t_epoch, t_rx, sats in epochs:
            use = cn0_mask([dict(s) for s in sats]) if mask else [dict(s) for s in sats]
            if f.x is None:
                w = wls_by_tow.get(t_rx)
                if w is not None and w["test_passed_final"] and w["n_sat"] >= 8:
                    f.initialise(w, t_rx)
                    rows.append((name, t_epoch, t_rx, f.x[0:3].copy(), len(use)))
                continue
            f.predict(t_rx)
            info = f.update(use)
            idle = idle + 1 if info["n_used"] == 0 else 0
            if idle >= 5:
                f.x, idle = None, 0
                continue
            rows.append((name, t_epoch, t_rx, f.x[0:3].copy(), info.get("n_pr", 0)))

    out = []
    for name, t_epoch, t_rx, xyz, n in rows:
        enu = R0 @ (xyz - origin)
        row = {"solution": name, "time_gps": t_epoch, "tow": t_rx, "E": enu[0], "N": enu[1], "U": enu[2], "n_sat": n}
        k = round(t_rx)
        if k in pvt_idx.index and pvt_idx.loc[k, "fix_type"] == 3:
            p = pvt_idx.loc[k]
            ref = geodetic_to_ecef(p["lat"], p["lon"], p["h"])
            d = enu_matrix(p["lat"], p["lon"]) @ (xyz - ref)
            re = R0 @ (ref - origin)
            row.update(dE=d[0], dN=d[1], dU=d[2], dH=float(np.hypot(d[0], d[1])), ref_hacc=p["h_acc"],
                       ref_E=re[0], ref_N=re[1], ref_U=re[2])
        out.append(row)
    df = pd.DataFrame(out)
    df["time_bj"] = df["time_gps"] + GPS_TO_BEIJING
    df.to_csv("tracks_for_slides.csv", index=False)
    cl = pd.DataFrame(clocks)
    cl["time_bj"] = cl["time_gps"] + GPS_TO_BEIJING
    cl.to_csv("clocks_for_slides.csv", index=False)
    for name in df["solution"].unique():
        g = df[(df["solution"] == name) & (df["ref_hacc"] < 3)]
        print(f"{name:14s} H median {g['dH'].median():.2f}  H95 {g['dH'].quantile(.95):.2f}  V95 {g['dU'].abs().quantile(.95):.2f}")
    print("Wrote tracks_for_slides.csv, clocks_for_slides.csv")


if __name__ == "__main__":
    main()
