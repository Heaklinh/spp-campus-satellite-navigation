"""
rinex_obs.py - a small RINEX 3 observation-file reader
======================================================
Used by every later stage, so it lives in its own module.

RINEX 3 .obs layout (only the parts we need):

  HEADER
    "SYS / # / OBS TYPES" lines list, per constellation, which observations
    are stored and in what order, e.g.
        G    8 C1C L1C D1C S1C C2X L2X D2X S2X
    The code has 3 characters:  type | band | tracking mode
        C = pseudorange (code)  L = carrier phase  D = Doppler  S = signal strength (C/N0)
        1 = L1/E1 band, 2 = L2 (GPS) or B1 (BeiDou), 7 = E5b/B2b ...
        C = C/A code, X = combined pilot+data, I = BeiDou "I" component
    "END OF HEADER" ends the header.

  BODY, one block per epoch:
    > 2026 12 16 08 44 59.0030000  0  2      <- epoch time (GPS time), flag, number of satellites
    G07  21207193.962   111444555.565 ...    <- satellite id, then one 16-character field per obs type
    E14  26703424.824                 ...       (14 chars value + 1 char LLI + 1 char signal strength flag)
                                                 A blank field means "not observed".

Returns a pandas DataFrame with one row per (epoch, satellite) and one column
per observation code. Codes a constellation does not have are NaN.
"""

from datetime import datetime, timedelta

import numpy as np
import pandas as pd

FIELD = 16      # width of one observation field in RINEX 3
VALUE = 14      # the numeric part of the field


def read_header(lines):
    """Return (obs_types per system, index of first body line)."""
    obs_types = {}
    current_sys = None
    for i, line in enumerate(lines):
        label = line[60:].strip()
        if label == "SYS / # / OBS TYPES":
            if line[0] != " ":                      # a new constellation starts
                current_sys = line[0]
                obs_types[current_sys] = []
            # codes sit in columns 7-58, 4 characters each, max 13 per line
            obs_types[current_sys] += line[7:58].split()
        elif label == "END OF HEADER":
            return obs_types, i + 1
    raise ValueError("No END OF HEADER found - is this a RINEX file?")


def parse_value(text):
    text = text.strip()
    return float(text) if text else np.nan


def read_rinex_obs(path, keep_lli=False):
    """keep_lli=True also stores the Loss-of-Lock Indicator of every carrier phase as a
    column 'LLI_<code>' (bit 0 set = possible cycle slip). Needed by the Hatch filter."""
    with open(path) as f:
        lines = f.read().splitlines()

    obs_types, i = read_header(lines)
    rows = []
    while i < len(lines):
        line = lines[i]
        if not line.startswith(">"):
            i += 1
            continue
        # ---- epoch line ----
        # fixed columns (RINEX 3.04 spec): year 2-5, month 7-8, day 10-11, hour 13-14,
        # minute 16-17, seconds 18-28 (F11.7), epoch flag 31, number of satellites 32-34
        year, month, day, hour, minute = (int(x) for x in line[2:18].split())
        sec = float(line[18:29])
        flag, nsat = int(line[31]), int(line[32:35])
        t = datetime(year, month, day, hour, minute) + timedelta(seconds=sec)
        # ---- one line per satellite ----
        for k in range(1, nsat + 1):
            sat_line = lines[i + k]
            sat = sat_line[0:3].replace(" ", "0")   # "G 7" -> "G07"
            row = {"time_gps": t, "sat": sat, "sys": sat[0], "epoch_flag": flag}
            for j, code in enumerate(obs_types.get(sat[0], [])):
                start = 3 + j * FIELD
                row[code] = parse_value(sat_line[start:start + VALUE])
                if keep_lli and code[0] == "L":
                    flag_char = sat_line[start + VALUE:start + VALUE + 1].strip()
                    row["LLI_" + code] = int(flag_char) if flag_char.isdigit() else 0
            rows.append(row)
        i += nsat + 1

    df = pd.DataFrame(rows)
    return df, obs_types
