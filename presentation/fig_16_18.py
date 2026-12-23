"""Figures for slides 16 (cold start) and 18 (signal strength vs PDOP), from our pipeline."""
import sys
sys.path.insert(0, "/home/claude/ladder/sn/final_project"); sys.path.insert(0, "/home/claude/ladder/sn/final_project/stage7_investigation")
import os; os.chdir("/home/claude/ladder/sn/final_project/stage7_investigation")
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from step7_group_replication import *
for f in fm.findSystemFonts():
    if "Inter" in f: fm.fontManager.addfont(f)
plt.rcParams.update({"font.family": "Inter", "font.size": 14, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#555", "xtick.color": "#444", "ytick.color": "#444", "savefig.dpi": 200})
DG, MG, LG, GR, OR, RD = "#044622", "#3C8D77", "#7FB5A5", "#B9C2BD", "#E07B24", "#C0392B"
SYS = {"G": DG, "C": OR, "E": "#3A6EA5", "J": "#8E5AA8"}
O = "/home/claude/fig/out/"
obs, _ = read_rinex_obs(OBS); ephs = read_rinex_nav(NAV, systems=ALL); klob = read_iono_params(NAV)
pvt, _ = read_reference(UBX); pvt_idx = pvt.assign(k=pvt["tow"].round()).drop_duplicates("k", keep="last").set_index("k")
ep = []
for te, e in obs.groupby("time_gps"):
    _, t = gps_week_tow(te); s, _ = prepare_satellites(e, ephs, t); ep.append((t, s))
t0 = ep[0][0]
run = Runner(pvt_idx, len(ep))
atm = dict(iono=klob, tropo=True, mask_deg=10)
_, fin = run.wls(ep, lambda s: s["sat"][0] in ALL, dict(atm, weighting="cn0"), fde=True)
_, st4 = run.wls(ep, lambda s: s["sat"][0] in ALL, dict(atm, weighting="elevation"))

# ---------- slide 16 ----------
fig, (a1, a2) = plt.subplots(2, 1, figsize=(11.35, 7.5), sharex=True, gridspec_kw={"height_ratios": [1.2, 1]})
mins, counts = [], {k: [] for k in "GJEC"}
for t, _ in ep:
    if t - t0 > 7 * 60: break
    mins.append((t - t0) / 60)
    r = fin.get(t)
    for k in "GJEC":
        counts[k].append(sum(1 for s in r["sats"] if s["sat"][0] == k) if r else 0)
bottom = np.zeros(len(mins))
for k, lab in [("G", "GPS"), ("C", "BeiDou"), ("E", "Galileo"), ("J", "QZSS")]:
    a1.bar(mins, counts[k], bottom=bottom, width=1 / 60, color=SYS[k], label=lab, linewidth=0)
    bottom += np.array(counts[k])
a1.set_ylabel("Satellites used"); a1.legend(loc="upper left", ncol=4, frameon=False, fontsize=12)
a1.set_ylim(0, 34)
p = pvt.assign(m=(pvt.tow - t0) / 60); p = p[(p.m >= 0) & (p.m <= 7)]
a2.semilogy(p.m, p.h_acc, color="#185FA5", lw=2)
a2.axhline(3, color="#888", ls="--", lw=1); a2.text(6.95, 3.6, "3 m limit for the reference", ha="right", fontsize=11, color="#555")
a2.set_ylabel("Receiver's own\naccuracy estimate (m)"); a2.set_xlabel("Minutes since logging started (16:44:41)")
a2.set_xlim(0, 7)
for a in (a1, a2): a.axvspan(0, 3.6, color="#EEEEEE", zorder=0)
fig.tight_layout(); fig.savefig(O + "coldstart.png"); plt.close()

# ---------- slide 18 ----------
res, rec = [], []
for t, r in st4.items():
    for s in r["sats"]:
        if s.get("cn0") is not None and np.isfinite(s["cn0"]): res.append((s["cn0"], abs(s["resid"])))
    k = round(t)
    if k in pvt_idx.index and pvt_idx.loc[k, "fix_type"] == 3 and pvt_idx.loc[k, "h_acc"] < 3:
        q = pvt_idx.loc[k]
        d = enu_matrix(q.lat, q.lon) @ (r["xyz"] - geodetic_to_ecef(q.lat, q.lon, q.h))
        rec.append((np.hypot(d[0], d[1]), r["pdop"]))
res, rec = np.array(res), np.array(rec)
r_pdop = np.corrcoef(rec[:, 0], rec[:, 1])[0, 1]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.67, 6.01))
bins = np.arange(18, 52, 2); c, p95, p50 = [], [], []
for lo in bins:
    sel = (res[:, 0] >= lo) & (res[:, 0] < lo + 2)
    if sel.sum() > 50:
        c.append(lo + 1); p95.append(np.percentile(res[sel, 1], 95)); p50.append(np.median(res[sel, 1]))
a1.plot(c, p95, "o-", color=RD, label="95 % of residuals"); a1.plot(c, p50, "o-", color="#222", label="median")
a1.axvline(30, color="#888", ls="--", lw=1); a1.text(30.5, max(p95) * 0.95, "30 dB-Hz", fontsize=11, color="#555")
a1.set_xlabel("Signal strength C/N₀ (dB-Hz)"); a1.set_ylabel("|Post-fit residual| (m)")
a1.set_title("Weak signals carry the big errors", fontsize=15); a1.legend(frameon=False, fontsize=12)
a2.scatter(rec[:, 1], rec[:, 0], s=6, color=OR, alpha=0.5)
a2.set_xlabel("PDOP"); a2.set_ylabel("Horizontal difference (m)"); a2.set_ylim(0, 40)
a2.set_title(f"…but hardly follow PDOP (r = {r_pdop:.2f})", fontsize=15)
fig.tight_layout(); fig.savefig(O + "signal_pdop.png"); plt.close()
print("r_pdop", round(r_pdop, 2), "sats used at 0-1 min", np.mean(bottom[:60]), "at 4-5", np.mean(bottom[240:300]))
print("p95 by bin", dict(zip(c, np.round(p95, 1))))
