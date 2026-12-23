"""
Stage 5, step 2 - How good is Klobuchar here? A dual-frequency check
====================================================================
The ionosphere is DISPERSIVE: the code delay on frequency f is

    I_f = 40.3 * TEC / f^2          (TEC = electrons along the path)

so the same signal path gives different delays on two frequencies. Two uses:

1) GEOMETRY-FREE (GF): P2 - P1 cancels range, clocks, troposphere and leaves
   the ionosphere (plus hardware biases):
        I1 = (P2 - P1) / (gamma - 1) - satellite bias + receiver bias,   gamma = (f1/f2)^2
   The satellite bias is broadcast (TGD / BGD). The RECEIVER bias is unknown but is
   the same for every satellite of one system. So we fit, per system:
        I1_measured = k * I1_Klobuchar + d
   k = how much of the real ionosphere Klobuchar predicts (k > 1: it underestimates)
   d = absorbs the unknown receiver bias.

2) IONOSPHERE-FREE (IF): P_IF = (gamma*P1 - P2) / (gamma - 1) removes the first-order
   ionosphere completely, with NO model. Price: about 3x more noise and multipath.
   Solve SPP with P_IF and compare its height with the Klobuchar solution on the
   SAME satellites. Receiver biases go into the receiver clock / ISB and do no harm.

Run:
    python3 step2_dual_frequency.py
Outputs: dualfreq_iono.csv, fig_iono_gf_vs_klobuchar.png, fig_iono_free_height.png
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
from atmosphere import klobuchar
from coords import enu_matrix, geodetic_to_ecef
from gnss_constants import C, FREQ, LEAP_SECONDS
from gnss_time import gps_week_tow
from rinex_nav import read_iono_params, read_rinex_nav, select_ephemeris
from rinex_obs import read_rinex_obs
from spp import prepare_satellites, solve_epoch
from ubx_reader import read_reference

DATA = "../data/"
OBS = DATA + "rinex_file/zedf9p_campus_20261216_164440.obs"
NAV = DATA + "rinex_file/zedf9p_campus_20261216_164440.nav"
UBX = DATA + "zedf9p_campus_20261216_164440.ubx"
GPS_TO_BEIJING = timedelta(hours=8) - timedelta(seconds=LEAP_SECONDS)
# BeiDou is left out of this check on purpose. B2I is officially broadcast only by the
# BeiDou-2 satellites (just 1-2 visible per epoch here), and the B2 pseudoranges the
# receiver logged for BeiDou-3 satellites gave ionosphere-free residuals of hundreds of km
# when tested. GPS L2C, QZSS L2C and Galileo E5b are well established.
SYSTEMS = ("G", "J", "E")

# second frequency in your file: code name and frequency (Hz)
SECOND = {"G": ("C2X", 1227.60e6), "J": ("C2X", 1227.60e6),      # L2C
          "E": ("C7X", 1207.14e6),                               # E5b
          "C": ("C7I", 1207.14e6)}                               # B2I (only on BeiDou-2 satellites)
CN0_MIN = 35.0          # GF statistics: only strong signals on BOTH frequencies (less multipath)


def gamma(sys_id):
    return (FREQ[sys_id] / SECOND[sys_id][1]) ** 2


def satellite_bias_m(eph, sys_id):
    """Satellite hardware bias in (P2 - P1), metres, from the broadcast group delays.
      GPS/QZSS : TGD = (T1 - T2)/(1 - gamma)       -> c*(T2 - T1) = c*TGD*(gamma - 1)
      Galileo  : BGD(E1,E5b) same definition       -> c*BGD*(gamma - 1)
      BeiDou   : TGD1 = T(B1)-T(B3), TGD2 = T(B2)-T(B3) -> c*(TGD2 - TGD1)
    GPS caveat: TGD is defined for P(Y) code; we track C/A and L2C (inter-signal
    corrections are not in the legacy message), so a few-decimetre error remains."""
    if sys_id == "C":
        return C * (eph["IODC"] - eph["TGD"])        # line 6: TGD1 stored as TGD, TGD2 in 4th slot
    return C * eph["TGD"] * (gamma(sys_id) - 1)


def if_clock_m(eph, sys_id, clk_single_m):
    """Satellite clock for an IONOSPHERE-FREE user. The single-frequency clock from
    prepare_satellites already subtracted a group delay; undo / replace it.
      GPS, QZSS, Galileo: broadcast clock is referenced to the IF combination -> no group delay
      BeiDou: clock referenced to B3I -> IF(B1,B2) needs (gamma*TGD1 - TGD2)/(gamma - 1)"""
    if sys_id == "C":
        g = gamma("C")
        return clk_single_m + C * eph["TGD"] - C * (g * eph["TGD"] - eph["IODC"]) / (g - 1)
    return clk_single_m + C * eph["TGD"]


def main():
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=SYSTEMS)
    alpha, beta = read_iono_params(NAV)
    pvt, _ = read_reference(UBX)
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")
    opts = dict(tropo=True, mask_deg=10, weighting="cn0")

    gf_rows, pos_rows = [], []
    prev = {"L1 no iono": None, "L1 Klobuchar": None, "iono-free": None}
    for t_epoch, ep in obs[obs["sys"].isin(SYSTEMS)].groupby("time_gps"):
        t_bj = t_epoch + GPS_TO_BEIJING
        if t_bj.strftime("%H:%M:%S") < "16:53:00":          # G19 period handled in Stage 7
            continue
        _, t_rx = gps_week_tow(t_epoch)
        # keep only satellites with BOTH frequencies, so all three solutions use the same set
        ep2 = ep[[np.isfinite(r.get(SECOND[r["sys"]][0], np.nan)) for _, r in ep.iterrows()]]
        sats, _ = prepare_satellites(ep2, ephs, t_rx)
        if len(sats) < 6:
            continue
        p2 = dict(zip(ep2["sat"], [r[SECOND[r["sys"]][0]] for _, r in ep2.iterrows()]))
        s2 = dict(zip(ep2["sat"], [r.get("S" + SECOND[r["sys"]][0][1:]) for _, r in ep2.iterrows()]))

        res = {}
        for name in prev:
            if name == "iono-free":
                sats_if = []
                for s in sats:
                    sys_id = s["sat"][0]
                    eph = select_ephemeris(ephs, s["sat"], t_rx - 14.0 if sys_id == "C" else t_rx)
                    g = gamma(sys_id)
                    q = dict(s)
                    q["P"] = (g * s["P"] - p2[s["sat"]]) / (g - 1)
                    q["clk_m"] = if_clock_m(eph, sys_id, s["clk_m"])
                    sats_if.append(q)
                r = solve_epoch(sats_if, x0=prev[name], **opts)
            else:
                iono = (alpha, beta) if name == "L1 Klobuchar" else None
                r = solve_epoch([dict(s) for s in sats], x0=prev[name], iono=iono, **opts)
            if r is None or not r["converged"]:
                prev[name] = None
                continue
            prev[name] = res[name] = r

        k = round(t_rx)
        if k in pvt_idx.index and pvt_idx.loc[k, "fix_type"] == 3:
            p = pvt_idx.loc[k]
            ref = geodetic_to_ecef(p["lat"], p["lon"], p["h"])
            Rm = enu_matrix(p["lat"], p["lon"])
            for name, r in res.items():
                d = Rm @ (r["xyz"] - ref)
                pos_rows.append({"time_bj": t_bj, "solution": name, "n_sat": r["n_sat"],
                                 "dU": d[2], "dH": float(np.hypot(d[0], d[1]))})

        # geometry-free ionosphere per satellite, at the Klobuchar solution's position
        if "L1 Klobuchar" in res:
            r = res["L1 Klobuchar"]
            for s in r["sats"]:
                sys_id = s["sat"][0]
                eph = select_ephemeris(ephs, s["sat"], t_rx - 14.0 if sys_id == "C" else t_rx)
                g = gamma(sys_id)
                i_meas = (p2[s["sat"]] - s["P"] - satellite_bias_m(eph, sys_id)) / (g - 1)
                i_klob = klobuchar(r["lat"], r["lon"], s["az"], s["el"], t_rx, alpha, beta, FREQ[sys_id])
                gf_rows.append({"time_bj": t_bj, "sat": s["sat"], "sys": sys_id, "el": s["el"],
                                "cn0_1": s["cn0"], "cn0_2": s2.get(s["sat"]),
                                "I_meas": i_meas, "I_klob": i_klob})

    gf = pd.DataFrame(gf_rows)
    gf.to_csv("dualfreq_iono.csv", index=False)
    pos = pd.DataFrame(pos_rows)

    # ---------- part 1: measurement domain ----------
    print("PART 1 - slant ionosphere on the first frequency, dual-frequency vs Klobuchar")
    print(f"(only C/N0 >= {CN0_MIN:.0f} dB-Hz on both frequencies; fit I_meas = k * I_klob + d)\n")
    strong = gf[(gf["cn0_1"] >= CN0_MIN) & (gf["cn0_2"] >= CN0_MIN)]
    names = {"G": "GPS", "J": "QZSS", "E": "Galileo", "C": "BeiDou-2"}
    for sys_id, g in strong.groupby("sys"):
        if len(g) < 200:
            continue
        k, d = np.polyfit(g["I_klob"], g["I_meas"], 1)
        print(f"  {names[sys_id]:9s} n={len(g):6d} sats={g['sat'].nunique():2d}  "
              f"Klobuchar mean {g['I_klob'].mean():5.2f} m   k = {k:4.2f}   d = {d:+6.2f} m")
    # Sanity check of that fit: if only the ionosphere and ONE receiver bias per system were
    # present, (measured - Klobuchar) would be similar for every satellite of a system.
    print("\n  Per satellite: mean and std of (measured - Klobuchar), metres")
    per_sat = strong.assign(diff=strong["I_meas"] - strong["I_klob"]).groupby("sat")["diff"].agg(["count", "mean", "std"])
    for sat, r in per_sat.iterrows():
        print(f"    {sat}  n={int(r['count']):5d}   mean {r['mean']:+7.2f}   std {r['std']:5.2f}")
    spread = per_sat.groupby(per_sat.index.str[0])["mean"].agg(lambda m: m.max() - m.min())
    print("  Spread of satellite means within each system: "
          + ", ".join(f"{names[s]} {v:.1f} m" for s, v in spread.items()))
    print("  -> If the spread is many metres, satellite-specific code biases (and multipath)\n"
          "     dominate, the k values above are NOT reliable, and part 1 is inconclusive.")

    # ---------- part 2: position domain ----------
    print("\nPART 2 - height with the SAME dual-frequency satellites, 16:53-17:17")
    print("(tropo + 10 deg mask + C/N0 weighting in all three; ours minus NAV-PVT, reference not truth)\n")
    for name in prev:
        g = pos[pos["solution"] == name]
        print(f"  {name:13s} epochs {len(g):5d}  sats {g['n_sat'].median():3.0f}   Up mean {g['dU'].mean():+6.2f} m   "
              f"Up std {g['dU'].std():5.2f} m   horiz median {g['dH'].median():5.2f} m  95% {g['dH'].quantile(0.95):6.2f} m")

    # ---------- figures ----------
    fig, ax = plt.subplots(figsize=(7, 6))
    for sys_id, col in zip(["G", "E", "C", "J"], ["#D85A30", "#378ADD", "#1D9E75", "#7F77DD"]):
        g = strong[strong["sys"] == sys_id]
        if len(g):
            ax.scatter(g["I_klob"], g["I_meas"], s=2, alpha=0.3, color=col, label=names[sys_id])
    lim = [0, max(strong["I_klob"].max(), 20)]
    ax.plot(lim, lim, "k--", lw=0.8, label="measured = Klobuchar")
    ax.set_xlabel("Klobuchar slant delay, first frequency (m)")
    ax.set_ylabel("dual-frequency estimate (m)\n(receiver bias not removed)")
    ax.legend(fontsize=8, markerscale=4)
    ax.grid(alpha=0.3)
    ax.set_title("Ionosphere: model vs measurement")
    fig.tight_layout()
    fig.savefig("fig_iono_gf_vs_klobuchar.png", dpi=130)

    fig, ax = plt.subplots(figsize=(11, 4.5))
    for name, col in zip(prev, ["#D85A30", "#378ADD", "#1D9E75"]):
        g = pos[pos["solution"] == name]
        ax.plot(g["time_bj"], g["dU"], lw=0.7, color=col, label=name)
    ax.axhline(0, color="k", lw=0.6)
    ax.set_ylabel("Up: ours - NAV-PVT (m)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.set_xlabel("Beijing time")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    ax.set_title("Height: no ionosphere vs Klobuchar vs ionosphere-free (same satellites)")
    fig.tight_layout()
    fig.savefig("fig_iono_free_height.png", dpi=130)
    print("\nWrote dualfreq_iono.csv, fig_iono_gf_vs_klobuchar.png, fig_iono_free_height.png")


if __name__ == "__main__":
    main()
