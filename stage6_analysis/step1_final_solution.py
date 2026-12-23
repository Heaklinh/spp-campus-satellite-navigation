"""
Stage 6, step 1 - Compute the FINAL solution for every epoch
============================================================
Final solution = setting G (GPS + QZSS + Galileo + BeiDou, Klobuchar, Saastamoinen,
10 deg mask, C/N0 weighting) + fault detection and exclusion (Stage 7).
Nothing new in the algorithm: this script only saves everything Stage 6 needs
into one table, plus a map.

Run:
    python3 step1_final_solution.py
Outputs:
    spp_final.csv        one row per solved epoch (positions, DOP, residuals, NAV-PVT reference)
    route_map_final.html open in a browser: our trajectory and the receiver's on a map
"""

import json
import struct
import sys
from datetime import timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, "..")
from coords import enu_matrix, geodetic_to_ecef
from gnss_constants import LEAP_SECONDS
from gnss_time import gps_week_tow
from rinex_nav import read_iono_params, read_rinex_nav
from rinex_obs import read_rinex_obs
from spp import prepare_satellites, solve_epoch_fde

# Final solution = Stage 5 setting G + Stage 7 fault detection and exclusion.
# Variance factor from Stage 7 step 1 (median WSSR/dof in 16:53-17:17, after the QZSS fixes).
VAR_FACTOR = 2.84
from ubx_reader import iter_frames, read_reference

DATA = "../data/"
OBS = DATA + "rinex_file/zedf9p_campus_20261216_164440.obs"
NAV = DATA + "rinex_file/zedf9p_campus_20261216_164440.nav"
UBX = DATA + "zedf9p_campus_20261216_164440.ubx"
GPS_TO_BEIJING = timedelta(hours=8) - timedelta(seconds=LEAP_SECONDS)
SYSTEMS = ("G", "J", "E", "C")


def receiver_speed(path):
    """Ground speed (m/s) from NAV-PVT, keyed by whole GPS second. Used only to find
    when Linh stood still."""
    out = {}
    for cls, mid, p in iter_frames(open(path, "rb").read()):
        if (cls, mid) == (0x01, 0x07):
            out[round(struct.unpack_from("<I", p, 0)[0] / 1000.0)] = struct.unpack_from("<i", p, 60)[0] / 1000.0
    return out


def main():
    obs, _ = read_rinex_obs(OBS)
    ephs = read_rinex_nav(NAV, systems=SYSTEMS)
    alpha, beta = read_iono_params(NAV)
    settings = dict(iono=(alpha, beta), tropo=True, mask_deg=10, weighting="cn0")
    pvt, _ = read_reference(UBX)
    pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")
    speed = receiver_speed(UBX)

    # one fixed local origin for every ENU coordinate: the receiver's first converged fix
    first = pvt[(pvt["fix_type"] == 3) & (pvt["h_acc"] < 5)].iloc[0]
    origin = geodetic_to_ecef(first["lat"], first["lon"], first["h"])
    R0 = enu_matrix(first["lat"], first["lon"])

    rows, prev, n_epochs = [], None, 0
    for t_epoch, ep in obs[obs["sys"].isin(SYSTEMS)].groupby("time_gps"):
        n_epochs += 1
        _, t_rx = gps_week_tow(t_epoch)
        sats, _ = prepare_satellites(ep, ephs, t_rx)
        res = solve_epoch_fde(sats, x0=prev, var_factor=VAR_FACTOR, **settings)
        if res is None or not res["converged"]:
            prev = None
            continue
        prev = res
        enu = R0 @ (res["xyz"] - origin)
        used = res["sats"]
        row = {"time_gps": t_epoch, "tow": t_rx, "lat": res["lat"], "lon": res["lon"], "h": res["h"],
               "E": enu[0], "N": enu[1], "U": enu[2],
               "n_sat": res["n_sat"], "n_G": sum(s["group"] in ("G", "J") for s in used),
               "n_E": sum(s["group"] == "E" for s in used), "n_C": sum(s["group"] == "C" for s in used),
               "pdop": res["pdop"], "hdop": res["hdop"], "vdop": res["vdop"], "sigma0": res["sigma0"],
               "cn0_mean": float(np.nanmean([s["cn0"] for s in used])),
               "max_abs_resid": float(max(abs(s["resid"]) for s in used)),
               "speed_ref": speed.get(round(t_rx), np.nan),
               "excluded": " ".join(res["excluded"]),
               "isb_J": res["clocks"].get("J", np.nan) - res["clocks"].get("G", np.nan),
               "isb_E": res["clocks"].get("E", np.nan) - res["clocks"].get("G", np.nan),
               "isb_C": res["clocks"].get("C", np.nan) - res["clocks"].get("G", np.nan),
               "n_J": sum(s["group"] == "J" for s in used)}
        k = round(t_rx)
        if k in pvt_idx.index and pvt_idx.loc[k, "fix_type"] == 3:
            p = pvt_idx.loc[k]
            ref = geodetic_to_ecef(p["lat"], p["lon"], p["h"])
            ref_enu = R0 @ (ref - origin)
            d = enu_matrix(p["lat"], p["lon"]) @ (res["xyz"] - ref)
            row.update({"ref_lat": p["lat"], "ref_lon": p["lon"], "ref_E": ref_enu[0], "ref_N": ref_enu[1],
                        "ref_U": ref_enu[2], "dE": d[0], "dN": d[1], "dU": d[2], "ref_hacc": p["h_acc"]})
        rows.append(row)

    df = pd.DataFrame(rows)
    df["time_bj"] = df["time_gps"] + GPS_TO_BEIJING
    df.to_csv("spp_final.csv", index=False)
    print(f"Epochs in file: {n_epochs}   solved: {len(df)} ({100 * len(df) / n_epochs:.1f} %)")
    print(f"Local ENU origin (receiver's first converged fix): lat {first['lat']:.7f}, "
          f"lon {first['lon']:.7f}, h {first['h']:.2f} m")

    # ---- map: our trajectory (orange) and the receiver's (grey) ----
    ours = df[["lat", "lon"]].round(7).values.tolist()
    ref = df.dropna(subset=["ref_lat"])[["ref_lat", "ref_lon"]].round(7).values.tolist()
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Final SPP trajectory</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#m{{height:100%;margin:0}} .lg{{background:#fff;padding:6px 10px;font:13px sans-serif;border-radius:6px}}</style>
</head><body><div id="m"></div><script>
const O={json.dumps(ours)}, R={json.dumps(ref)};
const m=L.map('m');
const osm=L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',{{maxZoom:19,attribution:'OpenStreetMap'}}).addTo(m);
const sat=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}',{{maxZoom:19,attribution:'Esri'}});
L.control.layers({{'Street map':osm,'Satellite photo':sat}}).addTo(m);
L.polyline(R,{{color:'#555',weight:5,opacity:0.6}}).addTo(m);
O.forEach(p=>L.circleMarker(p,{{radius:2,color:'#D85A30',weight:1}}).addTo(m));
m.fitBounds(R);
const lg=L.control({{position:'bottomleft'}});
lg.onAdd=()=>{{const d=L.DomUtil.create('div','lg');d.innerHTML='<b style="color:#555">grey line</b>: receiver NAV-PVT (reference)<br><b style="color:#D85A30">orange dots</b>: our SPP (setting G)';return d;}};
lg.addTo(m);
</script></body></html>"""
    open("route_map_final.html", "w").write(html)
    print("Wrote spp_final.csv and route_map_final.html")


if __name__ == "__main__":
    main()
