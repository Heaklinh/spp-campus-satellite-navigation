"""
Stage 7, step 1 - Detecting and excluding faulty satellites (FDE)
================================================================
Setting G (Stage 6) WITHOUT and WITH fault detection and exclusion
(spp.solve_epoch_fde: chi-square global test + leave-one-out exclusion).

Steps:
  A. Calibrate the variance factor: typical WSSR/dof in the clean period 16:53-17:17.
  B. Replay two suspicious epochs step by step (residuals, leave-one-out, decision).
  C. Run every epoch with and without FDE and compare.

Comparisons with NAV-PVT only use epochs where the RECEIVER itself was confident
(its hAcc < 5 m). During the cold start NAV-PVT was wrong by hundreds of metres,
and comparing against a bad reference would blame our solution for its errors.

Run:
    python3 step1_outlier_detection.py
Outputs: fde_results.csv, fig7_fde_difference.png, fig7_excluded.png
"""

import sys
from collections import Counter
from datetime import datetime, timedelta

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
from spp import chi2_threshold, prepare_satellites, solve_epoch, solve_epoch_fde
from ubx_reader import read_reference

DATA = "../data/"
OBS = DATA + "rinex_file/zedf9p_campus_20261216_164440.obs"
NAV = DATA + "rinex_file/zedf9p_campus_20261216_164440.nav"
UBX = DATA + "zedf9p_campus_20261216_164440.ubx"
GPS_TO_BEIJING = timedelta(hours=8) - timedelta(seconds=LEAP_SECONDS)
SYSTEMS = ("G", "J", "E", "C")
ROOFTOP = ("17:01:41", "17:02:02")
REPLAYS = ["16:47:32", "16:51:30"]
REF_HACC_MAX = 5.0


def bj(t_epoch):
    return (t_epoch + GPS_TO_BEIJING).strftime("%H:%M:%S")


def replay(epochs, hms, opts, var_factor):
    t_rep = datetime.strptime("2026-12-16 " + hms, "%Y-%m-%d %H:%M:%S") - GPS_TO_BEIJING
    t_epoch, t_rx, sats = min(epochs, key=lambda e: abs((e[0] - t_rep).total_seconds()))
    r0 = solve_epoch([dict(s) for s in sats], **opts)
    lim = var_factor * chi2_threshold(r0["dof"])
    print(f"REPLAY {hms} Beijing ({r0['n_sat']} satellites)")
    print(f"  WSSR {r0['wssr']:.1f} vs limit {lim:.1f} (dof {r0['dof']}) -> test {'FAILS' if r0['wssr'] > lim else 'passes'}")
    top = sorted(r0["sats"], key=lambda s: -abs(s["resid"]))[:4]
    print("  four largest residuals:", ", ".join(f"{s['sat']} {s['resid']:+.1f} m (C/N0 {s['cn0']:.0f})" for s in top))
    loo = []
    for i, s in enumerate(sats):
        r = solve_epoch([dict(q) for q in sats[:i] + sats[i + 1:]], x0=r0, **opts)
        if r is not None:
            loo.append((r["wssr"], s["sat"]))
    loo.sort()
    print("  leave-one-out, three smallest WSSR:", ", ".join(f"without {sat}: {w:.1f}" for w, sat in loo[:3]))
    rf = solve_epoch_fde([dict(s) for s in sats], var_factor=var_factor, **opts)
    print(f"  FDE excluded {rf['excluded']} -> final test {'passes' if rf['test_passed_final'] else 'still fails'}\n")


def main():
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=SYSTEMS)
    alpha, beta = read_iono_params(NAV)
    opts = dict(iono=(alpha, beta), tropo=True, mask_deg=10, weighting="cn0")
    pvt, _ = read_reference(UBX)
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")

    epochs = []
    for t_epoch, ep in obs[obs["sys"].isin(SYSTEMS)].groupby("time_gps"):
        _, t_rx = gps_week_tow(t_epoch)
        sats, _ = prepare_satellites(ep, ephs, t_rx)
        epochs.append((t_epoch, t_rx, sats))

    # ---------- A. calibrate the variance factor ----------
    ratios, prev = [], None
    for t_epoch, t_rx, sats in epochs:
        r = solve_epoch([dict(s) for s in sats], x0=prev, **opts)
        prev = r if r is not None and r["converged"] else None
        if prev is not None and bj(t_epoch) >= "16:53:00" and r["dof"] > 0:
            ratios.append(r["wssr"] / r["dof"])
    var_factor = float(np.median(ratios))
    print(f"A. Variance factor = median WSSR/dof in 16:53-17:17 = {var_factor:.2f}")
    print(f"   -> real pseudorange errors are about {np.sqrt(var_factor):.2f} x larger than the C/N0 weights assume\n")

    # ---------- B. replays ----------
    for hms in REPLAYS:
        replay(epochs, hms, opts, var_factor)

    # ---------- C. every epoch ----------
    rows = []
    for name, fde in [("G no FDE", False), ("G + FDE", True)]:
        prev = None
        for t_epoch, t_rx, sats in epochs:
            s_copy = [dict(s) for s in sats]
            res = (solve_epoch_fde(s_copy, x0=prev, var_factor=var_factor, **opts) if fde
                   else solve_epoch(s_copy, x0=prev, **opts))
            if res is None or not res["converged"]:
                prev = None
                continue
            prev = res
            row = {"setting": name, "time_gps": t_epoch, "n_sat": res["n_sat"], "sigma0": res["sigma0"],
                   "excluded": " ".join(res.get("excluded", [])),
                   "failed_first": res.get("test_failed_first", False),
                   "passed_final": res.get("test_passed_final", True)}
            k = round(t_rx)
            if k in pvt_idx.index and pvt_idx.loc[k, "fix_type"] == 3:
                p = pvt_idx.loc[k]
                d = enu_matrix(p["lat"], p["lon"]) @ (res["xyz"] - geodetic_to_ecef(p["lat"], p["lon"], p["h"]))
                row.update(dE=d[0], dN=d[1], dU=d[2], dH=float(np.hypot(d[0], d[1])), ref_hacc=p["h_acc"])
            rows.append(row)
    df = pd.DataFrame(rows)
    df["time_bj"] = df["time_gps"] + GPS_TO_BEIJING
    df.to_csv("fde_results.csv", index=False)

    t = df["time_bj"].dt.strftime("%H:%M:%S")
    good_ref = df["ref_hacc"] < REF_HACC_MAX
    n_bad_ref = int(((df["setting"] == "G no FDE") & df["dH"].notna() & ~good_ref).sum())
    print(f"C. Ours minus NAV-PVT, only epochs with receiver hAcc < {REF_HACC_MAX:.0f} m "
          f"({n_bad_ref} epochs left out because the reference itself was poor)")
    for name in ["G no FDE", "G + FDE"]:
        for label, sel in [("16:45-16:53", t < "16:53:00"), ("16:53-17:17", t >= "16:53:00")]:
            g = df[(df["setting"] == name) & sel & good_ref]
            print(f"  {name:9s} {label}: n {len(g):4d}  horizontal median {g['dH'].median():5.2f} m, 95% {g['dH'].quantile(0.95):6.2f} m, "
                  f"max {g['dH'].max():6.1f} m | Up mean {g['dU'].mean():+6.2f} m, std {g['dU'].std():6.2f} m, "
                  f"max |Up| {g['dU'].abs().max():6.1f} m")

    f = df[df["setting"] == "G + FDE"]
    print(f"\nFDE: test failed in {int(f['failed_first'].sum())} of {len(f)} epochs ({100 * f['failed_first'].mean():.1f} %), "
          f"still failing after exclusion: {int((~f['passed_final'].astype(bool)).sum())}")
    counts = Counter(" ".join(f["excluded"]).split())
    print("Most excluded satellites:", dict(counts.most_common(8)))
    for sat in [s for s, _ in counts.most_common(4)]:
        times = f[f["excluded"].str.contains(sat)]["time_bj"].dt.strftime("%H:%M:%S")
        print(f"  {sat}: {len(times)} epochs, first {times.iloc[0]}, last {times.iloc[-1]}")

    # ---------- figures ----------
    t0 = pd.Timestamp(df["time_bj"].iloc[0].date())
    roof = (t0 + pd.Timedelta(ROOFTOP[0]), t0 + pd.Timedelta(ROOFTOP[1]))
    fmt = mdates.DateFormatter("%H:%M")
    fig, axs = plt.subplots(2, 1, figsize=(11, 6.5), sharex=True)
    for name, col in [("G no FDE", "#D85A30"), ("G + FDE", "#1D9E75")]:
        g = df[(df["setting"] == name) & good_ref]
        axs[0].plot(g["time_bj"], g["dH"], lw=0.8, color=col, label=name)
        axs[1].plot(g["time_bj"], g["dU"], lw=0.8, color=col, label=name)
    axs[0].set_yscale("log"); axs[0].set_ylabel("horizontal diff (m)")
    axs[1].set_ylim(-60, 160); axs[1].set_ylabel("Up diff (m)")
    for ax in axs:
        ax.axvspan(*roof, color="red", alpha=0.15); ax.grid(alpha=0.3); ax.legend(fontsize=8)
    axs[0].set_title(f"Ours minus NAV-PVT (receiver hAcc < {REF_HACC_MAX:.0f} m), without and with FDE")
    axs[-1].xaxis.set_major_formatter(fmt); axs[-1].set_xlabel("Beijing time")
    fig.tight_layout(); fig.savefig("fig7_fde_difference.png", dpi=130)

    top = [s for s, _ in counts.most_common(12)]
    if top:
        fig, ax = plt.subplots(figsize=(11, 4))
        for i, sat in enumerate(top):
            tt = f[f["excluded"].str.contains(sat)]["time_bj"]
            ax.scatter(tt, [i] * len(tt), s=4)
        ax.set_yticks(range(len(top))); ax.set_yticklabels(top)
        ax.axvspan(*roof, color="red", alpha=0.15)
        ax.xaxis.set_major_formatter(fmt); ax.set_xlabel("Beijing time"); ax.grid(alpha=0.3)
        ax.set_title("When each satellite was excluded by FDE")
        fig.tight_layout(); fig.savefig("fig7_excluded.png", dpi=130)
    print("\nWrote fde_results.csv, fig7_fde_difference.png, fig7_excluded.png")


if __name__ == "__main__":
    main()
