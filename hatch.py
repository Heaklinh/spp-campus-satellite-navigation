"""
hatch.py - carrier-smoothed pseudorange, the Hatch filter (lecture Ch. 10.1)
============================================================================
The pseudorange is noisy (about 0.3-3 m) but absolute. The carrier phase is very precise
(millimetres) but has an unknown constant (the integer ambiguity). Their CHANGE from one
second to the next measures the same range change, so phase can smooth the code:

    Ps(n) = P(n)/N  +  (N-1)/N * [ Ps(n-1) + lambda * (L(n) - L(n-1)) ]
    N = number of epochs since the last restart, at most N_MAX

The filter must RESTART when the phase is broken (cycle slip), because a jump in L would
be copied into Ps. Restart when:
    - no phase in this epoch, or a gap in time (more than 1 s since the last value)
    - the receiver sets the Loss-of-Lock Indicator (LLI bit 0) on the phase
    - code and predicted smoothed code disagree by more than MAX_JUMP (an undetected slip)
N_MAX = 100 limits how long the smoothing remembers: code and phase see the ionosphere
with opposite sign, so they drift apart slowly ("code-carrier divergence").

Same settings as the group's HatchFilter (N_MAX 100, MAX_JUMP 15 m), so the results compare.
"""

import numpy as np

from gnss_constants import C, FREQ, PRIMARY_CODE

N_MAX, MAX_JUMP = 100, 15.0


def hatch_smooth(obs, glonass_freq=None):
    """Return (smoothed copy of obs, statistics). obs needs LLI columns (read_rinex_obs(..., keep_lli=True)).
    The primary code column of each system is replaced by the smoothed value; a column
    'hatch_n' holds N for each row (1 = not smoothed)."""
    out = obs.sort_values(["sat", "time_gps"]).copy()
    out["hatch_n"] = 1
    runs = []
    for sat, g in out.groupby("sat"):
        sys_id = sat[0]
        code = PRIMARY_CODE.get(sys_id)
        if code is None or code not in g:
            continue
        phase_col, lli_col = "L" + code[1:], "LLI_L" + code[1:]
        if sys_id == "R":
            if not glonass_freq or sat not in glonass_freq:
                continue
            lam = C / glonass_freq[sat]
        elif sys_id in FREQ:
            lam = C / FREQ[sys_id]
        else:
            continue
        P, L = g[code].to_numpy(), g[phase_col].to_numpy()
        lli = g[lli_col].to_numpy() if lli_col in g else np.zeros(len(g))
        t = (g["time_gps"] - g["time_gps"].iloc[0]).dt.total_seconds().to_numpy()
        Ps, Ns = P.copy(), np.ones(len(g), dtype=int)
        prev, n_run = None, 0
        for k in range(len(g)):
            if not np.isfinite(P[k]) or not np.isfinite(L[k]):
                if n_run: runs.append(n_run)
                prev, n_run = None, 0
                continue
            smoothed, n = P[k], 1
            if prev is not None and abs(t[k] - prev[0] - 1.0) < 0.1 and not (int(lli[k]) & 1):
                predicted = prev[2] + lam * (L[k] - prev[1])
                if abs(P[k] - predicted) < MAX_JUMP:
                    n = min(prev[3] + 1, N_MAX)
                    smoothed = P[k] / n + (n - 1) / n * predicted
            if n == 1 and n_run:
                runs.append(n_run)
                n_run = 0
            n_run += 1
            Ps[k], Ns[k] = smoothed, n
            prev = (t[k], L[k], smoothed, n)
        if n_run: runs.append(n_run)
        out.loc[g.index, code] = Ps
        out.loc[g.index, "hatch_n"] = Ns
    has_code = out.apply(lambda r: PRIMARY_CODE.get(r["sat"][0]) in r and np.isfinite(r[PRIMARY_CODE[r["sat"][0]]])
                         if r["sat"][0] in PRIMARY_CODE else False, axis=1)
    stats = {"pct_smoothed": 100.0 * (out.loc[has_code, "hatch_n"] > 1).mean(),
             "median_run_s": float(np.median(runs)) if runs else 0.0,
             "mean_N": float(out.loc[has_code, "hatch_n"].mean())}
    return out.sort_values(["time_gps", "sat"]), stats
