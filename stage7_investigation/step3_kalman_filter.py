"""
Stage 7, step 3 - Kalman filter (EKF) vs least squares on our four-system data
=============================================================================
Compares three solutions on the same epochs:
  WLS + FDE       our final single-epoch solution (setting G + fault exclusion)
  EKF, PR only    Kalman filter with pseudoranges only
  EKF + Doppler   Kalman filter with pseudoranges and Doppler (ekf.py)

The filter starts from the first WLS solution that passes the fault test with >= 8
satellites. If it cannot update for 5 seconds, it restarts from WLS.

Metrics (same style as the group deck so the numbers can be compared):
  horizontal median / 95 %, vertical 95 %  vs NAV-PVT (receiver hAcc < 3 m, not truth)
  at the "high curve" 17:01-17:03
  45-s stop (17:02:16-17:02:58): std of E and U   (precision while standing still)
  track roughness: RMS of the horizontal acceleration from second differences (m/s^2),
                   a smooth walk should be well below 1 m/s^2

Run:
    python3 step3_kalman_filter.py
Outputs: kalman_results.csv, fig7_kalman_curve.png, fig7_kalman_time.png
"""

import sys
from datetime import timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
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
SYSTEMS = ("G", "J", "E", "C")
VAR_FACTOR = 2.84
CURVE = ("17:01:00", "17:03:00")
STOP = ("17:02:16", "17:02:58")
REF_HACC_MAX = 3.0


def main():
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=SYSTEMS)
    alpha, beta = read_iono_params(NAV)
    opts = dict(iono=(alpha, beta), tropo=True, mask_deg=10, weighting="cn0")
    pvt, _ = read_reference(UBX)
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")
    first = pvt[(pvt["fix_type"] == 3) & (pvt["h_acc"] < 5)].iloc[0]
    origin = geodetic_to_ecef(first["lat"], first["lon"], first["h"])
    R0 = enu_matrix(first["lat"], first["lon"])

    # epochs: satellites + the WLS solution (used for comparison and to start the filter)
    epochs, prev = [], None
    for t_epoch, ep in obs[obs["sys"].isin(SYSTEMS)].groupby("time_gps"):
        _, t_rx = gps_week_tow(t_epoch)
        sats, _ = prepare_satellites(ep, ephs, t_rx)
        wls = solve_epoch_fde([dict(s) for s in sats], x0=prev, var_factor=VAR_FACTOR, **opts)
        wls = wls if wls is not None and wls["converged"] else None
        prev = wls
        epochs.append((t_epoch, t_rx, sats, wls))

    rows = []
    for t_epoch, t_rx, sats, wls in epochs:
        if wls is not None:
            rows.append(("WLS + FDE", t_epoch, t_rx, wls["xyz"]))
    for name, use_dop in [("EKF, PR only", False), ("EKF + Doppler", True)]:
        f = DopplerEKF((alpha, beta), var_factor=VAR_FACTOR, use_doppler=use_dop)
        idle = 0
        for t_epoch, t_rx, sats, wls in epochs:
            if f.x is None:
                if wls is not None and wls["test_passed_final"] and wls["n_sat"] >= 8:
                    f.initialise(wls, t_rx)
                    rows.append((name, t_epoch, t_rx, f.x[0:3].copy()))
                continue
            f.predict(t_rx)
            info = f.update([dict(s) for s in sats])
            idle = idle + 1 if info["n_used"] == 0 else 0
            if idle >= 5:                     # filter lost: restart from WLS
                f.x, idle = None, 0
                continue
            rows.append((name, t_epoch, t_rx, f.x[0:3].copy()))

    out = []
    for name, t_epoch, t_rx, xyz in rows:
        enu = R0 @ (xyz - origin)
        row = {"solution": name, "time_gps": t_epoch, "E": enu[0], "N": enu[1], "U": enu[2]}
        k = round(t_rx)
        if k in pvt_idx.index and pvt_idx.loc[k, "fix_type"] == 3:
            p = pvt_idx.loc[k]
            ref = geodetic_to_ecef(p["lat"], p["lon"], p["h"])
            d = enu_matrix(p["lat"], p["lon"]) @ (xyz - ref)
            ref_enu = R0 @ (ref - origin)
            row.update(dE=d[0], dN=d[1], dU=d[2], dH=float(np.hypot(d[0], d[1])), ref_hacc=p["h_acc"],
                       ref_E=ref_enu[0], ref_N=ref_enu[1])
        out.append(row)
    df = pd.DataFrame(out)
    df["time_bj"] = df["time_gps"] + GPS_TO_BEIJING
    df["hms"] = df["time_bj"].dt.strftime("%H:%M:%S")
    df.to_csv("kalman_results.csv", index=False)

    names = ["WLS + FDE", "EKF, PR only", "EKF + Doppler"]
    print(f"Comparison with NAV-PVT where the receiver hAcc < {REF_HACC_MAX:.0f} m (reference, not truth)\n")
    print(f"{'solution':15s} {'epochs':>6s} {'H med':>6s} {'H 95%':>6s} {'V 95%':>6s} | {'curve H med':>11s} {'curve H max':>11s}"
          f" | {'stop std E/U':>13s} | {'roughness':>9s}")
    summary = {}
    for name in names:
        g = df[df["solution"] == name]
        r = g[g["ref_hacc"] < REF_HACC_MAX]
        cv = r[(r["hms"] >= CURVE[0]) & (r["hms"] <= CURVE[1])]
        st = g[(g["hms"] >= STOP[0]) & (g["hms"] <= STOP[1])]
        late = g[g["hms"] >= "16:53:00"].set_index("time_bj")[["E", "N"]].asfreq("1s")
        acc = late.diff().diff().dropna()                       # second difference = acceleration (m/s^2)
        rough = float(np.sqrt((acc["E"] ** 2 + acc["N"] ** 2).mean()))
        s = dict(n=len(g), hmed=r["dH"].median(), h95=r["dH"].quantile(0.95), v95=r["dU"].abs().quantile(0.95),
                 cmed=cv["dH"].median(), cmax=cv["dH"].max(), stE=st["E"].std(), stU=st["U"].std(), rough=rough)
        summary[name] = s
        print(f"{name:15s} {s['n']:6d} {s['hmed']:6.2f} {s['h95']:6.2f} {s['v95']:6.2f} | {s['cmed']:11.2f} {s['cmax']:11.2f}"
              f" | {s['stE']:5.2f} / {s['stU']:5.2f} | {s['rough']:9.2f}")
    print("\n(units: metres, roughness in m/s^2)")

    # ---------- figures ----------
    fig, ax = plt.subplots(figsize=(8, 7))
    sel = df[(df["hms"] >= "17:00:30") & (df["hms"] <= "17:04:00")]
    ref = sel[sel["solution"] == "WLS + FDE"].dropna(subset=["ref_E"])
    ax.plot(ref["ref_E"], ref["ref_N"], color="0.6", lw=4, label="receiver NAV-PVT (reference)")
    for name, col, mk in [("WLS + FDE", "#D85A30", "o"), ("EKF, PR only", "#7F77DD", "."), ("EKF + Doppler", "#1D9E75", ".")]:
        g = sel[sel["solution"] == name]
        ax.plot(g["E"], g["N"], mk + "-", ms=3, lw=0.8, color=col, label=name)
    st = sel[(sel["hms"] >= STOP[0]) & (sel["hms"] <= STOP[1]) & (sel["solution"] == "EKF + Doppler")]
    ax.scatter(st["E"].mean(), st["N"].mean(), s=120, marker="*", color="k", zorder=5, label="45-s stop (EKF + Doppler)")
    ax.set_aspect("equal"); ax.grid(alpha=0.3); ax.legend(fontsize=8)
    ax.set_xlabel("East (m)"); ax.set_ylabel("North (m)")
    ax.set_title("Rooftop and stop near the library, 17:00:30-17:04")
    fig.tight_layout(); fig.savefig("fig7_kalman_curve.png", dpi=130)

    fig, axs = plt.subplots(2, 1, figsize=(11, 6.5), sharex=True)
    for name, col in [("WLS + FDE", "#D85A30"), ("EKF, PR only", "#7F77DD"), ("EKF + Doppler", "#1D9E75")]:
        g = df[(df["solution"] == name) & (df["ref_hacc"] < REF_HACC_MAX)]
        axs[0].plot(g["time_bj"], g["dH"], lw=0.7, color=col, label=name)
        axs[1].plot(g["time_bj"], g["dU"], lw=0.7, color=col, label=name)
    axs[0].set_yscale("log"); axs[0].set_ylabel("horizontal diff (m)")
    axs[1].set_ylim(-40, 60); axs[1].set_ylabel("Up diff (m)")
    for ax in axs:
        ax.grid(alpha=0.3); ax.legend(fontsize=8)
    axs[0].set_title(f"Ours minus NAV-PVT (receiver hAcc < {REF_HACC_MAX:.0f} m)")
    axs[-1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M")); axs[-1].set_xlabel("Beijing time")
    fig.tight_layout(); fig.savefig("fig7_kalman_time.png", dpi=130)
    print("Wrote kalman_results.csv, fig7_kalman_curve.png, fig7_kalman_time.png")


if __name__ == "__main__":
    main()
