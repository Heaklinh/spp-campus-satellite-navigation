"""
Stage 2, step 2 - Pseudorange continuity, gaps and jumps
========================================================
Idea: a raw pseudorange is ~20,000 km and changes by hundreds of metres per
second, so a 10 m jump is invisible on a plain plot. We use the Doppler
measurement to PREDICT how much each pseudorange should change in one second,
and look at what is left over:

    predicted change   = -lambda * (D_k + D_(k-1)) / 2 * dt
    rate residual      = (rho_k - rho_(k-1)) - predicted change

The receiver clock drift is inside both rho and D, so it cancels.
If the residual is large, the pseudorange jumped: noise, multipath,
or a receiver event. If ALL satellites jump together, it is the receiver.

Run:
    python3 stage2_continuity.py ../data/rinex_file/zedf9p_campus_20261216_164440.obs

Outputs:
    fig_availability.png   which satellite was tracked when, coloured by C/N0 (gaps = white)
    fig_rate_residual.png  rate residual of every satellite vs time
    rate_residuals.csv     the numbers behind the second plot
"""

import sys
from datetime import timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, "..")
from rinex_obs import read_rinex_obs
from gnss_constants import WAVELENGTH, SYS_NAME, PRIMARY_CODE, LEAP_SECONDS

SYSTEMS = ["G", "E", "C", "J"]            # GLONASS left out (FDMA, see gnss_constants.py)
GPS_TO_BEIJING = timedelta(hours=8) - timedelta(seconds=LEAP_SECONDS)
ROOFTOP = ("17:01:41", "17:02:02")        # Linh walked under a building roof (C/N0 dip)
JUMP_LIMIT_M = 20.0                       # residuals larger than this are flagged


def primary_columns(df):
    """Add pr (m), doppler (Hz), cn0 (dB-Hz) columns using each system's primary code."""
    out = []
    for s, g in df[df["sys"].isin(SYSTEMS)].groupby("sys"):
        code = PRIMARY_CODE[s]                       # e.g. C1C
        g = g.assign(pr=g[code], doppler=g["D" + code[1:]], cn0=g["S" + code[1:]])
        out.append(g[["time_gps", "sat", "sys", "pr", "doppler", "cn0"]])
    return pd.concat(out).dropna(subset=["pr"]).sort_values(["sat", "time_gps"])


def rate_residuals(obs):
    """Pseudorange change minus Doppler-predicted change, per satellite, per second."""
    rows = []
    for sat, g in obs.groupby("sat"):
        lam = WAVELENGTH[sat[0]]
        t = g["time_gps"].to_numpy()
        pr, dop, cn0 = g["pr"].to_numpy(), g["doppler"].to_numpy(), g["cn0"].to_numpy()
        dt = np.diff(t).astype("timedelta64[ms]").astype(float) / 1000.0
        d_pr = np.diff(pr)
        predicted = -lam * 0.5 * (dop[1:] + dop[:-1]) * dt
        resid = d_pr - predicted
        consecutive = np.abs(dt - 1.0) < 0.01         # only compare neighbouring seconds
        for k in np.where(consecutive)[0]:
            rows.append((t[k + 1], sat, resid[k], cn0[k + 1]))
    r = pd.DataFrame(rows, columns=["time_gps", "sat", "resid_m", "cn0"])
    r["time_bj"] = r["time_gps"] + GPS_TO_BEIJING
    return r


def gaps(obs, all_epochs):
    """List tracking gaps: periods inside a satellite's arc where it had no pseudorange."""
    found = []
    idx = {t: i for i, t in enumerate(all_epochs)}
    for sat, g in obs.groupby("sat"):
        i = np.array([idx[t] for t in g["time_gps"]])
        jumps = np.where(np.diff(i) > 1)[0]
        for k in jumps:
            start = all_epochs[i[k] + 1] + GPS_TO_BEIJING
            found.append((sat, start.strftime("%H:%M:%S"), int(i[k + 1] - i[k] - 1)))
    return pd.DataFrame(found, columns=["sat", "gap_start_bj", "missing_epochs"])


def main(obs_path):
    df, _ = read_rinex_obs(obs_path)
    obs = primary_columns(df)
    all_epochs = sorted(df["time_gps"].unique())

    # ---------- check 1: sign convention on one example ----------
    ex = obs[obs["sat"] == obs["sat"].iloc[0]].iloc[:2]
    lam = WAVELENGTH[ex["sat"].iloc[0][0]]
    print(f"Sign check on {ex['sat'].iloc[0]}: pseudorange changed {ex['pr'].diff().iloc[1]:+.2f} m, "
          f"-lambda*D predicts {-lam * ex['doppler'].mean():+.2f} m")

    # ---------- check 2: gaps ----------
    g = gaps(obs, all_epochs)
    print(f"\nSatellites analysed: {obs['sat'].nunique()} ({', '.join(SYS_NAME[s] for s in SYSTEMS)})")
    print(f"Tracking gaps inside arcs: {len(g)}  (total missing satellite-epochs {g['missing_epochs'].sum()})")
    if len(g):
        print("Gap length counts (epochs: number of gaps):", g["missing_epochs"].value_counts().sort_index().to_dict())
        print("Satellites with the most gaps:", g["sat"].value_counts().head(5).to_dict())

    # ---------- check 3: physically impossible pseudoranges ----------
    # A receiver on Earth sees MEO satellites (GPS, Galileo, BeiDou-3 MEO) at roughly
    # 20,000-26,000 km and GEO/IGSO satellites (BeiDou, QZSS) at roughly 36,000-41,000 km.
    # Anything outside 19,000-43,000 km cannot be a real distance.
    bad = obs[(obs["pr"] < 19.0e6) | (obs["pr"] > 43.0e6)]
    print(f"\nPseudoranges outside the physically possible 19,000-43,000 km: {len(bad)}")
    for sat, grp in bad.groupby("sat"):
        print(f"  {sat}: {len(grp)} epochs, {grp['pr'].min()/1e3:,.0f}-{grp['pr'].max()/1e3:,.0f} km, "
              f"Beijing {(grp['time_gps'].min() + GPS_TO_BEIJING).strftime('%H:%M:%S')}"
              f"-{(grp['time_gps'].max() + GPS_TO_BEIJING).strftime('%H:%M:%S')}")

    # ---------- check 4: rate residuals ----------
    r = rate_residuals(obs)
    r.to_csv("rate_residuals.csv", index=False)
    a = r["resid_m"].abs()
    print(f"\nRate residuals: {len(r)} values")
    print(f"  median |resid| {a.median():.2f} m,  95th pct {a.quantile(0.95):.2f} m,  max {a.max():.1f} m")
    print(f"  |resid| > {JUMP_LIMIT_M:.0f} m: {(a > JUMP_LIMIT_M).sum()} values")
    huge = r[a > 1000]
    for _, h in huge.iterrows():
        print(f"  HUGE jump: {h['sat']} at {h['time_bj'].strftime('%H:%M:%S')}: {h['resid_m']:,.1f} m "
              f"= {h['resid_m'] / 299792.458:.4f} ms x speed of light")
    # Does accuracy depend on signal strength?
    bins = pd.cut(r["cn0"], [0, 25, 30, 35, 40, 45, 60])
    print("  95th pct |resid| by C/N0 band:")
    for band, grp in r.groupby(bins, observed=True):
        print(f"    {str(band):12s} n={len(grp):6d}  {grp['resid_m'].abs().quantile(0.95):6.2f} m")
    # Receiver events: many satellites jumping at the same epoch
    big = r[a > JUMP_LIMIT_M].groupby("time_bj")["sat"].count()
    n_sats = r.groupby("time_bj")["sat"].count()
    common = big[big >= 0.5 * n_sats.reindex(big.index)]
    print(f"  epochs where >= half of the satellites jumped together: {len(common)}"
          + (f"  -> {[t.strftime('%H:%M:%S') for t in common.index]}" if len(common) else ""))

    # ---------- figure 1: availability ----------
    sats = sorted(obs["sat"].unique(), key=lambda s: (SYSTEMS.index(s[0]), s))
    obs = obs.assign(time_bj=obs["time_gps"] + GPS_TO_BEIJING, row=obs["sat"].map({s: i for i, s in enumerate(sats)}))
    fig, ax = plt.subplots(figsize=(11, 8))
    sc = ax.scatter(obs["time_bj"], obs["row"], c=obs["cn0"], s=2, marker="s", cmap="viridis", vmin=15, vmax=50)
    ax.set_yticks(range(len(sats)))
    ax.set_yticklabels(sats, fontsize=7)
    ax.invert_yaxis()
    t0 = pd.Timestamp(obs["time_bj"].iloc[0].date())
    ax.axvspan(t0 + pd.Timedelta(ROOFTOP[0]), t0 + pd.Timedelta(ROOFTOP[1]), color="red", alpha=0.15, label="under rooftop")
    fig.colorbar(sc, ax=ax, label="C/N0 (dB-Hz)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.set_xlabel("Beijing time, 16 Dec 2026")
    ax.set_title("When each satellite had a pseudorange (white = not tracked)")
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig("fig_availability.png", dpi=130)

    # ---------- figure 2: rate residuals ----------
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.scatter(r["time_bj"], r["resid_m"], s=2, c=r["cn0"], cmap="viridis", vmin=15, vmax=50)
    ax.axhline(JUMP_LIMIT_M, color="red", ls="--", lw=0.8)
    ax.axhline(-JUMP_LIMIT_M, color="red", ls="--", lw=0.8, label=f"±{JUMP_LIMIT_M:.0f} m flag")
    ax.axvspan(t0 + pd.Timedelta(ROOFTOP[0]), t0 + pd.Timedelta(ROOFTOP[1]), color="red", alpha=0.15, label="under rooftop")
    ax.set_ylim(-60, 60)
    ax.set_ylabel("pseudorange change minus\nDoppler prediction (m)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.set_xlabel("Beijing time, 16 Dec 2026  (colour = C/N0, values beyond ±60 m are off the plot)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig("fig_rate_residual.png", dpi=130)
    print("\nWrote fig_availability.png, fig_rate_residual.png, rate_residuals.csv")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 stage2_continuity.py <file.obs>")
    main(sys.argv[1])
