# Group 5: Single point positioning on campus

SYSU Satellite Navigation final project, Dec 2026.
Our own SPP implementation (Python) on a 32-minute ZED-F9P walk around the Haizhu campus.

## What is here

| Path | Contents |
|---|---|
| `data/zedf9p_campus_20261216_164440.ubx` | Raw receiver recording (UBX) |
| `data/rinex_file/` | RINEX 3.04 obs + nav from RTKLIB convbin, receiver NAV-PVT reference |
| `*.py` | Shared modules: RINEX/UBX readers, orbits, atmosphere, SPP, EKF, GLONASS, dual frequency, Hatch, ZUPT |
| `stage1_data_check` … `stage7_investigation` | Step-by-step scripts and results, in the order we built them |
| `.check/` | RTKLIB comparison |
| `presentation/` | Slides and the scripts that made the figures |
| `PROJECT_LOG.md` | What we did, why, and every result |

## How to run

Python 3 with `numpy`, `pandas` and `matplotlib`:

```bash
pip install numpy pandas matplotlib
cd stage4_spp
python step3_all_epochs.py
```

Run each script from inside its own stage folder: the scripts read the data with the relative path `../data/`.

## Main results

- Agrees with RTKLIB within 1.8 cm (95 %) using the same settings
- 95 % horizontal difference to the receiver: 21.0 m (GPS only) → 3.75 m (EKF + Doppler + 30 dB-Hz mask)
