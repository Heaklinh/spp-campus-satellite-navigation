"""
Stage 7, step 5 - Experiments our code does not implement, run in RTKLIB
=======================================================================
Repeats the group's two RTKLIB-only tests on OUR four-system setup, evaluated exactly
like the improvement ladder (difference to NAV-PVT where the receiver hAcc < 3 m):

  exp_GJEC_L1    GPS+QZSS+Galileo+BeiDou, L1, Klobuchar          (reference run)
  exp_GJECR_L1   + GLONASS                                        (group test: method 5)
  exp_GJE_L1     GPS+QZSS+Galileo, L1, Klobuchar                  (same satellites as below)
  exp_GJE_IF     GPS+QZSS+Galileo, ionosphere-free L1+L2/E5b      (group test: method 6)
                 BeiDou left out of the dual-frequency pair: B2I only exists on
                 BeiDou-2 satellites (Stage 5 step 2).
All: 10 deg mask, Saastamoinen, RTKLIB default weights, RAIM off.
Configuration files and .pos results are in rtklib_check/.

Run:
    python3 step5_rtklib_experiments.py
"""

import sys

import numpy as np

sys.path.insert(0, "..")
from coords import enu_matrix, geodetic_to_ecef
from ubx_reader import read_reference

UBX = "../data/zedf9p_campus_20261216_164440.ubx"
RUNS = [("exp_GJEC_L1", "GPS+QZSS+Galileo+BeiDou, L1"),
        ("exp_GJECR_L1", "  + GLONASS"),
        ("exp_GJE_L1", "GPS+QZSS+Galileo, L1"),
        ("exp_GJE_IF", "GPS+QZSS+Galileo, ionosphere-free")]
N_EPOCHS = 1945


def main():
    pvt, _ = read_reference(UBX)
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")
    print("RTKLIB rnx2rtkp, difference to NAV-PVT where receiver hAcc < 3 m\n")
    for name, label in RUNS:
        dH, dU, n = [], [], 0
        for line in open(f"rtklib_check/{name}.pos"):
            if line.startswith("%") or not line.strip():
                continue
            f = line.split()
            n += 1
            k = round(float(f[1]))
            if k not in pvt_idx.index:
                continue
            p = pvt_idx.loc[k]
            if p["fix_type"] != 3 or p["h_acc"] >= 3.0:
                continue
            xyz = np.array([float(f[2]), float(f[3]), float(f[4])])
            d = enu_matrix(p["lat"], p["lon"]) @ (xyz - geodetic_to_ecef(p["lat"], p["lon"], p["h"]))
            dH.append(np.hypot(d[0], d[1]))
            dU.append(abs(d[2]))
        print(f"  {label:38s} solved {100 * n / N_EPOCHS:5.1f} %   H median {np.median(dH):5.2f} m   "
              f"H 95% {np.percentile(dH, 95):6.2f} m   V 95% {np.percentile(dU, 95):6.2f} m")


if __name__ == "__main__":
    main()
