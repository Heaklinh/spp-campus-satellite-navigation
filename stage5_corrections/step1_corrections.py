"""
Stage 5, step 1 - Does each correction actually help? (multi-GNSS)
==================================================================
Seven solver settings on the SAME data. Satellite positions are computed once per
epoch and shared, so the only thing that changes between rows is the setting.

  A  no atmosphere                      (= Stage 4 step 4)
  B  + ionosphere (Klobuchar)
  C  + troposphere (Saastamoinen)
  D  + both
  E  D + 10 deg elevation mask
  F  E + elevation weighting
  G  E + C/N0 weighting

Two kinds of evidence:
  internal : residual RMS  - does the model fit the measurements better?  (needs no reference)
  external : difference to receiver NAV-PVT                               (reference, NOT truth)
Statistics use 16:53-17:17 only: before 16:53 the G19 outlier dominates (Stage 7).

Run:
    python3 step1_corrections.py
Outputs: stage5_results.csv, fig_up_by_correction.png, fig_correction_summary.png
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
from gnss_constants import LEAP_SECONDS
from gnss_time import gps_week_tow
from rinex_nav import read_iono_params, read_rinex_nav
from rinex_obs import read_rinex_obs
from spp import prepare_satellites, solve_epoch
from ubx_reader import read_reference

DATA = "../data/"
OBS = DATA + "rinex_file/zedf9p_campus_20261216_164440.obs"
NAV = DATA + "rinex_file/zedf9p_campus_20261216_164440.nav"
UBX = DATA + "zedf9p_campus_20261216_164440.ubx"
GPS_TO_BEIJING = timedelta(hours=8) - timedelta(seconds=LEAP_SECONDS)
SYSTEMS = ("G", "J", "E", "C")


def main():
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=SYSTEMS)
    alpha, beta = read_iono_params(NAV)
    print(f"Klobuchar alpha: {alpha}\nKlobuchar beta:  {beta}\n")
    klob = (alpha, beta)
    configs = {
        "A none":            dict(),
        "B iono":            dict(iono=klob),
        "C tropo":           dict(tropo=True),
        "D iono+tropo":      dict(iono=klob, tropo=True),
        "E D+mask10":        dict(iono=klob, tropo=True, mask_deg=10),
        "F E+elev weight":   dict(iono=klob, tropo=True, mask_deg=10, weighting="elevation"),
        "G E+C/N0 weight":   dict(iono=klob, tropo=True, mask_deg=10, weighting="cn0"),
    }

    pvt, _ = read_reference(UBX)
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")

    # satellite positions and clocks: once per epoch, shared by all settings
    epochs = []
    for t_epoch, ep in obs[obs["sys"].isin(SYSTEMS)].groupby("time_gps"):
        _, t_rx = gps_week_tow(t_epoch)
        sats, _ = prepare_satellites(ep, ephs, t_rx)
        epochs.append((t_epoch, t_rx, sats))

    rows = []
    for name, opts in configs.items():
        prev = None
        for t_epoch, t_rx, sats in epochs:
            res = solve_epoch(sats, x0=prev, **opts)
            if res is None or not res["converged"]:
                prev = None
                continue
            prev = res
            row = {"config": name, "time_gps": t_epoch, "n_sat": res["n_sat"], "pdop": res["pdop"],
                   "sigma0": res["sigma0"], "iono": res["mean_iono"], "tropo": res["mean_tropo"], "h": res["h"]}
            k = round(t_rx)
            if k in pvt_idx.index and pvt_idx.loc[k, "fix_type"] == 3:
                p = pvt_idx.loc[k]
                d = enu_matrix(p["lat"], p["lon"]) @ (res["xyz"] - geodetic_to_ecef(p["lat"], p["lon"], p["h"]))
                row.update(dE=d[0], dN=d[1], dU=d[2], dH=float(np.hypot(d[0], d[1])))
            rows.append(row)
    df = pd.DataFrame(rows)
    df["time_bj"] = df["time_gps"] + GPS_TO_BEIJING
    df.to_csv("stage5_results.csv", index=False)

    late = df[df["time_bj"].dt.strftime("%H:%M:%S") >= "16:53:00"].dropna(subset=["dH"])
    print("16:53-17:17, multi-GNSS. Up/horizontal = ours minus receiver NAV-PVT (reference, not truth)")
    print(f"{'setting':18s} {'epochs':>6s} {'sats':>5s} {'mean I':>7s} {'mean T':>7s} {'resid RMS':>10s} "
          f"{'Up mean':>8s} {'Up std':>7s} {'Hor med':>8s} {'Hor 95%':>8s} {'Hor max':>8s}")
    summary = []
    for name in configs:
        g = late[late["config"] == name]
        s = dict(setting=name, epochs=len(g), sats=g["n_sat"].median(), iono=g["iono"].mean(),
                 tropo=g["tropo"].mean(), rms=g["sigma0"].median(), up_mean=g["dU"].mean(),
                 up_std=g["dU"].std(), h_med=g["dH"].median(), h95=g["dH"].quantile(0.95), h_max=g["dH"].max())
        summary.append(s)
        print(f"{name:18s} {s['epochs']:6d} {s['sats']:5.0f} {s['iono']:6.2f}m {s['tropo']:6.2f}m "
              f"{s['rms']:9.2f}m {s['up_mean']:+7.2f}m {s['up_std']:6.2f}m {s['h_med']:7.2f}m "
              f"{s['h95']:7.2f}m {s['h_max']:7.1f}m")
    summary = pd.DataFrame(summary)

    # ---- figure 1: Up difference over time for A-D ----
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for name, col in zip(["A none", "B iono", "C tropo", "D iono+tropo"],
                         ["#D85A30", "#378ADD", "#BA7517", "#1D9E75"]):
        g = late[late["config"] == name]
        ax.plot(g["time_bj"], g["dU"], lw=0.7, color=col, label=name)
    ax.axhline(0, color="k", lw=0.6)
    ax.set_ylabel("Up: ours - NAV-PVT (m)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.set_xlabel("Beijing time")
    ax.legend(fontsize=8, ncol=4)
    ax.grid(alpha=0.3)
    ax.set_title("Height bias with and without atmospheric corrections")
    fig.tight_layout()
    fig.savefig("fig_up_by_correction.png", dpi=130)

    # ---- figure 2: summary bars ----
    fig, axs = plt.subplots(1, 4, figsize=(14, 4))
    for ax, key, label in zip(axs, ["up_mean", "up_std", "h95", "rms"],
                              ["Up mean (m)", "Up std (m)", "horizontal 95th pct (m)", "residual RMS (m)"]):
        ax.bar(range(len(summary)), summary[key], color="#7F77DD")
        ax.set_xticks(range(len(summary)))
        ax.set_xticklabels([n.split()[0] for n in summary["setting"]])
        ax.set_title(label, fontsize=10)
        ax.grid(alpha=0.3, axis="y")
    fig.suptitle("Settings A-G, 16:53-17:17 (letters as in the printed table)")
    fig.tight_layout()
    fig.savefig("fig_correction_summary.png", dpi=130)
    print("\nWrote stage5_results.csv, fig_up_by_correction.png, fig_correction_summary.png")


if __name__ == "__main__":
    main()
