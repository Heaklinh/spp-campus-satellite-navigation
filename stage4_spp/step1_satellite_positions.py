"""
Stage 4, step 1 - Test satellite positions and clocks for ONE epoch (GPS only)
=============================================================================
For every GPS satellite at the chosen epoch this prints:
  - which ephemeris was used and its age t - toe
  - transmit time and travel time
  - satellite orbit radius            (check: 26,000-27,100 km for GPS)
  - satellite clock correction (m), with the relativistic part and TGD
  - our azimuth / elevation vs. the receiver's NAV-SAT values  (check: within ~1 deg)

The az/el check uses the receiver's own NAV-PVT position ONLY as an observer point,
so we can compare our satellite positions with an independent computation.

Run (default epoch 16:55:00 Beijing time):
    python3 step1_satellite_positions.py
    python3 step1_satellite_positions.py 17:01:50        # any Beijing time hh:mm:ss
"""

import sys
from datetime import datetime, timedelta

import numpy as np

sys.path.insert(0, "..")
from coords import azimuth_elevation, geodetic_to_ecef
from gnss_constants import C, LEAP_SECONDS
from gnss_time import gps_week_tow
from rinex_nav import read_rinex_nav, select_ephemeris
from rinex_obs import read_rinex_obs
from sat_orbit import transmit_time_and_state
from ubx_reader import read_reference

DATA = "../data/"
OBS = DATA + "rinex_file/zedf9p_campus_20261216_164440.obs"
NAV = DATA + "rinex_file/zedf9p_campus_20261216_164440.nav"
UBX = DATA + "zedf9p_campus_20261216_164440.ubx"


def main(beijing_hms):
    # Beijing time -> GPS time: subtract 8 h, add 18 leap seconds
    t_bj = datetime.strptime("2026-12-16 " + beijing_hms, "%Y-%m-%d %H:%M:%S")
    t_gps_wanted = t_bj - timedelta(hours=8) + timedelta(seconds=LEAP_SECONDS)

    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=("G",))
    pvt, navsat = read_reference(UBX)

    # nearest observation epoch (epochs are at .002/.003 s, not exactly on the second)
    epochs = obs["time_gps"].drop_duplicates()
    t_epoch = epochs.iloc[(epochs - t_gps_wanted).abs().argmin()]
    week, t_rx = gps_week_tow(t_epoch)
    print(f"Epoch: GPS {t_epoch}  = week {week}, TOW {t_rx:.3f} s  (Beijing {beijing_hms})")

    # receiver's own position at this second (reference observer for az/el only)
    ref = pvt.iloc[(pvt["tow"] - t_rx).abs().argmin()]
    rcv = geodetic_to_ecef(ref["lat"], ref["lon"], ref["h"])
    sat_ref = navsat[(navsat["tow"] - round(t_rx)).abs() < 0.5].set_index("sat")

    rows = obs[(obs["time_gps"] == t_epoch) & (obs["sys"] == "G")].dropna(subset=["C1C"])
    print(f"GPS satellites with C1C: {len(rows)}\n")
    print(" sat   t-toe(s)  travel(ms)  radius(km)  clock(m)   rel(m)   TGD(m)   "
          "az/el ours      az/el NAV-SAT    d_el")
    for _, r in rows.iterrows():
        sat, P = r["sat"], r["C1C"]
        eph = select_ephemeris(ephs, sat, t_rx)
        if eph is None:
            print(f" {sat}  no usable ephemeris -> skipped")
            continue
        t_tx, pos, dts, rel = transmit_time_and_state(eph, t_rx, P)
        radius = np.linalg.norm(pos)
        az, el = azimuth_elevation(rcv, pos, ref["lat"], ref["lon"])
        line = (f" {sat}  {t_tx - eph['toe']:8.0f}  {(t_rx - t_tx) * 1e3:9.2f}  {radius / 1e3:10.1f}  "
                f"{dts * C:9.1f}  {rel * C:6.2f}  {-eph['TGD'] * C:6.2f}   {az:6.1f}/{el:5.1f}")
        if sat in sat_ref.index and sat_ref.loc[sat, "elev"] is not None:
            s = sat_ref.loc[sat]
            line += f"     {s['azim']:6.0f}/{s['elev']:5.0f}    {el - s['elev']:+5.1f}"
        print(line)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "16:55:00")
