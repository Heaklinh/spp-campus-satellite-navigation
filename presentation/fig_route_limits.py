"""Figures for the new slides: route coloured by difference, and the limitations bar chart."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.lines import Line2D
for f in fm.findSystemFonts():
    if "Inter" in f: fm.fontManager.addfont(f)
plt.rcParams.update({"font.family": "Inter", "font.size": 13, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#555", "xtick.color": "#444", "ytick.color": "#444", "savefig.dpi": 200})
DG, MG, GR, OR, RD, YE = "#044622", "#3C8D77", "#B9C2BD", "#E07B24", "#C0392B", "#E3C45A"
O = "/home/claude/fig/out/"
tr = pd.read_csv("/home/claude/ladder/sn/final_project/stage7_investigation/tracks_for_slides.csv", parse_dates=["time_bj"])
b = tr[tr.solution == "Best model"].copy()
t0 = pd.Timestamp("2026-12-16 16:44:41"); b["min"] = (b.time_bj - t0).dt.total_seconds() / 60
bins = [(0, 2, MG, "< 2 m"), (2, 5, YE, "2–5 m"), (5, 10, OR, "5–10 m"), (10, 1e9, RD, "> 10 m")]
def colour(row):
    if not np.isfinite(row.dH) or row.ref_hacc >= 5: return GR
    return next(c for lo, hi, c, _ in bins if lo <= row.dH < hi)
b["c"] = b.apply(colour, axis=1)
b = b.sort_values("dH", na_position="first")            # red points drawn last, on top
fig = plt.figure(figsize=(10.16, 5.7))
gs = fig.add_gridspec(1, 2, width_ratios=[1, 2.3], wspace=0.25)
a1, a2 = fig.add_subplot(gs[0]), fig.add_subplot(gs[1])
a1.scatter(b.E, b.N, c=b.c, s=7, linewidths=0)
a1.set_aspect("equal"); a1.set_xlabel("East (m)", fontsize=11); a1.set_ylabel("North (m)", fontsize=11); a1.tick_params(labelsize=9)
for lab, t1, t2 in [("A", "16:45:00", "16:47:59"), ("B", "17:01:30", "17:03:00")]:
    s = b[(b.time_bj.dt.strftime("%H:%M:%S") >= t1) & (b.time_bj.dt.strftime("%H:%M:%S") <= t2)]
    x, y = s.E.mean(), s.N.mean()
    a1.annotate(lab, (x, y), xytext=(x + 95, y), fontsize=15, fontweight="bold", color=DG, va="center",
                arrowprops=dict(arrowstyle="-", color=DG, lw=1))
a1.set_xlim(b.E.min() - 20, b.E.max() + 110)
bt = b.sort_values("min")
a2.scatter(bt["min"], bt.dH.clip(upper=20), c=bt.c, s=7, linewidths=0)
a2.set_ylim(0, 20.5); a2.set_xlim(0, 33)
a2.set_xlabel("Minutes since 16:44:41", fontsize=11); a2.set_ylabel("Difference to receiver (m)", fontsize=11)
a2.axvspan(0.3, 3.3, color="#EEEEEE", zorder=0); a2.axvspan(16.8, 18.3, color="#F7D7D7", zorder=0)
a2.text(1.8, 19.3, "A", ha="center", fontsize=15, fontweight="bold", color=DG)
a2.text(17.55, 19.3, "B", ha="center", fontsize=15, fontweight="bold", color=DG)
handles = [Line2D([], [], marker="o", ls="", color=c, label=l) for *_, c, l in bins] + \
          [Line2D([], [], marker="o", ls="", color=GR, label="reference > 5 m")]
a2.legend(handles=handles, loc="upper right", bbox_to_anchor=(1.0, 0.9), frameon=False, fontsize=10)
fig.savefig(O + "route_error.png", bbox_inches=None); plt.close()

# limitations: how the reference filter changes the 95 % value
g = tr[(tr.solution == "Best model") & tr.dH.notna()]
cases = [("< 3 m\n(used)", g.ref_hacc < 3, DG), ("< 5 m", g.ref_hacc < 5, GR), ("< 10 m", g.ref_hacc < 10, GR),
         ("every epoch\nwith a 3-D fix", g.ref_hacc < 1e9, OR)]
fig, ax = plt.subplots(figsize=(9.58, 7.14))
for i, (lab, sel, c) in enumerate(cases):
    v, med, n = g[sel].dH.quantile(.95), g[sel].dH.median(), sel.sum()
    ax.bar(i, v, color=c, width=0.62)
    ax.text(i, v + 0.15, f"{v:.2f} m", ha="center", fontsize=17, fontweight="bold", color="#222")
    ax.text(i, 0.25, f"median\n{med:.2f} m\n\n{n:,}\nepochs", ha="center", va="bottom", fontsize=11,
            color="white" if c in (DG, OR) else "#222")
ax.set_xticks(range(len(cases))); ax.set_xticklabels([c[0] for c in cases], fontsize=13)
ax.set_xlabel("Epochs kept: where the receiver reports an accuracy of …", fontsize=12)
ax.set_yticks([]); ax.spines["left"].set_visible(False); ax.set_ylim(0, 8)
fig.tight_layout(); fig.savefig(O + "limits.png"); plt.close()
print("ok")
