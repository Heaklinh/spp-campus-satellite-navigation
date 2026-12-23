"""
Stage 6, step 2 - Precision and agreement statistics, and the report figures
===========================================================================
Reads spp_final.csv from step 1.

THE PROBLEM WITH "STANDARD DEVIATION" FOR A WALK
  For a static receiver: std of all positions around their mean = precision.
  For a WALKING receiver the positions spread out because YOU moved, so the std
  of the raw coordinates measures the size of your route, not the quality.
  Three honest alternatives are used here:

  1. STATIC SEGMENT   17:02:16-17:02:58 Linh stood still (NAV-PVT speed < 0.3 m/s).
                      Classic std around the mean, but only 43 s, right after the rooftop.
  2. HIGH-FREQUENCY NOISE  subtract a 11-s centred moving average from our own trajectory.
                      Walking at ~0.9 m/s is smooth over ~10 s, so what remains is mostly
                      epoch-to-epoch measurement noise. Needs NO reference.
  3. AGREEMENT WITH NAV-PVT  ours minus the receiver's own solution: mean (bias),
                      std, RMS. The receiver is NOT ground truth, so this is agreement
                      between two GNSS solutions, not absolute accuracy.
  Plus 4. FORMAL (predicted) precision from least squares: sigma0 x DOP.

Run:
    python3 step2_precision_analysis.py
Outputs: precision_summary.txt and fig6_*.png
"""

import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

STATIC = ("17:02:16", "17:02:58")
ROOFTOP = ("17:01:41", "17:02:02")
WINDOW = 11                      # seconds for the moving average (odd, centred)

lines = []


def say(text=""):
    print(text)
    lines.append(text)


def stats_block(label, d):
    """mean, std, RMS, min, max for E, N, U plus horizontal and 3D."""
    say(f"  {label}  (n = {len(d)})")
    say(f"    {'':4s} {'mean':>8s} {'std':>8s} {'RMS':>8s} {'min':>9s} {'max':>9s}")
    for k in ["E", "N", "U"]:
        v = d[k]
        say(f"    {k:4s} {v.mean():+8.2f} {v.std():8.2f} {np.sqrt((v ** 2).mean()):8.2f} {v.min():+9.2f} {v.max():+9.2f}")
    h = np.hypot(d["E"], d["N"])
    say(f"    horizontal RMS {np.sqrt((h ** 2).mean()):.2f} m, 50% {h.median():.2f} m, 95% {h.quantile(0.95):.2f} m, max {h.max():.2f} m")
    say(f"    3D RMS {np.sqrt((h ** 2 + d['U'] ** 2).mean()):.2f} m")


def main():
    df = pd.read_csv("spp_final.csv", parse_dates=["time_gps", "time_bj"])
    t = df["time_bj"].dt.strftime("%H:%M:%S")
    clean = t >= "16:53:00"               # before 16:53 the G19 outlier dominates (Stage 7)
    say("STAGE 6 - final solution (setting G + fault detection and exclusion)\n")
    say(f"Epochs where FDE excluded at least one satellite: {(df['excluded'].fillna('') != '').sum()}\n")

    # ---------- availability, satellites, DOP ----------
    n_file = 1945
    say("Availability and geometry")
    say(f"  solved epochs {len(df)}/{n_file} ({100 * len(df) / n_file:.1f} %)")
    say(f"  satellites used: min {df['n_sat'].min()}, median {df['n_sat'].median():.0f}, max {df['n_sat'].max()}"
        f"   (GPS+QZSS median {df['n_G'].median():.0f}, Galileo {df['n_E'].median():.0f}, BeiDou {df['n_C'].median():.0f})")
    for k in ["pdop", "hdop", "vdop"]:
        say(f"  {k.upper()}: median {df[k].median():.2f}, 95% {df[k].quantile(0.95):.2f}, max {df[k].max():.2f}")

    # ---------- 1. static segment ----------
    st = df[(t >= STATIC[0]) & (t <= STATIC[1])]
    say("\n1. Static segment " + "-".join(STATIC) + " (std around the segment mean = precision)")
    for k in ["E", "N", "U"]:
        say(f"  {k}: std {st[k].std():.2f} m   (range {st[k].max() - st[k].min():.2f} m)")
    say(f"  horizontal std {np.sqrt(st['E'].var() + st['N'].var()):.2f} m,  3D std "
        f"{np.sqrt(st['E'].var() + st['N'].var() + st['U'].var()):.2f} m")

    # ---------- 2. high-frequency noise ----------
    d = df.set_index("time_bj")[["E", "N", "U"]].asfreq("1s")        # gaps become NaN
    smooth = d.rolling(WINDOW, center=True, min_periods=WINDOW).mean()
    noise = (d - smooth).dropna()
    noise = noise[noise.index.strftime("%H:%M:%S") >= "16:53:00"]
    say(f"\n2. High-frequency noise (position minus {WINDOW}-s moving average), 16:53-17:17, no reference needed")
    for k in ["E", "N", "U"]:
        say(f"  {k}: std {noise[k].std():.2f} m")
    say(f"  horizontal std {np.sqrt(noise['E'].var() + noise['N'].var()):.2f} m")

    # ---------- 3. agreement with NAV-PVT ----------
    # differences in their own table (column names E, N, U), plus what the figures need
    # Only epochs where the receiver itself was confident (hAcc < 5 m). During the cold
    # start NAV-PVT was off by hundreds of metres (Stage 7), and would blame us for that.
    has_ref = df.dropna(subset=["dE"])
    n_poor = int((has_ref["ref_hacc"] >= 5).sum())
    has_ref = has_ref[has_ref["ref_hacc"] < 5]
    say(f"\n(Agreement statistics use receiver hAcc < 5 m only: {n_poor} epochs with a poor reference left out.)")
    ref = pd.DataFrame({"time_bj": has_ref["time_bj"], "E": has_ref["dE"], "N": has_ref["dN"],
                        "U": has_ref["dU"], "ref_E": has_ref["ref_E"], "ref_N": has_ref["ref_N"],
                        "ref_U": has_ref["ref_U"]})
    rt = ref["time_bj"].dt.strftime("%H:%M:%S")
    say("\n3. Agreement with receiver NAV-PVT (ours - NAV-PVT; reference, NOT ground truth)")
    stats_block("all epochs", ref)
    stats_block("16:53-17:17 (after the early-tracking period)", ref[rt >= "16:53:00"])

    # ---------- 4. formal precision ----------
    c = df[clean]
    say("\n4. Formal precision predicted by least squares (sigma0 x DOP), 16:53-17:17, medians")
    say(f"  sigma0 {c['sigma0'].median():.2f} m  ->  horizontal {(c['sigma0'] * c['hdop']).median():.2f} m, "
        f"vertical {(c['sigma0'] * c['vdop']).median():.2f} m")
    say("  (compare with the empirical numbers in 2 and 3)")

    open("precision_summary.txt", "w").write("\n".join(lines) + "\n")

    # ---------- figures ----------
    t0 = pd.Timestamp(df["time_bj"].iloc[0].date())
    shade = lambda ax: (ax.axvspan(t0 + pd.Timedelta(ROOFTOP[0]), t0 + pd.Timedelta(ROOFTOP[1]), color="red", alpha=0.15),
                        ax.axvspan(t0 + pd.Timedelta(STATIC[0]), t0 + pd.Timedelta(STATIC[1]), color="blue", alpha=0.10))
    fmt = mdates.DateFormatter("%H:%M")

    # fig 1: ENU trajectory
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.plot(ref["ref_E"], ref["ref_N"], color="0.6", lw=3, label="receiver NAV-PVT (reference)")
    ax.scatter(df["E"], df["N"], s=3, c="#D85A30", label="our SPP (setting G)")
    ax.scatter(st["E"], st["N"], s=10, c="blue", label="static segment")
    ax.set_xlabel("East (m)"); ax.set_ylabel("North (m)"); ax.set_aspect("equal"); ax.grid(alpha=0.3)
    ax.legend(); ax.set_title("ENU trajectory (origin: receiver's first converged fix)")
    fig.tight_layout(); fig.savefig("fig6_1_trajectory_enu.png", dpi=130)

    # fig 2: coordinates vs time
    fig, axs = plt.subplots(3, 1, figsize=(11, 7), sharex=True)
    for ax, k in zip(axs, ["E", "N", "U"]):
        ax.plot(ref["time_bj"], ref["ref_" + k], color="0.6", lw=2, label="NAV-PVT")
        ax.plot(df["time_bj"], df[k], color="#D85A30", lw=0.7, label="ours")
        ax.set_ylabel(k + " (m)"); ax.grid(alpha=0.3); shade(ax)
    axs[2].set_ylim(-60, 80); axs[0].legend(fontsize=8)
    axs[-1].xaxis.set_major_formatter(fmt); axs[-1].set_xlabel("Beijing time (red: rooftop, blue: standing still)")
    fig.tight_layout(); fig.savefig("fig6_2_coordinates_time.png", dpi=130)

    # fig 3: satellites, DOP, C/N0, residual RMS
    fig, axs = plt.subplots(4, 1, figsize=(11, 9), sharex=True)
    axs[0].stackplot(df["time_bj"], df["n_G"], df["n_E"], df["n_C"], labels=["GPS+QZSS", "Galileo", "BeiDou"], alpha=0.8)
    axs[0].set_ylabel("satellites used"); axs[0].legend(fontsize=8, loc="upper left", ncol=3)
    for k in ["pdop", "hdop", "vdop"]:
        axs[1].plot(df["time_bj"], df[k], lw=0.8, label=k.upper())
    axs[1].set_ylabel("DOP"); axs[1].set_ylim(0, 6); axs[1].legend(fontsize=8, ncol=3)
    axs[2].plot(df["time_bj"], df["cn0_mean"], lw=0.8); axs[2].set_ylabel("mean C/N0 (dB-Hz)")
    axs[3].plot(df["time_bj"], df["sigma0"], lw=0.8); axs[3].set_ylabel("residual RMS (m)"); axs[3].set_yscale("log")
    for ax in axs:
        ax.grid(alpha=0.3); shade(ax)
    axs[-1].xaxis.set_major_formatter(fmt); axs[-1].set_xlabel("Beijing time")
    fig.tight_layout(); fig.savefig("fig6_3_quality_time.png", dpi=130)

    # fig 4: distributions
    late = ref[rt >= "16:53:00"]
    fig, axs = plt.subplots(1, 3, figsize=(13, 4))
    for ax, k in zip(axs, ["E", "N", "U"]):
        ax.hist(late[k], bins=60, color="#7F77DD", alpha=0.8, label="ours - NAV-PVT")
        ax.hist(noise[k], bins=60, color="#1D9E75", alpha=0.6, label=f"noise (minus {WINDOW}-s mean)")
        ax.axvline(0, color="k", lw=0.8); ax.set_xlabel(k + " (m)"); ax.grid(alpha=0.3)
    axs[0].legend(fontsize=8)
    fig.suptitle("Distributions, 16:53-17:17: agreement with the receiver (purple) vs our own noise (green)")
    fig.tight_layout(); fig.savefig("fig6_4_distributions.png", dpi=130)

    # fig 5: horizontal and vertical difference over time
    fig, axs = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    axs[0].plot(ref["time_bj"], np.hypot(ref["E"], ref["N"]), lw=0.7)
    axs[0].set_ylabel("horizontal diff (m)"); axs[0].set_yscale("log")
    axs[1].plot(ref["time_bj"], ref["U"], lw=0.7); axs[1].set_ylabel("Up diff (m)"); axs[1].set_ylim(-80, 120)
    for ax in axs:
        ax.grid(alpha=0.3); shade(ax)
    axs[0].set_title("Ours minus NAV-PVT (receiver hAcc < 5 m only)")
    axs[-1].xaxis.set_major_formatter(fmt); axs[-1].set_xlabel("Beijing time")
    fig.tight_layout(); fig.savefig("fig6_5_difference_time.png", dpi=130)
    say("\nWrote precision_summary.txt and fig6_1 ... fig6_5")


if __name__ == "__main__":
    main()
