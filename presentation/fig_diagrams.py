"""Diagram figures for the detailed deck (12.67 x 6.01 in each, the slide-18 figure frame)."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle, Circle
from matplotlib import font_manager as fm
for f in fm.findSystemFonts():
    if "Inter" in f: fm.fontManager.addfont(f)
plt.rcParams.update({"font.family": "Inter", "font.size": 14, "savefig.dpi": 200})
DG, MG, LG, GR, OR, RD, NV = "#044622", "#3C8D77", "#DCEBE4", "#B9C2BD", "#E07B24", "#C0392B", "#17375E"
O = "/home/claude/fig/out/"
W, H = 12.67, 6.01

def canvas():
    fig = plt.figure(figsize=(W, H)); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
    return fig, ax

def box(ax, x, y, w, h, title, lines=(), fc=LG, ec=DG, tc=DG, lw=1.2, fs=15, ls=12.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h - 0.22, title, ha="center", va="top", fontsize=fs, fontweight="bold", color=tc, wrap=True)
    yy = y + h - 0.62
    for ln in lines:
        ax.text(x + w / 2, yy, ln, ha="center", va="top", fontsize=ls, color="#222", linespacing=1.25)
        yy -= 0.26 * (ln.count("\n") + 1) + 0.14

def arrow(ax, x1, y1, x2, y2, c="#555", lw=1.6):
    ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", color=c, lw=lw, mutation_scale=16))

# ---------------- 1. signal path ----------------
fig, ax = canvas()
steps = [("Satellite", "#EEEEEE", "#555", ["Broadcast orbit\nand clock", "Our code = RTKLIB\nwithin 1.8 cm", "TGD, relativity,\nEarth rotation"]),
         ("Ionosphere", "#E6F1FB", "#185FA5", ["Charged layer\ndelays the code", "Mean slant delay\n7.3 m", "Klobuchar removes\n≈ 88 % (height)"]),
         ("Troposphere", "#E6F1FB", "#185FA5", ["Lower air delays\nevery signal", "Mean slant delay\n4.5 m", "Saastamoinen\nmodel"]),
         ("Buildings, trees", "#FCEBDD", OR, ["Signals blocked\nor reflected", "95 % residual\n12–37 m < 30 dB-Hz", "C/N₀ weights, mask,\nRAIM, EKF"]),
         ("Receiver", "#EEEDFE", "#534AB7", ["Clock drifts,\ntracking can slip", "110 m/s drift, C37\njump, G19 errors", "Clock solved, range\ncheck, 10° mask"]),
         ("Our position", LG, DG, ["Least squares\n+ EKF", "95 % within 3.75 m\nof the receiver", "Receiver itself\n≈ 1 m accurate"])]
bw, gap, y0, bh = 1.78, 0.33, 1.3, 3.1
x0 = (W - (6 * bw + 5 * gap)) / 2
for i, (t, fc, ec, lines) in enumerate(steps):
    x = x0 + i * (bw + gap)
    box(ax, x, y0, bw, bh, t, lines, fc=fc, ec=ec, tc=ec, lw=3 if t.startswith("Buildings") else 1.2)
    if i < 5: arrow(ax, x + bw + 0.03, y0 + bh / 2, x + bw + gap - 0.03, y0 + bh / 2)
for k, lab in enumerate(["What happens", "Size on our walk", "How we handle it"]):
    pass
ax.text(x0 + 3 * (bw + gap) + bw / 2, y0 + bh + 0.3, "largest effect on campus", ha="center", fontsize=12, color=OR, fontweight="bold")
ax.text(W / 2, 0.45, "Each box: what happens  ·  size on our walk  ·  how our code handles it", ha="center", fontsize=11, color="#555")
fig.savefig(O + "diag_signal_path.png"); plt.close()

# ---------------- 2. measurement checks flowchart ----------------
fig, ax = canvas()
flow = [("Raw\nmeasurement", "pseudorange,\nDoppler, C/N₀", None),
        ("Range 19,000–\n43,000 km?", "", "C37: 6,070 km\n(60 ms jump)"),
        ("Healthy orbit\navailable?", "", "C37, C56, C58\nno orbit"),
        ("Elevation\n≥ 10°?", "", "G19 early\nerrors (low, weak)"),
        ("Weight by\nC/N₀", "weak signals\ncount less", None),
        ("Least squares\n+ χ² test", "", "E16 +48 m,\nG22 +195 m"),
        ("EKF\n4σ gate", "", "outliers rejected\none by one"),
        ("Position", "best model\n95 % ≤ 3.75 m", None)]
n = len(flow); bw, gap = 1.36, 0.22; x0 = (W - (n * bw + (n - 1) * gap)) / 2; y0, bh = 3.0, 1.55
for i, (t, sub, rej) in enumerate(flow):
    x = x0 + i * (bw + gap)
    dec = t.endswith("?") or "test" in t or "gate" in t
    fc, ec = ("#FFFFFF", NV) if dec else (LG, DG)
    if i == n - 1: fc, ec = DG, DG
    ax.add_patch(FancyBboxPatch((x, y0), bw, bh, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.5))
    ax.text(x + bw / 2, y0 + bh - 0.2, t, ha="center", va="top", fontsize=12.5, fontweight="bold", color="white" if i == n - 1 else ec)
    if sub: ax.text(x + bw / 2, y0 + 0.2, sub, ha="center", va="bottom", fontsize=11, color="white" if i == n - 1 else "#333")
    if i < n - 1: arrow(ax, x + bw + 0.02, y0 + bh / 2, x + bw + gap - 0.02, y0 + bh / 2)
    if rej:
        ax.annotate("", (x + bw / 2, 1.85), (x + bw / 2, y0 - 0.02), arrowprops=dict(arrowstyle="-|>", color=RD, lw=1.4, mutation_scale=14))
        ax.text(x + bw / 2 + 0.05, y0 - 0.45, "no", fontsize=9.5, color=RD, ha="left")
        ax.add_patch(FancyBboxPatch((x - 0.05, 0.85), bw + 0.1, 1.0, boxstyle="round,pad=0.02,rounding_size=0.06", fc="#FCEBEB", ec=RD, lw=1))
        ax.text(x + bw / 2, 1.35, rej, ha="center", va="center", fontsize=11, color="#791F1F")
ax.text(x0, 5.25, "Every measurement, every second", fontsize=13, fontweight="bold", color=DG)
ax.text(x0, 0.4, "Red: what each check caught on our walk", fontsize=10.5, color=RD)
fig.savefig(O + "diag_checks.png"); plt.close()

# ---------------- 3. cold start timeline ----------------
w = pd.read_csv("/home/claude/ladder/sn/final_project/stage7_investigation/warmup.csv")
fig, ax = plt.subplots(figsize=(W, H))
ax.spines[["top", "right"]].set_visible(False)
ww = w[w.t_s <= 300]
ax.fill_between(ww.t_s, 0, ww.tracked, color=GR, alpha=0.5, label="satellites tracked")
ax.plot(ww.t_s, ww.usable, color=DG, lw=2, label="satellites with a usable orbit")
ax.set_xlim(0, 300); ax.set_ylim(0, 40); ax.set_xlabel("Seconds after logging started (16:44:41)"); ax.set_ylabel("Satellites (G, J, E, C)")
ev = [(6, "6 s: our first\nposition", 24), (28, "28 s: receiver’s\nfirst fix", 36.5), (72, "72 s: 90 % of tracked\nsatellites have an orbit", 30),
      (216, "3.6 min: receiver’s own\nposition better than 3 m", 36.5), (240, "4 min: about 24\nsatellites in use", 31)]
for t, lab, y in ev:
    ax.axvline(t, color=OR, ls="--", lw=1.2); ax.text(t + 3, y, lab, fontsize=14, color="#7A3D06", va="center")
ax.legend(loc="lower right", frameon=False)
fig.tight_layout(); fig.savefig(O + "diag_coldstart.png"); plt.close()

# ---------------- 4. rooftop mechanism ----------------
fig, ax = canvas()
ax.plot([0.3, 6.2], [0.7, 0.7], color="#888", lw=1)
ax.add_patch(Rectangle((1.2, 3.3), 2.2, 0.35, fc="#B3B3B3", ec="#666"))          # roof overhang
ax.add_patch(Rectangle((1.2, 0.7), 0.25, 2.6, fc="#B3B3B3", ec="#666"))
ax.text(2.3, 3.85, "Building rooftop", ha="center", fontsize=11)
ax.add_patch(Rectangle((5.2, 0.7), 0.7, 3.6, fc="#D1D1D1", ec="#666")); ax.text(5.55, 4.5, "Library", ha="center", fontsize=11)
ax.add_patch(Circle((0.7, 5.4), 0.18, fc=MG, ec=DG)); ax.text(0.95, 5.4, "Satellite", va="center", fontsize=11)
rx, ry = 2.8, 1.0
ax.add_patch(FancyBboxPatch((rx - 0.35, ry - 0.15), 0.7, 0.3, boxstyle="round,pad=0.02", fc="#EEEDFE", ec="#534AB7"))
ax.text(rx, ry, "You", ha="center", va="center", fontsize=10)
ax.plot([0.7, 1.53], [5.4, 3.65], color="#888", ls="--", lw=1.5); ax.text(0.2, 4.4, "direct:\nblocked", fontsize=10, color=RD)
ax.plot([0.7, 5.2], [5.4, 3.0], color=OR, lw=2); ax.annotate("", (rx + 0.3, ry + 0.15), (5.2, 3.0), arrowprops=dict(arrowstyle="-|>", color=OR, lw=2))
ax.text(3.7, 4.35, "reflected:\nweaker, longer", fontsize=10, color="#7A3D06")
chain = [("Sky blocked", "satellites 30 → 17"), ("Remaining signals reflected", "C/N₀ 35 → 29 dB-Hz"),
         ("Ranges too long, geometry fine", "PDOP stays ≤ 2.6"), ("Position pulled sideways", "≈ 15 m west, up to 16 m off"),
         ("Filter smooths noise only", "a shared bias remains")]
cx, cw, ch = 7.0, 5.2, 0.82
for i, (t, s) in enumerate(chain):
    y = 5.0 - i * 1.05
    ax.add_patch(FancyBboxPatch((cx, y), cw, ch, boxstyle="round,pad=0.02,rounding_size=0.08", fc="#FCEBDD" if i == 3 else LG, ec=OR if i == 3 else DG, lw=1.3))
    ax.text(cx + 0.2, y + ch - 0.17, t, va="top", fontsize=15, fontweight="bold", color=DG)
    ax.text(cx + 0.2, y + 0.12, s, va="bottom", fontsize=13.5, color="#333")
    if i < 4: arrow(ax, cx + cw / 2, y - 0.01, cx + cw / 2, y - 0.21)
fig.savefig(O + "diag_rooftop.png"); plt.close()

# ---------------- 5. receiver tracking errors ----------------
c = pd.read_csv("/home/claude/fig/c37.csv", parse_dates=["bj"]); g = pd.read_csv("/home/claude/fig/g19.csv", parse_dates=["bj"])
fig, (a1, a2) = plt.subplots(1, 2, figsize=(W, H))
for a in (a1, a2): a.spines[["top", "right"]].set_visible(False)
a1.scatter(c.bj, c.C2I / 1e3, s=10, color=NV)
bad = c[c.C2I < 1e7]; a1.scatter(bad.bj, bad.C2I / 1e3, s=40, color=RD, zorder=3)
a1.set_ylabel("C37 pseudorange (km)"); a1.set_ylim(0, 30000)
a1.set_title("C37: 5 values 60.000 ms × c too short", fontsize=13)
a1.annotate("−17,988 km\n= 60 ms × c\n(3 navigation bits)", (bad.bj.iloc[2], bad.C2I.iloc[2] / 1e3), (bad.bj.iloc[2], 15000),
            fontsize=11, color=RD, ha="center", arrowprops=dict(arrowstyle="-|>", color=RD))
a1.tick_params(axis="x", labelrotation=30, labelsize=9)
a2.scatter(g.bj, g.resid / 1e3, color=OR, s=8)
a2.set_ylabel("G19 residual at our position (km)"); a2.set_title("G19: code and Doppler wrong while weak and low", fontsize=13)
i = g.resid.idxmin(); a2.annotate(f"{g.resid.min():,.0f} m", (g.bj[i], g.resid[i] / 1e3), (g.bj[i] + pd.Timedelta(minutes=4), g.resid[i] / 1e3),
                                  fontsize=11, color=RD, va="center", arrowprops=dict(arrowstyle="-|>", color=RD))
a2.tick_params(axis="x", labelrotation=30, labelsize=9)
import matplotlib.dates as mdates
for a in (a1, a2): a.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
fig.tight_layout(); fig.savefig(O + "diag_receiver.png"); plt.close()
print("ok")
