"""
dual_frequency.py - ionosphere-free pseudorange (Stage 7, replication of the group's dual-frequency test)
=======================================================================================================
The ionosphere delays a signal by I = 40.3 TEC / f^2 (metres): the delay depends on the
FREQUENCY. With two frequencies f1, f2 the first-order delay cancels exactly:

    P_IF = (f1^2 P1 - f2^2 P2) / (f1^2 - f2^2)

The price: the noise of P1 and P2 is multiplied. With independent noise sigma on both,
    sigma_IF = sigma * sqrt(f1^4 + f2^4) / (f1^2 - f2^2)
             = 2.98 sigma (GPS L1/L2),  2.81 sigma (Galileo E1/E5b)
On campus, noise and multipath are larger than the ionosphere error, so this may not pay off.

Signals in Linh's file (RINEX header):
    GPS, QZSS : C1C (L1 C/A, 1575.42 MHz)  +  C2X (L2C, 1227.60 MHz)
    Galileo   : C1X (E1,     1575.42 MHz)  +  C7X (E5b, 1207.14 MHz)
    BeiDou    : not used. The second signal (C7I, B2I) gave residuals of hundreds of km on
                BeiDou-3 satellites in Stage 5 (step 2), so BeiDou is left out as before.

Satellite clock: the GPS broadcast clock refers to the L1/L2 ionosphere-free combination,
and the Galileo I/NAV clock to E1/E5b. So for P_IF NO group delay is applied. Our sat_clock()
subtracts TGD / BGD for single-frequency users, so here we add it back.
"""

import numpy as np

from gnss_constants import C
from rinex_nav import select_ephemeris
from sat_orbit import transmit_time_and_state
from spp import PR_MAX, PR_MIN

SIGNALS = {"G": ("C1C", "C2X", 1575.42e6, 1227.60e6),
           "J": ("C1C", "C2X", 1575.42e6, 1227.60e6),
           "E": ("C1X", "C7X", 1575.42e6, 1207.14e6)}


def noise_factor(f1, f2):
    return np.sqrt(f1 ** 4 + f2 ** 4) / (f1 ** 2 - f2 ** 2)


def prepare_satellites_if(epoch_rows, ephs, t_rx):
    """Like spp.prepare_satellites, but with the ionosphere-free pseudorange.
    Satellites without both signals are skipped. Use with iono=None in solve_epoch."""
    sats = []
    for _, r in epoch_rows.iterrows():
        sat = r["sat"]
        if sat[0] not in SIGNALS:
            continue
        c1, c2, f1, f2 = SIGNALS[sat[0]]
        P1, P2 = r.get(c1), r.get(c2)
        if P1 is None or P2 is None or not (np.isfinite(P1) and np.isfinite(P2)):
            continue
        if not (PR_MIN <= P1 <= PR_MAX) or abs(P1 - P2) > 100.0:    # ionosphere differs by < 100 m
            continue
        eph = select_ephemeris(ephs, sat, t_rx)
        if eph is None:
            continue
        P_if = (f1 ** 2 * P1 - f2 ** 2 * P2) / (f1 ** 2 - f2 ** 2)
        t_tx, pos, dts, _ = transmit_time_and_state(eph, t_rx, P_if)
        dts_if = dts + eph["TGD"]                    # undo the single-frequency group delay
        sats.append({"sat": sat, "group": sat[0], "P": P_if, "pos_tx": pos, "clk_m": dts_if * C,
                     "cn0": r.get("S" + c1[1:]), "t_rx": t_rx, "ura": eph["sv_accuracy"],
                     "eph": eph, "t_tx": t_tx, "doppler": r.get("D" + c1[1:]),
                     "P1": P1, "P2": P2})
    return sats
