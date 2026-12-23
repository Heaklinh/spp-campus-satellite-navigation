"""
Stage 2, step 1 - Load the observations and look at satellite visibility and C/N0
=================================================================================
Run:
    python3 stage2_visibility.py ../data/rinex_file/zedf9p_campus_20261216_164440.obs

Outputs (in this folder):
    fig_sat_count.png   number of satellites with a usable pseudorange, per constellation, vs time
    fig_cn0.png         C/N0 of every satellite vs time, with the median per epoch
"""

import sys
from datetime import timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

sys.path.insert(0, "..")                    # so we can import rinex_obs.py from final_project/
from rinex_obs import read_rinex_obs

SYS_NAME = {"G": "GPS", "R": "GLONASS", "E": "Galileo", "C": "BeiDou", "J": "QZSS", "S": "SBAS"}

# The "first-frequency" pseudorange and C/N0 code for each constellation in YOUR file.
# BeiDou B1I is called "2I" in RINEX 3 (band 2 = B1), which surprises most people.
PRIMARY_CODE = {"G": "C1C", "R": "C1C", "E": "C1X", "C": "C2I", "J": "C1C", "S": "C1C"}
PRIMARY_CN0 = {s: "S" + c[1:] for s, c in PRIMARY_CODE.items()}

# RINEX epochs are in GPS time. GPS time is ahead of UTC by the leap seconds (18 s),
# and Beijing time is UTC + 8 h.
LEAP_SECONDS = 18
GPS_TO_BEIJING = timedelta(hours=8) - timedelta(seconds=LEAP_SECONDS)


def main(obs_path):
    df, obs_types = read_rinex_obs(obs_path)
    df["time_bj"] = df["time_gps"] + GPS_TO_BEIJING

    # Pick the primary pseudorange and C/N0 for each row according to its constellation
    df["pr_m"] = df.apply(lambda r: r.get(PRIMARY_CODE[r["sys"]]), axis=1)
    df["cn0"] = df.apply(lambda r: r.get(PRIMARY_CN0[r["sys"]]), axis=1)
    usable = df.dropna(subset=["pr_m"])

    # ---------- text summary ----------
    epochs = df["time_gps"].drop_duplicates().sort_values()
    steps = epochs.diff().dt.total_seconds().round(3).value_counts()
    print("Observation types per constellation:")
    for s, codes in obs_types.items():
        print(f"  {SYS_NAME.get(s, s):8s} {' '.join(codes)}")
    print(f"\nEpochs: {len(epochs)}   first {epochs.iloc[0]}   last {epochs.iloc[-1]}  (GPS time)")
    print(f"Epoch spacing (s): {steps.to_dict()}")
    print(f"Rows (epoch x satellite): {len(df)},  with a primary pseudorange: {len(usable)}")

    count = usable.groupby(["time_bj", "sys"])["sat"].nunique().unstack(fill_value=0)
    count = count.reindex(sorted(df["time_bj"].unique()), fill_value=0)
    print("\nSatellites with a primary pseudorange per epoch:")
    for s in count.columns:
        c = count[s]
        print(f"  {SYS_NAME[s]:8s} min {c.min():2d}  median {int(c.median()):2d}  max {c.max():2d}   "
              f"epochs with < 4: {(c < 4).sum()}")
    total = count.sum(axis=1)
    print(f"  {'ALL':8s} min {total.min():2d}  median {int(total.median()):2d}  max {total.max():2d}")

    print("\nPrimary-signal C/N0 (dB-Hz) per constellation:")
    for s, g in usable.groupby("sys"):
        print(f"  {SYS_NAME[s]:8s} mean {g['cn0'].mean():5.1f}   10th pct {g['cn0'].quantile(0.1):5.1f}   "
              f"90th pct {g['cn0'].quantile(0.9):5.1f}")

    # ---------- figure 1: satellite count ----------
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for s in ["G", "E", "C", "R", "J", "S"]:
        if s in count:
            ax.plot(count.index, count[s], lw=1, label=SYS_NAME[s])
    ax.plot(count.index, total, "k", lw=1.5, label="all")
    ax.axhline(4, color="red", ls="--", lw=0.8, label="4 = minimum for one system")
    ax.set_ylabel("satellites with pseudorange")
    ax.set_xlabel("Beijing time, 16 Dec 2026")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.legend(ncol=4, fontsize=8)
    ax.grid(alpha=0.3)
    ax.set_title("How many satellites the receiver could measure")
    fig.tight_layout()
    fig.savefig("fig_sat_count.png", dpi=130)

    # ---------- figure 2: C/N0 ----------
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.scatter(usable["time_bj"], usable["cn0"], s=1, c="0.7", label="each satellite")
    med = usable.groupby("time_bj")["cn0"].median()
    ax.plot(med.index, med.values, "k", lw=1, label="median over satellites")
    ax.set_ylabel("C/N0 (dB-Hz)")
    ax.set_xlabel("Beijing time, 16 Dec 2026")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    ax.set_title("Signal strength of the first-frequency signal")
    fig.tight_layout()
    fig.savefig("fig_cn0.png", dpi=130)
    print("\nWrote fig_sat_count.png and fig_cn0.png")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 stage2_visibility.py <file.obs>")
    main(sys.argv[1])
