"""
Stage 7, step 4 - The improvement ladder: one change at a time, same code, same reference
=========================================================================================
Starts from the group deck's baseline settings and adds one change per step, so every
gain (or loss) can be attributed to exactly one decision. Side tests switch single parts
off or swap them for the group deck's alternative (hard C/N0 mask).

All solutions use our RTKLIB-verified implementation. Comparison with NAV-PVT only where
the receiver reports hAcc < 3 m (the group deck's filter). NAV-PVT is NOT ground truth:
the numbers are agreement, labelled "difference to receiver".

Run:
    python3 step4_improvement_ladder.py
Outputs: ladder_results.csv, fig7_ladder.png
"""

import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, "..")
from coords import enu_matrix, geodetic_to_ecef
from ekf import DopplerEKF
from gnss_time import gps_week_tow
from rinex_nav import read_iono_params, read_rinex_nav
from rinex_obs import read_rinex_obs
from spp import prepare_satellites, solve_epoch, solve_epoch_fde
from ubx_reader import read_reference

DATA = "../data/"
OBS = DATA + "rinex_file/zedf9p_campus_20261216_164440.obs"
NAV = DATA + "rinex_file/zedf9p_campus_20261216_164440.nav"
UBX = DATA + "zedf9p_campus_20261216_164440.ubx"
VAR_FACTOR = 2.84
REF_HACC_MAX = 3.0
ALL = ("G", "J", "E", "C")


def main():
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=ALL)
    klob = read_iono_params(NAV)
    pvt, _ = read_reference(UBX)
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")

    epochs = []
    for t_epoch, ep in obs[obs["sys"].isin(ALL)].groupby("time_gps"):
        _, t_rx = gps_week_tow(t_epoch)
        sats, _ = prepare_satellites(ep, ephs, t_rx)
        epochs.append((t_rx, sats))
    n_epochs = len(epochs)

    atm = dict(iono=klob, tropo=True)
    # (label, systems, solver options, extra: 'fde' / 'cn0mask' / 'ekf' / 'ekf_dop')
    ladder = [
        ("1 GPS, 15° mask, elev. weights", ("G",), dict(atm, mask_deg=15, weighting="elevation"), None),
        ("2 + BeiDou (group baseline)", ("G", "C"), dict(atm, mask_deg=15, weighting="elevation"), None),
        ("3 + Galileo + QZSS", ALL, dict(atm, mask_deg=15, weighting="elevation"), None),
        ("4 10° mask", ALL, dict(atm, mask_deg=10, weighting="elevation"), None),
        ("5 C/N0 weighting", ALL, dict(atm, mask_deg=10, weighting="cn0"), None),
        ("6 + FDE", ALL, dict(atm, mask_deg=10, weighting="cn0"), "fde"),
        ("7 EKF, pseudorange", ALL, dict(atm, mask_deg=10, weighting="cn0"), "ekf"),
        ("8 EKF + Doppler", ALL, dict(atm, mask_deg=10, weighting="cn0"), "ekf_dop"),
    ]
    side = [
        ("S1 step 6 without Klobuchar", ALL, dict(tropo=True, mask_deg=10, weighting="cn0"), "fde"),
        ("S2 step 6 without troposphere", ALL, dict(iono=klob, mask_deg=10, weighting="cn0"), "fde"),
        ("S3 group choice: 30 dB-Hz mask + FDE", ALL, dict(atm, mask_deg=10, weighting="elevation"), "cn0mask_fde"),
        ("S4 30 dB-Hz mask + C/N0 weights + FDE", ALL, dict(atm, mask_deg=10, weighting="cn0"), "cn0mask_fde"),
        ("S5 step 6 with GPS+BeiDou only", ("G", "C"), dict(atm, mask_deg=10, weighting="cn0"), "fde"),
        ("S6 step 8 with GPS+BeiDou only", ("G", "C"), dict(atm, mask_deg=10, weighting="cn0"), "ekf_dop"),
        ("S7 step 8 + 30 dB-Hz mask", ALL, dict(atm, mask_deg=10, weighting="cn0"), "ekf_dop_cn0mask"),
    ]

    results = []
    for label, systems, opts, extra in ladder + side:
        positions = []
        if extra in ("ekf", "ekf_dop", "ekf_dop_cn0mask"):
            f, prev, idle = DopplerEKF(klob, var_factor=VAR_FACTOR, use_doppler=(extra != "ekf")), None, 0
            for t_rx, sats in epochs:
                use = [dict(s) for s in sats if s["sat"][0] in systems]
                if extra.endswith("cn0mask"):
                    use = [s for s in use if s.get("cn0") is not None and s["cn0"] >= 30]
                if f.x is None:
                    w = solve_epoch_fde(use, x0=prev, var_factor=VAR_FACTOR, **opts)
                    prev = w if w is not None and w["converged"] else None
                    if prev is not None and prev["test_passed_final"] and prev["n_sat"] >= 8:
                        f.initialise(prev, t_rx)
                        positions.append((t_rx, f.x[0:3].copy()))
                    continue
                f.predict(t_rx)
                info = f.update(use)
                idle = idle + 1 if info["n_used"] == 0 else 0
                if idle >= 5:
                    f.x, idle, prev = None, 0, None
                    continue
                positions.append((t_rx, f.x[0:3].copy()))
        else:
            prev = None
            for t_rx, sats in epochs:
                use = [dict(s) for s in sats if s["sat"][0] in systems]
                if extra and extra.startswith("cn0mask"):
                    use = [s for s in use if s.get("cn0") is not None and s["cn0"] >= 30]
                if extra and extra.endswith("fde"):
                    r = solve_epoch_fde(use, x0=prev, var_factor=VAR_FACTOR, **opts)
                else:
                    r = solve_epoch(use, x0=prev, **opts)
                if r is None or not r["converged"]:
                    prev = None
                    continue
                prev = r
                positions.append((t_rx, r["xyz"]))

        dH, dU = [], []
        for t_rx, xyz in positions:
            k = round(t_rx)
            if k in pvt_idx.index:
                p = pvt_idx.loc[k]
                if p["fix_type"] == 3 and p["h_acc"] < REF_HACC_MAX:
                    d = enu_matrix(p["lat"], p["lon"]) @ (xyz - geodetic_to_ecef(p["lat"], p["lon"], p["h"]))
                    dH.append(np.hypot(d[0], d[1]))
                    dU.append(abs(d[2]))
        dH, dU = np.array(dH), np.array(dU)
        row = dict(step=label, solved_pct=100 * len(positions) / n_epochs, n_compared=len(dH),
                   h_median=np.median(dH), h95=np.percentile(dH, 95), v95=np.percentile(dU, 95))
        results.append(row)
        print(f"{label:40s} solved {row['solved_pct']:5.1f} %   H median {row['h_median']:5.2f} m   "
              f"H 95% {row['h95']:5.2f} m   V 95% {row['v95']:6.2f} m")

    df = pd.DataFrame(results)
    df.to_csv("ladder_results.csv", index=False)

    lad = df.iloc[:len(ladder)]
    fig, ax = plt.subplots(figsize=(11, 5))
    x = np.arange(len(lad))
    ax.bar(x - 0.2, lad["h95"], 0.4, label="horizontal 95 %", color="#1D9E75")
    ax.bar(x + 0.2, lad["v95"], 0.4, label="vertical 95 %", color="#7F77DD")
    for i, (h, v) in enumerate(zip(lad["h95"], lad["v95"])):
        ax.text(i - 0.2, h + 0.3, f"{h:.1f}", ha="center", fontsize=8)
        ax.text(i + 0.2, v + 0.3, f"{v:.1f}", ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels([s.split(" ", 1)[1] for s in lad["step"]], rotation=25, ha="right", fontsize=8)
    ax.set_ylabel("difference to receiver (m)")
    ax.set_title(f"Improvement ladder: one change per step (receiver hAcc < {REF_HACC_MAX:.0f} m)")
    ax.legend(); ax.grid(alpha=0.3, axis="y")
    fig.tight_layout(); fig.savefig("fig7_ladder.png", dpi=130)
    print("\nWrote ladder_results.csv, fig7_ladder.png")


if __name__ == "__main__":
    main()
