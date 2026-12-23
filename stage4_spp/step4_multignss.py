"""
Stage 4, step 4 - GPS-only vs. multi-GNSS (GPS + QZSS + Galileo + BeiDou)
=========================================================================
Same solver, two satellite selections, every epoch. Still NO atmospheric corrections.

Multi-GNSS unknowns: x, y, z, b_G (GPS+QZSS), b_E (Galileo), b_C (BeiDou).
Inter-system biases: ISB_E = b_E - b_G, ISB_C = b_C - b_G. They should be nearly
CONSTANT over the walk (receiver hardware + time-scale offsets), which is a check.

Run:
    python3 step4_multignss.py

Outputs:
    spp_multi_basic.csv
    fig_multi_compare.png    horizontal and vertical difference to NAV-PVT, GPS-only vs multi-GNSS
    fig_multi_quality.png    satellites used, PDOP, residual RMS for both
    fig_isb.png              inter-system biases over time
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
CONFIGS = {"GPS only": ("G",), "multi-GNSS": ("G", "J", "E", "C")}


def run(obs, ephs, pvt_idx, systems):
    data = obs[obs["sys"].isin(systems)]
    rows, prev, no_fix = [], None, 0
    for t_epoch, ep in data.groupby("time_gps"):
        _, t_rx = gps_week_tow(t_epoch)
        sats, _ = prepare_satellites(ep, ephs, t_rx)
        res = solve_epoch(sats, x0=prev)
        if res is None or not res["converged"]:
            no_fix += 1
            prev = None
            continue
        prev = res
        row = {"time_gps": t_epoch, "tow": t_rx, "lat": res["lat"], "lon": res["lon"], "h": res["h"],
               "n_sat": res["n_sat"], "pdop": res["pdop"], "sigma0": res["sigma0"],
               "b_G": res["clocks"].get("G"), "isb_E": None, "isb_C": None}
        if "G" in res["clocks"]:
            for g in ("E", "C"):
                if g in res["clocks"]:
                    row["isb_" + g] = res["clocks"][g] - res["clocks"]["G"]
        k = round(t_rx)
        if k in pvt_idx.index and pvt_idx.loc[k, "fix_type"] == 3:
            p = pvt_idx.loc[k]
            d = enu_matrix(p["lat"], p["lon"]) @ (res["xyz"] - geodetic_to_ecef(p["lat"], p["lon"], p["h"]))
            row.update({"dE": d[0], "dN": d[1], "dU": d[2], "dH": float(np.hypot(d[0], d[1]))})
        rows.append(row)
    df = pd.DataFrame(rows)
    df["time_bj"] = df["time_gps"] + GPS_TO_BEIJING
    return df, no_fix


def summary(name, df, n_epochs, no_fix):
    print(f"\n=== {name} ===")
    print(f"solved {len(df)}/{n_epochs} epochs ({100 * len(df) / n_epochs:.1f} %), not solved {no_fix}")
    print(f"satellites used: median {df['n_sat'].median():.0f}   PDOP median {df['pdop'].median():.2f}   "
          f"residual RMS median {df['sigma0'].median():.2f} m")
    c = df.dropna(subset=["dH"])
    t = c["time_bj"].dt.strftime("%H:%M:%S")
    for label, part in [("all epochs", c), ("16:45-16:53", c[t < "16:53:00"]), ("16:53-17:17", c[t >= "16:53:00"])]:
        print(f"  {label:12s} horizontal median {part['dH'].median():6.2f} m, 95th pct {part['dH'].quantile(0.95):8.2f} m,"
              f" max {part['dH'].max():8.1f} m |  Up mean {part['dU'].mean():+7.2f} m, std {part['dU'].std():7.2f} m")


def main():
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=("G", "J", "E", "C"))
    pvt, _ = read_reference(UBX)
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")
    n_epochs = obs["time_gps"].nunique()

    results = {}
    for name, systems in CONFIGS.items():
        df, no_fix = run(obs, ephs, pvt_idx, systems)
        results[name] = df
        summary(name, df, n_epochs, no_fix)
    multi = results["multi-GNSS"]
    multi.to_csv("spp_multi_basic.csv", index=False)
    late = multi[multi["time_bj"].dt.strftime("%H:%M:%S") >= "16:53:00"]
    print(f"\nInter-system biases after 16:53 (should be nearly constant):")
    for g in ("E", "C"):
        s = late["isb_" + g].dropna()
        print(f"  ISB_{g}: mean {s.mean():+8.2f} m   std {s.std():6.2f} m")

    t0 = pd.Timestamp(multi["time_bj"].iloc[0].date())
    roof = (t0 + pd.Timedelta(ROOFTOP[0]), t0 + pd.Timedelta(ROOFTOP[1]))
    fmt = mdates.DateFormatter("%H:%M")
    colours = {"GPS only": "#D85A30", "multi-GNSS": "#1D9E75"}

    fig, axs = plt.subplots(2, 1, figsize=(11, 6.5), sharex=True)
    for name, df in results.items():
        c = df.dropna(subset=["dH"])
        axs[0].plot(c["time_bj"], c["dH"], lw=0.8, color=colours[name], label=name)
        axs[1].plot(c["time_bj"], c["dU"], lw=0.8, color=colours[name], label=name)
    axs[0].set_ylabel("horizontal diff (m)")
    axs[0].set_yscale("log")
    axs[1].set_ylabel("Up diff (m)")
    axs[1].set_ylim(-200, 300)
    for ax in axs:
        ax.axvspan(*roof, color="red", alpha=0.15)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    axs[0].set_title("Ours minus receiver NAV-PVT: GPS only vs multi-GNSS (no atmosphere yet)")
    axs[-1].xaxis.set_major_formatter(fmt)
    axs[-1].set_xlabel("Beijing time")
    fig.tight_layout()
    fig.savefig("fig_multi_compare.png", dpi=130)

    fig, axs = plt.subplots(3, 1, figsize=(11, 7), sharex=True)
    for name, df in results.items():
        axs[0].plot(df["time_bj"], df["n_sat"], lw=0.8, color=colours[name], label=name)
        axs[1].plot(df["time_bj"], df["pdop"], lw=0.8, color=colours[name])
        axs[2].plot(df["time_bj"], df["sigma0"], lw=0.8, color=colours[name])
    axs[0].set_ylabel("satellites used")
    axs[1].set_ylabel("PDOP")
    axs[1].set_ylim(0, 12)
    axs[2].set_ylabel("residual RMS (m)")
    axs[2].set_yscale("log")
    axs[0].legend(fontsize=8)
    for ax in axs:
        ax.axvspan(*roof, color="red", alpha=0.15)
        ax.grid(alpha=0.3)
    axs[-1].xaxis.set_major_formatter(fmt)
    axs[-1].set_xlabel("Beijing time")
    fig.tight_layout()
    fig.savefig("fig_multi_quality.png", dpi=130)

    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(multi["time_bj"], multi["isb_E"], lw=0.8, label="ISB Galileo - GPS")
    ax.plot(multi["time_bj"], multi["isb_C"], lw=0.8, label="ISB BeiDou - GPS")
    ax.set_ylabel("metres")
    ax.set_ylim(-100, 100)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    ax.xaxis.set_major_formatter(fmt)
    ax.set_xlabel("Beijing time")
    ax.set_title("Inter-system biases estimated every epoch")
    fig.tight_layout()
    fig.savefig("fig_isb.png", dpi=130)
    print("\nWrote spp_multi_basic.csv, fig_multi_compare.png, fig_multi_quality.png, fig_isb.png")


if __name__ == "__main__":
    main()
