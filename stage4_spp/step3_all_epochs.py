"""
Stage 4, step 3 - GPS-only SPP for every epoch, and the first trajectory
=======================================================================
Each epoch is solved independently (Stage 2 design rule 3). The previous epoch's
answer is used only as the STARTING GUESS, which cuts iterations from ~5 to ~2.

Run:
    python3 step3_all_epochs.py

Outputs (in this folder):
    spp_gps_basic.csv        one row per epoch
    fig_traj_basic.png       our trajectory vs receiver NAV-PVT (East/North, metres)
    fig_diff_basic.png       ours minus NAV-PVT in East, North, Up over time
    fig_quality_basic.png    satellites used, PDOP and residual RMS over time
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
from rinex_nav import read_rinex_nav
from rinex_obs import read_rinex_obs
from spp import prepare_satellites, solve_epoch
from ubx_reader import read_reference

DATA = "../data/"
OBS = DATA + "rinex_file/zedf9p_campus_20261216_164440.obs"
NAV = DATA + "rinex_file/zedf9p_campus_20261216_164440.nav"
UBX = DATA + "zedf9p_campus_20261216_164440.ubx"
GPS_TO_BEIJING = timedelta(hours=8) - timedelta(seconds=LEAP_SECONDS)
ROOFTOP = ("17:01:41", "17:02:02")


def main():
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=("G",))
    pvt, _ = read_reference(UBX)
    gps = obs[obs["sys"] == "G"].dropna(subset=["C1C"])

    # Fixed local origin for all ENU plots: first receiver fix after it had converged.
    good = pvt[(pvt["fix_type"] == 3) & (pvt["h_acc"] < 5)].iloc[0]
    origin = geodetic_to_ecef(good["lat"], good["lon"], good["h"])
    R0 = enu_matrix(good["lat"], good["lon"])
    # index NAV-PVT by whole second; the cold start has one half-second record, so keep one per second
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")

    rows, x_prev = [], None
    no_fix = {"<4 satellites": 0, "did not converge": 0}
    for t_epoch, ep in gps.groupby("time_gps"):
        _, t_rx = gps_week_tow(t_epoch)
        sats, rejected = prepare_satellites(ep, ephs, t_rx)
        res = solve_epoch(sats, x0=x_prev)
        if res is None:
            no_fix["<4 satellites"] += 1
            continue
        if not res["converged"]:
            no_fix["did not converge"] += 1
            x_prev = None
            continue
        x_prev = res                                       # warm start for the next epoch
        enu = R0 @ (res["xyz"] - origin)
        row = {"time_gps": t_epoch, "tow": t_rx, "lat": res["lat"], "lon": res["lon"], "h": res["h"],
               "E": enu[0], "N": enu[1], "U": enu[2], "clock_m": res["b"], "n_sat": res["n_sat"],
               "n_rejected": len(rejected), "iterations": res["iterations"], "pdop": res["pdop"],
               "hdop": res["hdop"], "vdop": res["vdop"], "sigma0": res["sigma0"]}
        k = round(t_rx)
        if k in pvt_idx.index and pvt_idx.loc[k, "fix_type"] == 3:
            p = pvt_idx.loc[k]
            ref = geodetic_to_ecef(p["lat"], p["lon"], p["h"])
            d = enu_matrix(p["lat"], p["lon"]) @ (res["xyz"] - ref)
            ref_enu = R0 @ (ref - origin)
            row.update({"dE": d[0], "dN": d[1], "dU": d[2],
                        "ref_E": ref_enu[0], "ref_N": ref_enu[1]})
        rows.append(row)

    df = pd.DataFrame(rows)
    df["time_bj"] = df["time_gps"] + GPS_TO_BEIJING
    df.to_csv("spp_gps_basic.csv", index=False)

    n_epochs = gps["time_gps"].nunique()
    print(f"Epochs with GPS data: {n_epochs}   solved: {len(df)} ({100 * len(df) / n_epochs:.1f} %)")
    print(f"Not solved: {no_fix}")
    print(f"Iterations: mean {df['iterations'].mean():.2f}, max {df['iterations'].max()}")
    print(f"Satellites used: min {df['n_sat'].min()}, median {df['n_sat'].median():.0f}, max {df['n_sat'].max()}")
    print(f"PDOP: median {df['pdop'].median():.2f}, max {df['pdop'].max():.2f}")
    print(f"Residual RMS (sigma0): median {df['sigma0'].median():.2f} m, 95th pct {df['sigma0'].quantile(0.95):.2f} m")
    c = df.dropna(subset=["dE"])
    print("\nOurs minus receiver NAV-PVT (reference, not truth), over all solved epochs:")
    for k in ["dE", "dN", "dU"]:
        print(f"  {k}: mean {c[k].mean():+7.2f} m   std {c[k].std():6.2f} m   "
              f"min {c[k].min():+8.2f}   max {c[k].max():+8.2f}")
    print(f"  horizontal: median {np.hypot(c['dE'], c['dN']).median():.2f} m, "
          f"95th pct {np.hypot(c['dE'], c['dN']).quantile(0.95):.2f} m")

    t0 = pd.Timestamp(df["time_bj"].iloc[0].date())
    roof = (t0 + pd.Timedelta(ROOFTOP[0]), t0 + pd.Timedelta(ROOFTOP[1]))
    fmt = mdates.DateFormatter("%H:%M")

    # ---- trajectory ----
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.plot(c["ref_E"], c["ref_N"], color="0.6", lw=2, label="receiver NAV-PVT (reference)")
    ax.scatter(df["E"], df["N"], s=3, c="#D85A30", label="our GPS-only SPP")
    ax.set_xlabel("East (m)")
    ax.set_ylabel("North (m)")
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)
    ax.legend()
    ax.set_title("First trajectory: GPS-only, no atmospheric corrections")
    fig.tight_layout()
    fig.savefig("fig_traj_basic.png", dpi=130)

    # ---- differences over time ----
    fig, axs = plt.subplots(3, 1, figsize=(11, 7), sharex=True)
    for ax, k in zip(axs, ["dE", "dN", "dU"]):
        ax.plot(c["time_bj"], c[k], lw=0.7)
        ax.axvspan(*roof, color="red", alpha=0.15)
        ax.set_ylabel(k + " (m)")
        ax.grid(alpha=0.3)
    axs[0].set_title("Ours minus receiver NAV-PVT (red band = under the rooftop)")
    axs[-1].xaxis.set_major_formatter(fmt)
    axs[-1].set_xlabel("Beijing time")
    fig.tight_layout()
    fig.savefig("fig_diff_basic.png", dpi=130)

    # ---- quality ----
    fig, axs = plt.subplots(3, 1, figsize=(11, 7), sharex=True)
    axs[0].plot(df["time_bj"], df["n_sat"], lw=0.8)
    axs[0].set_ylabel("GPS sats used")
    axs[1].plot(df["time_bj"], df["pdop"], lw=0.8)
    axs[1].set_ylabel("PDOP")
    axs[2].plot(df["time_bj"], df["sigma0"], lw=0.8)
    axs[2].set_ylabel("residual RMS (m)")
    for ax in axs:
        ax.axvspan(*roof, color="red", alpha=0.15)
        ax.grid(alpha=0.3)
    axs[-1].xaxis.set_major_formatter(fmt)
    axs[-1].set_xlabel("Beijing time")
    fig.tight_layout()
    fig.savefig("fig_quality_basic.png", dpi=130)
    print("\nWrote spp_gps_basic.csv, fig_traj_basic.png, fig_diff_basic.png, fig_quality_basic.png")


if __name__ == "__main__":
    main()
