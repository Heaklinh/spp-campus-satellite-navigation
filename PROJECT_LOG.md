# SPP Final Project - Running Log

Project folder: `Satellite Navigation/final_project`
Raw data: `../zedf9p_campus_20261216_164440.ubx` (10.32 MB, ZED-F9P via Raspberry Pi Zero)
RINEX (converted with RTKLIB-EX convbin 2.5.1, RINEX 3.04): `../rinex_file/*.obs, *.nav, *.sbs`

## Stage status

| Stage | Status |
|---|---|
| 1. Hardware and collected data | Done (21 Dec 2026). Route confirmed on map by Linh. F9P connected to Pi Zero by USB. Logging command unknown |
| 2. Inspect raw data | Done 21 Dec 2026. Step 1 (visibility, C/N0) and step 2 (`stage2_continuity.py`) run by Linh, outputs match tests |
| 3. SPP mathematics | Done 21 Dec 2026 (3A observation equation, 3B satellite orbit/clock, 3C linearisation, least squares, DOP) |
| 4. Implement SPP | Done 22 Dec 2026 (Linh's multi-GNSS output matches). Step 1 done (elevations within 0.6 deg of NAV-SAT). Step 2 done (Linh's rooftop output matches; Up about +33 to +38 m without atmosphere). Step 3 done (Linh's output matches: 1927/1945 epochs, horizontal median 5.4 m). Step 4 (`step4_multignss.py`: GPS+QZSS+Galileo+BeiDou with one clock per system) handed to Linh 21 Dec 2026. Tested: 1939/1945 epochs, median 25 satellites, PDOP 1.15; after 16:53 Up std 14.9 -> 9.6 m and max horizontal 50.9 -> 29.3 m vs GPS-only; ISB_E -1.7 +- 3.1 m, ISB_C +7.3 +- 1.6 m (stable) |
| 5. Error corrections | Done 22 Dec 2026 (Linh's output matches). FINAL CONFIG = G: multi-GNSS + Klobuchar + Saastamoinen + 10 deg mask + C/N0 weighting. Evidence: residuals by C/N0 in setting D, mean +3.6 m at <= 25 dB-Hz vs -0.2 to -0.8 m above 30 (weak signals systematically too long = multipath/NLOS, so weighting reduces a bias). Mask removed only 0.27 sats/epoch (95% of used sats above 14.4 deg: low sky already blocked by buildings, trees, body). Remaining +2.9 m Up: residual iono (Klobuchar ~50%, equatorial anomaly, ~17:00 local), wet tropo, multipath, NAV-PVT error. Optional Stage 7 test: dual-frequency iono measurement vs Klobuchar. Earlier notes: `atmosphere.py` (Klobuchar, Saastamoinen), mask + weighting options in `spp.py`, comparison `stage5_corrections/step1_corrections.py` handed to Linh 22 Dec 2026. Tested 16:53-17:17 multi-GNSS: Up mean A none +28.6, B iono +19.3, C tropo +19.6, D both +10.3, G (+mask 10, C/N0 weighting) +2.9 m; Up std 9.6 -> 4.9 m; horizontal 95th 18.7 -> 6.5 m; residual RMS A 4.48 -> D 3.96 m. Mean slant iono 7.3 m, tropo 4.5 m. Stage 4 outputs unchanged with options off (regression check) |
| 5b. Dual-frequency iono check | `stage5_corrections/step2_dual_frequency.py` handed to Linh 22 Dec 2026. GPS+QZSS+Galileo only (BeiDou B2 excluded: only BeiDou-2 broadcasts B2I; BeiDou-3 B2 values gave IF residuals of hundreds of km). Position domain, same 14 dual-freq satellites, 16:53-17:17: Up mean no iono +10.9 m, Klobuchar +2.2 m, iono-free +0.9 m (Up std 6.4 vs 12.9 m: IF noise amplified about 2x). So Klobuchar removed about 88% of the ionosphere's height effect, and residual iono explains only about 1.2 m of the remaining height bias. Measurement domain (geometry-free) INCONCLUSIVE: per-satellite means of (measured - Klobuchar) spread 11-13 m within a system, so satellite code biases (GPS TGD is for P(Y), not C/A-L2C) and multipath dominate. Would need published DCB products and carrier-phase levelling. |
| 6. Trajectory analysis | In progress: `stage6_analysis/step1_final_solution.py` (setting G, spp_final.csv, route_map_final.html) and `step2_precision_analysis.py` (precision_summary.txt, fig6_1..5) handed to Linh 23 Dec 2026. Tested: 1939/1945 solved, median 24 sats, PDOP 1.17 / HDOP 0.61 / VDOP 0.99. Static segment 17:02:16-17:02:58 (NAV-PVT speed < 0.3 m/s, right after rooftop): horizontal std 4.1 m, Up std 7.5 m. High-frequency noise (minus 11-s moving mean, 16:53+): horizontal 1.16 m, Up 1.91 m. Agreement with NAV-PVT 16:53+: E -0.5 +- 2.8, N +0.7 +- 2.2, U +2.9 +- 4.9 m; horizontal RMS 3.7 m, 95% 6.5 m; 3D RMS 6.8 m. Formal sigma0 x DOP: horizontal 3.1 m, vertical 5.1 m (matches agreement std). Noise << agreement: errors are time-correlated (multipath, atmosphere), not white noise. Median walking speed 0.9 m/s. Linh (23 Dec): stopped after the rooftop, remembers about 5 min, next to the school library (tall building) and tall trees. Data (NAV-PVT Doppler speed AND our SPP positions, independently) show only about 45-50 s stationary (17:02:10-17:02:58), then steady walking 25-30 m per 30 s from 17:04; no other stop >= 20 s in the whole recording. Report wording: "a stationary period of about 45 s". Static precision (4.1 m horizontal, 7.5 m Up std, about 21 satellites, C/N0 35-37) = environment-limited precision next to the library. Grey diagonal in the ENU plot near (25,-60)-(110,-130) is the receiver's own cold-start convergence, not a real path |
| 7. Unexpected phenomena | Done 23 Dec 2026 (Linh's output matches). Phenomena summary table below. Stage 6 re-run with final solution G + FDE. Details: FDE (`spp.solve_epoch_fde`: chi-square global test with calibrated variance factor + leave-one-out exclusion) and `stage7_investigation/step1_outlier_detection.py` handed to Linh 23 Dec 2026. Findings: (a) G19 is already removed by the 10 deg mask in setting G (it was below 10 deg at 16:48). (b) Variance factor = median WSSR/dof 16:53+ = 3.05, i.e. real errors 1.75x the C/N0 weights; without calibration the test fired in 72% of epochs. (c) 62 epochs where NAV-PVT itself had hAcc >= 5 m (cold start) caused most of the earlier "800 m" differences: the reference was wrong, not us. Comparisons now use receiver hAcc < 5 m only. Stage 6 "all epochs" statistics must be re-quoted with this filter. (d) With FDE, 16:45-16:53: max horizontal 52.2 -> 21.0 m, Up std 12.0 -> 7.8 m, max |Up| 83 -> 24 m. 16:53-17:17: horizontal 95% 6.49 -> 5.40 m, Up std 4.86 -> 4.48 m, Up mean +2.90 -> +2.43 m, but max horizontal 24.8 -> 27.5 m (one exclusion made one epoch worse). Test failed in 12.1% of epochs, 6 still failing after exclusion. Most excluded: G22 46, C38 46, G02 37, E16 32 (all 16:46:55-16:51:59, new early-tracking culprit like G19), G17 28. Replays: 16:47:32 E16 +47.8 m (WSSR 720 -> 30.6 without E16, next best 503), 16:51:30 G22 +194.5 m (WSSR 5089 -> 73). |
| 8. Report and presentation | Not started |

## Stage 1 findings (from `stage1_data_check/ubx_inventory.py`)

- Messages logged: RXM-RAWX (1945), RXM-SFRBX (32975), NAV-PVT (1946), NAV-SAT (1946). Zero checksum failures.
- Duration 32.4 min (requirement: > 10 min). 1 Hz, no missing epochs.
- GPS time of week 290699 to 292643 s, 16 Dec 2026, 08:44:59 to 09:17:23 GPS time. Leap seconds 18.
- Constellations with raw measurements: GPS (10 sats), GLONASS (8), Galileo (12), BeiDou (12), QZSS (3), SBAS (3).
- Dual frequency: GPS L1C/A + L2C, Galileo E1 + E5b, BeiDou B1I + B2I, GLONASS L1OF + L2OF, QZSS L1C/A + L2C.
- Ephemeris: every GPS satellite in the obs file has a broadcast ephemeris in the nav file.
- Klobuchar parameters (GPSA/GPSB) present in the nav header.
- Receiver's own solution (NAV-PVT): moving trajectory, about 2.0 km path, up to 715 m from start.

## Experiment notes (from Linh, 21 Dec 2026)

- Walked, antenna held in hand.
- Start: near the second building, SYSU Haizhu (South) campus. Route passed tall buildings and tree-covered paths.
- Route drawn from NAV-PVT: `stage1_data_check/route_map.html`, `route_enu.png`, `navpvt_reference.csv` (script `plot_route.py`).
- First 3D fix 16:45:08, last 17:17:05 Beijing time. Path heads north about 200 m, then generally south to about 700 m south of the start.
- Receiver hAcc: amber (2-5 m) on the northbound leg around 16:47-16:50 and at 17:01:48-17:02:13 (under the building rooftop). Everything else green (< 2 m) after convergence.

## Open questions / unexpected phenomena to investigate later

1. Cold start: no fix for the first 28 s, first 40 fixes (to about 66 s) have hAcc > 10 m, first height -134.6 m vs median 11.7 m later. On the map the first fixes scatter up to about 100 m south-east before converging, so the plotted "start" triangle is NOT the real start point.
2. Epochs with only 2 measurements at the start (receiver still acquiring).
3. 190 epochs with receiver hAcc > 3 m. Where on the route?
4. EXPLAINED (Linh, 21 Dec): walked under a building rooftop, the only path there. C/N0 dip 17:01:41-17:02:02 Beijing (22 s, median down to 23 dB-Hz) at about lat 23.10105, lon 113.29461. Receiver kept using 28-32 satellites. Receiver hAcc rose from 1.3 m to 2.7 m (peak 17:02:00), PDOP rose from about 1.0 to 1.6. hAcc stayed above 2 m until 17:02:13, about 11 s after the signals recovered (receiver filter lag, to verify). The amber section on the route map is this event (17:01:48-17:02:13), not 17:04 as first read from the plot labels. To test in Stage 7: does our SPP get worse here, and is it mostly weak/reflected signals or geometry?
5. C/N0 drop in the last 14 s (17:16:52-17:17:05, median down to 26) at the end point lat 23.09738, lon 113.29576. Did she walk under cover/indoors at the end?
6. GPS alone dropped below 4 satellites at 16:47:16-16:47:29 (after cold start) while the total stayed high. Example of why multi-GNSS helps.
7. Galileo has the lowest mean C/N0 (33.9). Some Galileo satellites (E03, E08, E10, E32) average 28-30 dB-Hz. Hypothesis: low elevation. Check with NAV-SAT elevations, not assumed.
9. BeiDou C37: 5 epochs (16:46:56-16:49:29 Beijing) with pseudorange about 6,070 km instead of about 24,080 km. Jump is exactly 60.000 ms x c. Physically impossible. Evidence it is the RECEIVER: the bad value is already in UBX RXM-RAWX prMes (not convbin, not our code). At the jump, lock time reset to 0 ms (re-acquisition), prStdev went from 0.32 m to 5-20 m, trkStat still had prValid set. C37 has NO broadcast ephemeris in the nav file and NAV-SAT shows the receiver never used it (svUsed = 0 all session). Likely cause (hypothesis): after re-acquiring, the receiver had not decoded C37's own time stamp and set the whole-millisecond / bit count wrong by 60 ms (3 B1I navigation bits of 20 ms). Lesson: prValid alone is not enough. SPP must reject pseudoranges outside 19,000-43,000 km.
10. Satellites lost at the rooftop and slow to come back (G03, G08, E16, C25 among others; E16 missing for several minutes). Reacquisition delay extends the rooftop effect beyond 22 s.
11. Rate residual (code change minus Doppler prediction) 95th percentile grows from 1.6 m (C/N0 > 45) to 8-9 m (C/N0 < 30). No epoch where half the satellites jumped together, so no receiver clock jumps.
12. GPS-only SPP (Stage 4 step 3, no atmosphere): errors of hundreds of metres, up to about 1 km, only in 16:45-16:53. Residual RMS spikes to 600 m at 16:49:06. Evaluating every satellite at the receiver's NAV-PVT position: all fit within a few metres EXCEPT G19 (-939 m at 16:48:18, -2,083 m at 16:49:06, growing about -24 m/s). G19 Doppler also disagrees with its orbit by -5 to -7 m/s (others < 1 m/s). At 17:01:50 G19 fits (+0.1 m/s, +9 m residual) with the SAME ephemeris, so the ephemeris is fine and G19's early MEASUREMENTS are wrong. G19 was weak then (C/N0 22-26). Hypothesis: false lock / tracking not yet settled on a weak signal. Not caught by the Stage 2 rate check because code and Doppler are wrong together. Least squares smeared G19's error over ALL residuals, so at 16:48:18 the largest residual was G07, not G19. Needs a proper outlier test in Stage 7 (e.g. leave-one-out), not "drop the largest residual".
13. 16:45-16:47: only 4-5 GPS satellites, PDOP 6-12, no redundancy, Up errors 500-1000 m. To investigate in Stage 7 (G19 involved? geometry?).
14. Receiver clock drift from Doppler: about 108-110 m/s (0.36 microseconds per second), consistent with the SPP clock estimate changing 112 m/s between 16:55:00 and 17:01:50.
8. Median C/N0 low (about 30-35) 16:45-16:48:30, then jumps to about 43. Location of the change to be checked on the map.

## 23 Dec 2026 (later): RTKLIB check, two bugs fixed, Kalman filter

Group deck (Group 5, Linh = Speaker 3, analysis) received. Same .ubx; their pipeline: own UBX decoder, GPS+BeiDou only, 15 deg mask, 30 dB-Hz C/N0 mask, RAIM, EKF+Doppler+ZUPT, RTKLIB check 8 cm.

RTKLIB check (`stage7_investigation/step2_rtklib_check.py`, RTKLIB-EX rnx2rtkp built from Linh's source, configs in rtklib_check/):
- With our own weights: median 56 cm horizontal difference (weights differ: RTKLIB adds URA, 0.5*Klobuchar, tropo model error, 0.9^2(1+1/sin el)).
- With RTKLIB's variance model copied into our code (`spp.rtklib_variance`, check only): GPS only identical to 0.5 mm (1927 epochs); GPS+QZSS+Galileo+BeiDou median 0.0 cm, 95% 1.8 cm, max 7.7 cm (1939 epochs). Implementation verified for all four systems.
- BUG 1 found: QZSS was never used. All QZSS ephemerides have health = 1; bit 0 is the L6 (ex-LEX) health only. Fixed in `rinex_nav.select_ephemeris` (mask 0xFE, as RTKLIB satexclude).
- BUG 2 / model difference: RTKLIB-EX estimates a separate GPS-QZSS clock offset (QZSDT). QZSS now has its own clock unknown (`spp.CLOCK_GROUP`). Our estimate: ISB_J -0.94 +- 2.40 m, ISB_E -2.99 +- 1.71 m, ISB_C +6.27 +- 1.11 m (16:53+).
- Robustness fix: Saastamoinen returns 0 outside -100 m .. 10 km height (estimate passes through ~40 km during convergence; RTKLIB has the same guard).
- New variance factor 2.84.

Final WLS (setting G + FDE, QZSS used, 27 sats median) re-run in Stage 6: 16:53+ horizontal RMS 3.61 m, 95% 5.16 m, Up +2.46 +- 4.52 m; noise 1.17 m horizontal; stop std 1.89 m horizontal / 4.86 m Up; formal 2.94 / 4.84 m. With group-deck filter (hAcc < 3 m): H median 1.87, 95% 5.42, V95 10.44, STD E/N/U 2.7/2.2/4.6.

Kalman filter (`final_project/ekf.py`, `stage7_investigation/step3_kalman_filter.py`): 11 states (r, v, clock, drift, 3 ISBs), constant velocity, pseudorange + Doppler, C/N0 weights x 2.84, 4-sigma innovation gate. Results (hAcc < 3 m):
| solution | H med | H 95% | V 95% | curve H med / max | stop std E/U | roughness m/s^2 |
| WLS + FDE | 1.87 | 5.42 | 10.44 | 3.81 / 28.0 | 1.51 / 4.86 | 4.20 |
| EKF PR only | 1.77 | 4.81 | 7.80 | 3.23 / 23.0 | 0.70 / 3.26 | 1.62 |
| EKF + Doppler | 1.58 | 4.00 | 5.51 | 2.96 / 16.4 | 0.46 / 0.47 | 0.48 |
Group deck best (EKF+Doppler+ZUPT, GPS+BDS): 1.79 / 4.6 / 8.5, stop 1.1/1.3, roughness 0.49.
Under the rooftop, ALL our solutions (incl. EKF) run ~15 m west of NAV-PVT: biased signals cannot be filtered away (which track is right is unknown).

## 23 Dec 2026 (latest): group repo reproduced, improvement ladder, best model

Group repo https://github.com/OpenStella/gnss-spp-python (numpy only, own UBX decoder, GPS+BDS):
- data/campus.ubx is byte-identical to Linh's file (MD5 8b1720502ac8a2bbcbfd67336c8234f9).
- main.py reproduces every number in their deck (e.g. EKF+Doppler 4.6 / 8.5 m; Hatch 7.2 vs 7.1 m = no gain; ZUPT 4.6 vs 4.6 m 95% = no gain at 95 %).
- tests/check_decoder.py passes: 32,435 measurements within 0.5 mm, 32 orbits identical to convbin.
- Note: their "solved %" is 88-99 % (they drop epochs), ours 99.1-99.7 %, so 95 % values are on slightly different epoch sets.

RTKLIB repeats of their methods 5 and 6 on OUR four-system setup (`step5_rtklib_experiments.py`, RTKLIB default weights, no RAIM): G+J+E+C L1 20.8 / 33.5 m; + GLONASS 23.0 / 41.3 m (worse); G+J+E L1 21.4 / 33.2 m vs ionosphere-free 25.3 / 43.6 m, 96.4 % solved (worse). Same conclusions as the group.

Improvement ladder (`step4_improvement_ladder.py`, our verified code, hAcc < 3 m, H95 / V95 in m):
1 GPS, 15 deg, elevation weights 21.0 / 42.2 | 2 + BeiDou 19.3 / 33.7 | 3 + Galileo + QZSS 19.1 / 33.8 | 4 10 deg mask 19.2 / 34.4 | 5 C/N0 weighting 6.8 / 12.2 | 6 + FDE 5.4 / 10.4 | 7 EKF PR 4.8 / 7.8 | 8 EKF + Doppler 4.0 / 5.5.
Side: without Klobuchar 5.6 / 18.5; without troposphere 5.6 / 16.6; group's 30 dB-Hz mask + FDE (elev. weights) 5.6 / 10.3; mask + C/N0 weights + FDE 5.1 / 9.0; GPS+BDS only in step 6: 5.8 / 11.7; GPS+BDS only in step 8: 4.2 / 6.7; BEST: step 8 + 30 dB-Hz mask 3.75 / 4.25 (median H 1.57 m).
Lessons: C/N0 handling (weighting or mask) is by far the largest gain; Galileo+QZSS adds about 7 % H / 11-17 % V in the final setups; combining mask and weighting is best; atmosphere matters mostly for height.
Caveat: our step 2 uses our elevation weights, not the group's exact weighting, so it is not identical to their 9.9 m baseline.

## FINAL SOLUTION (23 Dec 2026): setting G + FDE (variance factor 3.05 -> 2.84 after QZSS fixes)

Stage 6 re-run with it (receiver hAcc < 5 m filter, 62 poor-reference epochs left out):
- 1939/1945 epochs (99.7 %), median 24 sats, PDOP 1.17, HDOP 0.61, VDOP 1.00. FDE excluded >= 1 satellite in 234 epochs.
- High-frequency noise 16:53+: horizontal 1.18 m, Up 1.98 m.
- Static segment (library): horizontal std 2.11 m (was 4.11 without FDE), Up 5.15 m (was 7.52).
- Agreement with NAV-PVT, all epochs: horizontal RMS 3.82 m, 95% 6.78 m; Up mean +1.53, std 5.64, RMS 5.84 m; 3D RMS 6.98 m.
- Agreement 16:53-17:17: E -0.29 +- 2.66, N +0.81 +- 2.28, U +2.43 +- 4.48 m; horizontal RMS 3.60 m, 95% 5.40 m; 3D RMS 6.24 m.
- Formal sigma0 x DOP: horizontal 3.10 m, vertical 5.04 m.

## Phenomena summary (core of the discussion section)

| # | Phenomenon | Category | Evidence | Mitigation | Remaining limitation |
|---|---|---|---|---|---|
| 1 | Cold start: no fix 28 s, NAV-PVT off by 100s of m to km | Receiver | NAV-PVT hAcc up to 4.5 km, first height -134.6 m | Ignore reference when hAcc >= 5 m (62 epochs) | No reference for the first minutes |
| 2 | C37 pseudorange 6,070 km (exactly 60 ms short) | Receiver | Bad value already in RAWX; lock time reset to 0; prStdev 0.32 -> 5-20 m | Plausibility check 19,000-43,000 km | prValid flag not trustworthy alone |
| 3 | G19 wrong by -939 to -2,083 m, growing | Receiver/early tracking (weak, low) | Code AND Doppler disagree with orbit (-5 to -7 m/s); same ephemeris fine at 17:01 | 10 deg mask removes it; FDE would too | Mechanism (false lock) not proven |
| 4 | E16 (+48 m) and G22 (+195 m) outliers | Early tracking / multipath | Leave-one-out WSSR 720 -> 31, 5089 -> 73 | FDE | FDE once made an epoch worse (max horiz 24.8 -> 27.5 m) |
| 5 | Rooftop 17:01:41-17:02:02: C/N0 to 23, accuracy degraded | Environment | All satellites weaker at once, PDOP fine (1.0 -> 1.6), residual RMS doubled | C/N0 weighting, FDE | Cannot model blocked/reflected signals |
| 6 | Satellites lost minutes after the rooftop | Receiver reacquisition | G03 ~2 min, E16 ~5 min gaps | Multi-GNSS keeps enough satellites | - |
| 7 | Height +28.6 m too high without atmosphere | Theoretical error | Iono and tropo each ~9 m; residual RMS 4.48 -> 3.96 m | Klobuchar + Saastamoinen -> +10.3 m | Dual-freq: Klobuchar left ~1.2 m of height effect |
| 8 | Weak signals systematically too long (+3.6 m at <= 25 dB-Hz) | Environment (multipath/NLOS) | Residuals by C/N0 band | C/N0 weighting: Up +10.3 -> +2.9 m, std 9.9 -> 4.9 m | Weights 1.75x optimistic (variance factor 3.05) |
| 9 | Standing still next to the library: worse than walking noise | Environment | Static std 2.1 m horiz vs 1.2 m noise | FDE (4.1 -> 2.1 m) | Short window, time-correlated errors |
| 10 | Noise << agreement (1.2 m vs 3.6 m) | Error character | Detrended noise vs NAV-PVT differences | - | Errors time-correlated, averaging does not help |
| 11 | GPS alone < 4 sats 16:47:16-29 | Environment/geometry | Stage 2 counts | Multi-GNSS (99.1 -> 99.7 % solved) | - |
| 12 | BeiDou-3 B2 values unusable; geometry-free iono inconclusive | Receiver/hardware biases | IF residuals 100s of km; satellite mean spread 11-13 m | Excluded BeiDou from dual-freq check | Needs DCB products and carrier smoothing |
| 13 | Comparing against a poor reference inflates "errors" | Data processing | 62 epochs with NAV-PVT hAcc >= 5 m | Filter on reference hAcc | NAV-PVT is never ground truth |

## Design rules for the SPP code, from Stage 2 evidence

1. Reject pseudoranges outside 19,000-43,000 km (C37 case).
2. Skip satellites with no broadcast ephemeris (C37 and a few others never got one).
3. Solve each epoch independently, so tracking gaps (1535 of them, mostly 1 s) need no special handling.
4. Expect noisier pseudoranges at low C/N0: 95th pct rate residual 1.6 m at > 45 dB-Hz vs 8-9 m below 30 dB-Hz. Candidate for C/N0 weighting in Stage 5.
5. Jumps of 20-50 m pass the plausibility check, so a residual-based outlier test after least squares is needed (Stage 7).
6. No receiver clock jumps found, so no clock-jump handling needed.

## Implementation choices

- Language: Python (confirmed 21 Dec 2026).
- Start fresh in `final_project`. Old `../rinex_file/spp_phase1.py` kept only as a possible cross-check later.
- Maps: plot in WGS-84 on OpenStreetMap / Esri imagery. Gaode/Baidu use shifted GCJ-02/BD-09 coordinates, so do not overlay raw GNSS positions on them without conversion.
- Input: RINEX 3.04 from RTKLIB-EX convbin 2.5.1 (`convbin -r ubx -v 3.04 -od -os -oi -ot -ol -f 2`), read with our own `final_project/rinex_obs.py`. UBX used directly only for NAV-PVT / NAV-SAT reference data.
- Primary signals for first-frequency SPP: GPS C1C, Galileo C1X, BeiDou C2I (B1I), GLONASS C1C, QZSS C1C.
- Multi-GNSS: one receiver clock unknown per system (GPS+QZSS share one, Galileo, BeiDou), equivalent to GPS clock + ISBs. BeiDou times converted to BDT (GPS - 14 s). Per-system mu and Earth rotation rate. Galileo E1 uses BGD(E5b/E1), BeiDou B1I uses TGD1. BeiDou GEO rejected (none in data). GLONASS not used.
- Constants and frequencies in `final_project/gnss_constants.py`. GLONASS left out of Doppler-based checks for now (FDMA, per-satellite frequency).


## 23 Dec 2026 (replication): the group's experiments in OUR pipeline (stage7_investigation/step7_group_replication.py)

New modules: `glonass.py` (PZ-90 state integration, RK4 60 s, clock -tauN + gammaN, FDMA frequency), `dual_frequency.py` (P_IF for G/J L1+L2C and E E1+E5b, TGD/BGD added back), `hatch.py` (N_MAX 100, 15 m jump test, LLI), `ekf_zupt.py` (Doppler-only stop detector + ZUPT, group settings). Small changes: `spp.py` (GLONASS clock group R, per-satellite frequency for Klobuchar), `rinex_obs.py` (`keep_lli=True`). Older results unchanged (ladder reproduced exactly).

Sanity checks: GLONASS residuals 0-4 m (R17 rejected, broadcast unhealthy). Hatch: 57 % of ranges smoothed, median unbroken run 2 s (group 45 %, 2 s).

Part A, group settings (G+C, 15 deg, elevation weights), H95 / V95 m, ours vs group:
GPS only 21.0/42.2 vs 14.6/24.8; baseline 19.3/33.7 vs 9.9/19.4; no Klobuchar 19.0/41.5; OLS 22.1/35.5; C/N0 mask 8.9/16.0 vs 7.0/14.1; mask+RAIM 5.6/11.4 vs 7.1/14.2 (variance factor 11.8 for elevation weights); +Hatch 5.45/11.5 vs 7.2/14.3; EKF PR 5.1/8.5 vs 6.9/11.9; EKF+Doppler 4.15/5.9 vs 4.6/8.5; +ZUPT 4.15/5.9 vs 4.6/8.5; baseline+GLONASS 19.05/40.7; G+J+E L1 20.3/33.5 vs ionosphere-free 25.0/42.7.
**Why the baselines differ:** on the epochs the group's code solved, ours gives 9.56 m (theirs 9.87 m), so the codes agree. The group's code gives no position in 11 % of epochs (GPS only 9 %), exactly the hardest ones (ours there: H95 38.9 m, median PDOP 2.0, so not geometry). Our numbers include them.

Part B, on our pipeline (4 systems, 10 deg, C/N0 weights), H95 / V95 m:
OLS 21.8 vs elevation 19.2 (worse); step 6 + GLONASS 5.10/10.8 vs 5.42/10.4 (horizontal slightly better, vertical worse: inter-frequency biases); G+J+E step 6 L1 8.96/13.8 vs ionosphere-free 15.7/24.9, 96.5 % solved (worse, noise x3); step 6 + Hatch 5.13/10.3 (small gain); step 8 + ZUPT 3.99/5.5 (no gain, only 29 still seconds detected); best + ZUPT 3.75/4.25, best + Hatch 3.75/4.29 (no gain). ZUPT track metrics identical to EKF+Doppler (stop STD 0.46/0.48 m).

Part C, warm-up: our code solves from 6 s; 90 % of tracked satellites have an orbit after 72 s (tracked 14 -> 30 over 8 min). The receiver's own reference needs the warm-up: hAcc median ~1000 m in minute 0, 3.5-5 m in minutes 1-3, ~1 m from minute 4.

Part D, slide 18 recomputed (step 4, elevation weights, 1728 epochs): r(error, PDOP) = +0.24, r(error, mean C/N0) = -0.34. 95 % |residual| by C/N0: 15-25 dB-Hz 28.0 m, 25-30 15.2, 30-35 10.0, 35-40 7.2, 40-45 5.2, 45-60 5.1 m.
