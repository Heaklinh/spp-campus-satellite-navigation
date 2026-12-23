"""
Stage 1 - Draw the walking route from the receiver's own solution (NAV-PVT)
==========================================================================
IMPORTANT: these positions were computed INSIDE the ZED-F9P. They are a
reference for "where did I walk?", not our SPP result and not ground truth.

Outputs (written next to this script):
  navpvt_reference.csv  every NAV-PVT record (time, lat, lon, height, accuracy)
  route_map.html        open in a browser: route on a street map / satellite photo
  route_enu.png         route in metres East/North of the first good fix

Run:
    python3 plot_route.py ../data/zedf9p_campus_20261216_164440.ubx
"""

import csv
import json
import math
import struct
import sys
from datetime import datetime, timedelta

import matplotlib
matplotlib.use("Agg")                     # draw to a file, no window needed
import matplotlib.pyplot as plt

from ubx_inventory import iter_frames     # reuse our frame reader from Stage 1


def read_navpvt(path):
    """Decode UBX-NAV-PVT (class 0x01, id 0x07). Offsets from the u-blox F9 interface description."""
    rows = []
    for cls, mid, p in iter_frames(open(path, "rb").read()):
        if (cls, mid) != (0x01, 0x07):
            continue
        itow = struct.unpack_from("<I", p, 0)[0] / 1000.0            # GPS time of week (s)
        year, month, day, hour, minute, sec = struct.unpack_from("<HBBBBB", p, 4)
        fix_type, num_sv = p[20], p[23]
        lon, lat, h_ell = struct.unpack_from("<iii", p, 24)           # 1e-7 deg, 1e-7 deg, mm
        h_acc, v_acc = struct.unpack_from("<II", p, 40)               # mm
        pdop = struct.unpack_from("<H", p, 76)[0] * 0.01
        utc = datetime(year, month, day, hour, minute, sec) if year > 2000 else None
        rows.append({
            "gps_tow_s": itow,
            "beijing_time": (utc + timedelta(hours=8)).strftime("%H:%M:%S") if utc else "",
            "fix_type": fix_type, "num_sv": num_sv,
            "lat_deg": lat * 1e-7, "lon_deg": lon * 1e-7, "h_ellipsoid_m": h_ell / 1000.0,
            "h_acc_m": h_acc / 1000.0, "v_acc_m": v_acc / 1000.0, "pdop": pdop,
        })
    return rows


def to_local_en(rows, lat0, lon0):
    """Small-area approximation: degrees -> metres East/North of (lat0, lon0).
    Good to well under 1 m over a few km. Stage 6 will use a proper ECEF->ENU rotation."""
    k_n = 111320.0
    k_e = 111320.0 * math.cos(math.radians(lat0))
    return [(r["lon_deg"] - lon0) * k_e for r in rows], [(r["lat_deg"] - lat0) * k_n for r in rows]


def accuracy_colour(h_acc):
    return "#1D9E75" if h_acc < 2 else ("#EF9F27" if h_acc < 5 else "#E24B4A")


def write_html(rows, out_path):
    pts = [[r["lat_deg"], r["lon_deg"], round(r["h_acc_m"], 2), r["beijing_time"]] for r in rows]
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Route from NAV-PVT</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#m{{height:100%;margin:0}} .lg{{background:#fff;padding:6px 10px;font:13px sans-serif;border-radius:6px}}</style>
</head><body><div id="m"></div><script>
const P={json.dumps(pts)};
const m=L.map('m');
const osm=L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',{{maxZoom:19,attribution:'OpenStreetMap'}}).addTo(m);
const sat=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}',{{maxZoom:19,attribution:'Esri'}});
L.control.layers({{'Street map':osm,'Satellite photo':sat}}).addTo(m);
const col=a=>a<2?'#1D9E75':(a<5?'#EF9F27':'#E24B4A');
for(let i=1;i<P.length;i++) L.polyline([P[i-1].slice(0,2),P[i].slice(0,2)],{{color:col(P[i][2]),weight:4}}).addTo(m)
  .bindTooltip(P[i][3]+'  hAcc '+P[i][2]+' m');
L.marker(P[0].slice(0,2)).addTo(m).bindPopup('Start '+P[0][3]);
L.marker(P[P.length-1].slice(0,2)).addTo(m).bindPopup('End '+P[P.length-1][3]);
for(let i=0;i<P.length;i+=300) L.circleMarker(P[i].slice(0,2),{{radius:5,color:'#333'}}).addTo(m).bindTooltip(P[i][3],{{permanent:true}});
m.fitBounds(P.map(p=>p.slice(0,2)));
const lg=L.control({{position:'bottomleft'}});
lg.onAdd=()=>{{const d=L.DomUtil.create('div','lg');d.innerHTML='Receiver hAcc: <b style="color:#1D9E75">&lt;2 m</b> · <b style="color:#EF9F27">2-5 m</b> · <b style="color:#E24B4A">&gt;5 m</b><br>Black dots every 5 min (Beijing time)';return d;}};
lg.addTo(m);
</script></body></html>"""
    open(out_path, "w").write(html)


def main(ubx_path):
    rows = read_navpvt(ubx_path)
    with open("navpvt_reference.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    # Only 3D fixes (fix_type 3) are drawn. The cold-start epochs have no position.
    good = [r for r in rows if r["fix_type"] == 3]
    print(f"NAV-PVT records: {len(rows)}, 3D fixes drawn: {len(good)}")
    print(f"Start {good[0]['beijing_time']}  lat {good[0]['lat_deg']:.6f}  lon {good[0]['lon_deg']:.6f}")
    print(f"End   {good[-1]['beijing_time']}  lat {good[-1]['lat_deg']:.6f}  lon {good[-1]['lon_deg']:.6f}")

    write_html(good, "route_map.html")

    # Static picture in metres, coloured by the receiver's own horizontal accuracy estimate
    lat0, lon0 = good[0]["lat_deg"], good[0]["lon_deg"]
    e, n = to_local_en(good, lat0, lon0)
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.scatter(e, n, s=6, c=[accuracy_colour(r["h_acc_m"]) for r in good])
    ax.plot(e[0], n[0], "k^", ms=10, label=f"start {good[0]['beijing_time']}")
    ax.plot(e[-1], n[-1], "ks", ms=10, label=f"end {good[-1]['beijing_time']}")
    for i in range(0, len(good), 300):                     # time label every 5 min
        ax.annotate(good[i]["beijing_time"][:5], (e[i], n[i]), fontsize=8,
                    xytext=(5, 5), textcoords="offset points")
    ax.set_xlabel("East of first fix (m)")
    ax.set_ylabel("North of first fix (m)")
    ax.set_title("Route from receiver NAV-PVT (green <2 m, amber 2-5 m, red >5 m hAcc)")
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)
    ax.legend(loc="best")
    fig.tight_layout()
    fig.savefig("route_enu.png", dpi=130)
    print("Wrote navpvt_reference.csv, route_map.html, route_enu.png")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 plot_route.py <file.ubx>")
    main(sys.argv[1])
