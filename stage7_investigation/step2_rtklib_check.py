"""
Stage 7, step 2 - Independent check of our SPP against RTKLIB
=============================================================
RTKLIB-EX rnx2rtkp (single point mode) was run on the SAME RINEX files with
settings matched to our Stage 5 setting F (see rtklib_check/*.conf):
  L1 only, 10 deg mask, Klobuchar, Saastamoinen, broadcast ephemeris, RAIM off.
Both programs then solve the same epochs, and we compare positions epoch by epoch.

What should agree and what may not:
  same model         -> differences of centimetres to decimetres
  RTKLIB weighting   -> adds orbit accuracy (URA), ionosphere/troposphere model
                        variance and a factor per system; ours uses 0.3 m + 0.3 m/sin(el).
                        Different weights give slightly different least-squares answers.
  Galileo group delay-> RTKLIB and we may use different broadcast BGD values.
A bug (wrong sign, wrong time system, wrong constant) would show as metres to km,
or as a difference that grows with time. This is what the check rules out.

Commands that produced the RTKLIB files (run from rtklib_check/):
    rnx2rtkp -k spp_matched_navsys1.conf  -o rtklib_navsys1.pos  <obs> <nav>    (GPS)
    rnx2rtkp -k spp_matched_navsys57.conf -o rtklib_navsys57.pos <obs> <nav>    (GPS+GAL+QZS+BDS)

Run:
    python3 step2_rtklib_check.py
Outputs: rtklib_comparison.csv, fig7_rtklib_check.png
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
from coords import ecef_to_geodetic, enu_matrix
from gnss_constants import LEAP_SECONDS
from gnss_time import gps_week_tow
from rinex_nav import read_iono_params, read_rinex_nav
from rinex_obs import read_rinex_obs
from spp import prepare_satellites, solve_epoch

DATA = "../data/"
OBS = DATA + "rinex_file/zedf9p_campus_20261216_164440.obs"
NAV = DATA + "rinex_file/zedf9p_campus_20261216_164440.nav"
GPS_TO_BEIJING = timedelta(hours=8) - timedelta(seconds=LEAP_SECONDS)
CASES = {"GPS only": (("G",), "rtklib_check/rtklib_navsys1.pos"),
         "GPS+QZSS+Galileo+BeiDou": (("G", "J", "E", "C"), "rtklib_check/rtklib_navsys57.pos")}


def read_rtklib_pos(path):
    """RTKLIB .pos file, xyz format, GPS week + time of week. Keyed by whole second:
    RTKLIB time-tags its solution with the receiver-clock-corrected time, about 2 ms
    away from the raw epoch time, so we match on the nearest second."""
    rows = []
    for line in open(path):
        if line.startswith("%") or not line.strip():
            continue
        f = line.split()
        rows.append({"k": round(float(f[1])), "x": float(f[2]), "y": float(f[3]), "z": float(f[4]), "ns": int(f[6])})
    return pd.DataFrame(rows).drop_duplicates("k").set_index("k")


def main():
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=("G", "J", "E", "C"))
    alpha, beta = read_iono_params(NAV)

    # Two runs of OUR code:
    #   "elevation" = our setting F weights (0.3 m + 0.3 m / sin el)
    #   "rtklib"    = RTKLIB's own variance model copied into our code (spp.rtklib_variance)
    # If only the weights differ, the second run should agree with RTKLIB much better.
    all_rows = []
    for weighting in ["elevation", "rtklib"]:
        opts = dict(iono=(alpha, beta), tropo=True, mask_deg=10, weighting=weighting)
        for name, (systems, pos_file) in CASES.items():
            rtk = read_rtklib_pos(pos_file)
            prev = None
            for t_epoch, ep in obs[obs["sys"].isin(systems)].groupby("time_gps"):
                _, t_rx = gps_week_tow(t_epoch)
                sats, _ = prepare_satellites(ep, ephs, t_rx)
                res = solve_epoch(sats, x0=prev, **opts)
                if res is None or not res["converged"]:
                    prev = None
                    continue
                prev = res
                k = round(t_rx)
                if k not in rtk.index:
                    continue
                r = rtk.loc[k]
                d = enu_matrix(res["lat"], res["lon"]) @ (res["xyz"] - np.array([r["x"], r["y"], r["z"]]))
                all_rows.append({"weights": weighting, "case": name, "time_gps": t_epoch,
                                 "dE": d[0], "dN": d[1], "dU": d[2], "dH": float(np.hypot(d[0], d[1])),
                                 "n_ours": res["n_sat"], "n_rtklib": r["ns"]})
    df = pd.DataFrame(all_rows)
    df["time_bj"] = df["time_gps"] + GPS_TO_BEIJING
    df.to_csv("rtklib_comparison.csv", index=False)

    print("Our SPP minus RTKLIB rnx2rtkp, same data, same epochs")
    for weighting in ["elevation", "rtklib"]:
        label = "our setting F weights" if weighting == "elevation" else "RTKLIB's variance model in our code"
        print(f"\n=== weights: {label} ===")
        for name in CASES:
            g = df[(df["weights"] == weighting) & (df["case"] == name)]
            print(f"  {name}: {len(g)} common epochs")
            print(f"    horizontal: median {100 * g['dH'].median():6.1f} cm   95% {100 * g['dH'].quantile(0.95):6.1f} cm   "
                  f"max {100 * g['dH'].max():8.1f} cm")
            print(f"    vertical:   median |dU| {100 * g['dU'].abs().median():6.1f} cm   95% "
                  f"{100 * g['dU'].abs().quantile(0.95):6.1f} cm   mean dU {100 * g['dU'].mean():+6.1f} cm")
            first, last = g.iloc[: len(g) // 4], g.iloc[-len(g) // 4:]
            print(f"    trend check: median horizontal, first quarter {100 * first['dH'].median():.1f} cm, "
                  f"last quarter {100 * last['dH'].median():.1f} cm")

    fig, axs = plt.subplots(1, 2, figsize=(13, 4.5))
    styles = {("elevation", "GPS only"): "#D85A30", ("rtklib", "GPS only"): "#7F77DD",
              ("elevation", "GPS+QZSS+Galileo+BeiDou"): "#BA7517", ("rtklib", "GPS+QZSS+Galileo+BeiDou"): "#1D9E75"}
    for (weighting, name), col in styles.items():
        g = df[(df["weights"] == weighting) & (df["case"] == name)]
        lab = f"{name}, {'our weights' if weighting == 'elevation' else 'RTKLIB weights'}"
        axs[0].hist(100 * g["dH"].clip(upper=100), bins=50, alpha=0.5, color=col, label=lab)
        axs[1].plot(g["time_bj"], 100 * g["dH"], lw=0.6, color=col, label=lab)
    axs[0].set_xlabel("horizontal difference, ours - RTKLIB (cm, clipped at 100)")
    axs[0].set_ylabel("epochs")
    axs[1].set_ylabel("horizontal difference (cm)")
    axs[1].set_yscale("log")
    axs[1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    axs[1].set_xlabel("Beijing time")
    for ax in axs:
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7)
    fig.suptitle("Implementation check: our Python SPP vs RTKLIB on the same data")
    fig.tight_layout()
    fig.savefig("fig7_rtklib_check.png", dpi=130)
    print("\nWrote rtklib_comparison.csv, fig7_rtklib_check.png")


if __name__ == "__main__":
    main()
