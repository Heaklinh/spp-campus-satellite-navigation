"""
Stage 4, step 2 - First GPS-only position for ONE epoch, shown step by step
==========================================================================
Prints: every least-squares iteration, the final position, DOP, the residual of
each satellite, and the difference to the receiver's own NAV-PVT position
(reference only, NOT ground truth).

Run:
    python3 step2_first_fix.py              # 16:55:00 Beijing time
    python3 step2_first_fix.py 17:01:50     # under the rooftop
"""

import sys
from datetime import datetime, timedelta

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


def main(beijing_hms):
    t_bj = datetime.strptime("2026-12-16 " + beijing_hms, "%Y-%m-%d %H:%M:%S")
    t_want = t_bj - timedelta(hours=8) + timedelta(seconds=LEAP_SECONDS)
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=("G",))
    pvt, _ = read_reference(UBX)

    epochs = obs["time_gps"].drop_duplicates()
    t_epoch = epochs.iloc[(epochs - t_want).abs().argmin()]
    _, t_rx = gps_week_tow(t_epoch)
    rows = obs[(obs["time_gps"] == t_epoch) & (obs["sys"] == "G")].dropna(subset=["C1C"])

    sats, rejected = prepare_satellites(rows, ephs, t_rx)
    print(f"Epoch Beijing {beijing_hms}  (GPS TOW {t_rx:.3f})   GPS satellites used: {len(sats)}")
    for sat, why in rejected:
        print(f"  rejected {sat}: {why}")

    res = solve_epoch(sats)                       # start from the centre of the Earth
    if res is None:
        print("Fewer than 4 satellites - no solution")
        return

    print("\nIterations (size of the position correction):")
    for k, step in enumerate(res["step_norms"], 1):
        print(f"  {k}: {step:15.4f} m")
    print(f"Converged: {res['converged']}\n")

    print(f"Position:  lat {res['lat']:.7f}  lon {res['lon']:.7f}  h {res['h']:.2f} m")
    print(f"Receiver clock bias b = {res['b']:.1f} m = {res['b'] / 299792458 * 1e3:.4f} ms")
    print(f"HDOP {res['hdop']:.2f}  VDOP {res['vdop']:.2f}  PDOP {res['pdop']:.2f}   "
          f"sigma0 (residual RMS) {res['sigma0']:.2f} m\n")

    print(" sat    el(deg)  az(deg)  C/N0   residual(m)")
    for s in sorted(res["sats"], key=lambda s: -s["el"]):
        print(f" {s['sat']}   {s['el']:6.1f}  {s['az']:6.1f}   {s['cn0']:4.0f}   {s['resid']:+8.2f}")

    ref = pvt.iloc[(pvt["tow"] - t_rx).abs().argmin()]
    d = enu_matrix(ref["lat"], ref["lon"]) @ (res["xyz"] - geodetic_to_ecef(ref["lat"], ref["lon"], ref["h"]))
    print(f"\nOurs minus receiver NAV-PVT (reference, not truth):  "
          f"East {d[0]:+.2f} m  North {d[1]:+.2f} m  Up {d[2]:+.2f} m")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "16:55:00")
