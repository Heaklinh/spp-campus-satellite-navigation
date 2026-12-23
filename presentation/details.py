# Executed inside edit.py (shares doc, shape, T, notes, fill_body, set_width, remove_shape, find_by_text ...).
# Builds the 14 deep-dive slides (files slide26..slide39, duplicated from slide23) and sets the
# final order, section labels, speaker pills and contents-slide ranges.

PILL = {1: ("Speaker 1 · Data", "00664D"), 2: ("Speaker 2 · Algorithm", "17375E"), 3: ("Speaker 3 · Analysis", "A4520C")}


def detail_slide(n, sec, title, lead, header, widths, rows, note):
    t = doc(f"slides/slide{n}.xml")
    tree = t.getroot().find('.//p:spTree', ns)
    # remove the A2 flow chart (everything between the two lead bullets and the table)
    for el in list(tree):
        off = el.find('.//a:off', ns)
        tag = etree.QName(el).localname
        if off is not None and tag != "graphicFrame" and 3.1 <= int(off.get('y')) / E <= 4.3:
            tree.remove(el)
    T(n, "TextBox 12", title); set_width(n, "TextBox 12", 15.5)
    T(n, "TextBox 13", lead[0]); T(n, "TextBox 14", lead[1])
    set_width(n, "TextBox 13", 17.8); set_width(n, "TextBox 14", 17.8)
    T(n, "TextBox 15", "Values from our code, its configuration and our results")
    set_width(n, "TextBox 15", 7.0)
    label, colour = PILL[sec]
    T(n, "TextBox 18", label); set_width(n, "TextBox 18", 2.6)
    sp = shape(n, "TextBox 18"); sx = int(sp.find('.//a:off', ns).get('x'))
    for el in tree:
        off = el.find('.//a:off', ns)
        if el is not sp and off is not None and abs(int(off.get('x')) - sx) < 0.2 * E and int(off.get('y')) / E > 10.4:
            for c in el.iter('{%s}srgbClr' % A):
                if c.get('val') == "00664D": c.set('val', colour)
            el.find('.//a:off', ns).set('x', str(int(16.26 * E)))
            for x in el.iter('{%s}ext' % A):
                x.set('cx', str(int(2.6 * E))); break
    sp.find('.//a:off', ns).set('x', str(int(16.26 * E)))
    # ---- table ----
    gf = tree.find('p:graphicFrame', ns)
    gf.find('p:xfrm/a:off', ns).set('y', str(int(3.25 * E)))
    gf.find('p:xfrm/a:ext', ns).set('cx', str(int(sum(widths) * E)))
    tbl = gf.find('.//a:tbl', ns)
    for gc, w in zip(tbl.findall('a:tblGrid/a:gridCol', ns), widths):
        gc.set('w', str(int(w * E)))
    trs = tbl.findall('a:tr', ns)
    head_t, body_t = trs[0], trs[2]
    for tr in trs: tbl.remove(tr)

    def make_row(template, cells, first_bold):
        tr = copy.deepcopy(template); tr.set('h', str(int(0.5 * E)))
        for k, (tc, txt) in enumerate(zip(tr.findall('a:tc', ns), cells)):
            p = tc.find('.//a:p', ns)
            runs = p.findall('a:r', ns)
            for r in runs[1:]: p.remove(r)
            r = runs[0]; r.find('a:t', ns).text = txt
            rp = r.find('a:rPr', ns); rp.set('sz', "1800")
            if k == 0 and first_bold:
                rp.set('b', "true")
                for c in rp.iter('{%s}srgbClr' % A): c.set('val', "044622")
                for f in rp:
                    if f.get('typeface') == "Inter": f.set('typeface', "Inter Bold")
            sp_ = p.find('a:pPr/a:lnSpc/a:spcPts', ns)
            if sp_ is not None: sp_.set('val', "2100")
            tcpr = tc.find('a:tcPr', ns)
            for m in ("marT", "marB"): tcpr.set(m, "45720")
        return tr
    tbl.append(make_row(head_t, header, False))
    for row in rows:
        tbl.append(make_row(body_t, row, True))
    gf.find('p:xfrm/a:ext', ns).set('cy', str(int(0.5 * E * (len(rows) + 1))))
    notes(n, note)


W3 = (3.2, 7.4, 7.4)
# ---------------- Section 1 ----------------
detail_slide(26, 1, "The recording in numbers",
 ("One 32.4-minute recording, logged once per second by the ZED-F9P through the Raspberry Pi",
  "Every number below comes from our inventory script, the RINEX conversion or the receiver’s own messages"),
 ("Item", "Value", "Note"), W3,
 [("UBX messages", "RAWX 1,945 · SFRBX 32,975 · NAV-PVT 1,946 · NAV-SAT 1,946", "Zero checksum failures"),
  ("Time span", "08:44:59–09:17:23 GPS time (16:44:41–17:17:05 Beijing)", "GPS week 2449, time of week 290,699–292,643 s"),
  ("Epochs", "1,945 at 1 Hz", "No missing epochs"),
  ("Satellites with raw data", "GPS 10, GLONASS 8, Galileo 12, BeiDou 12, QZSS 3, SBAS 3", "SBAS not used for positioning"),
  ("Signals recorded", "L1 C/A + L2C (GPS, QZSS), E1 + E5b, B1I + B2I, GLONASS L1OF + L2OF", "Two frequencies for every system"),
  ("Codes used for SPP", "C1C (GPS, QZSS, GLONASS), C1X (Galileo), C2I (BeiDou B1I)", "RINEX 3 observation codes"),
  ("Conversion", "convbin -r ubx -v 3.04 -od -os -oi -ot -ol -f 2", "RTKLIB-EX 2.5.1, RINEX 3.04 obs + nav"),
  ("Ionosphere values", "Klobuchar α and β from the GPS navigation message", "GPSA / GPSB lines in the nav header"),
  ("Time systems", "Beijing = GPS − 18 s + 8 h, BeiDou time = GPS − 14 s", "18 leap seconds since 2017"),
  ("Reference track", "NAV-PVT position and its accuracy estimate hAcc", "First 3-D fix 16:45:08, path ≈ 2.0 km, up to 715 m from the start")],
 "This slide lists what is in the recording. The receiver logged four message types without a single checksum error. We have 1,945 epochs at one per second, with no gaps. The receiver tracked six systems on two frequencies, but our single-point positioning uses the first frequency of GPS, QZSS, Galileo and BeiDou. RTKLIB's convbin converted the binary file into the standard RINEX format with the settings shown. Two time conversions matter: Beijing time is GPS time minus 18 leap seconds plus 8 hours, and BeiDou time is 14 seconds behind GPS time.")

detail_slide(27, 1, "Checks on the data before positioning",
 ("Before any position is computed, every measurement passes the checks below",
  "They found receiver errors that would otherwise go straight into the solution"),
 ("Check", "Rule", "What it found"), W3,
 [("Plausible range", "Pseudorange between 19,000 and 43,000 km", "C37: 6,070 km in 5 epochs, exactly 60 ms × c too short"),
  ("Orbit available", "Healthy ephemeris with |t − toe| ≤ 2 h", "C37, C56 and C58 never received an orbit"),
  ("Tracking continuity", "Gaps between epochs per satellite", "1,535 gaps, mostly 1 s: each epoch is solved on its own"),
  ("Code vs Doppler", "Change in code minus Doppler prediction", "95 %: 1.6 m above 45 dB-Hz, 8–9 m below 30 dB-Hz"),
  ("Clock jumps", "Many satellites jumping together", "None found"),
  ("Elevation", "Our orbit vs the receiver’s NAV-SAT", "Agree within 0.6°"),
  ("Early tracking", "Residual at the receiver’s position", "G19 −939 to −2,083 m at 16:48–16:49 (weak, low): removed by the 10° mask"),
  ("QZSS health", "Bit 0 of the health word = L6 signal only", "All QZSS orbits flagged 1: mask 0xFE (found by the RTKLIB check)"),
  ("GPS alone", "At least 4 satellites", "Below 4 at 16:47:16–16:47:29: multi-GNSS keeps the solution")],
 "Before positioning, we checked the measurements themselves. The most surprising find was BeiDou C37: for five epochs its pseudorange was 6,070 kilometres instead of 24,000, short by exactly 60 milliseconds times the speed of light. The value was already wrong in the receiver's raw message, so a simple range check now removes it. Three BeiDou satellites never received an orbit. The code-minus-Doppler check showed that weak signals are much noisier, which later led to weighting by signal strength. G19 gave wrong measurements while it was still weak and low at the start, and the 10 degree mask removes it.")

# ---------------- Section 2 ----------------
detail_slide(28, 2, "Satellite position and clock from the broadcast orbit",
 ("Each satellite is placed where it was when it sent the signal, not when we received it",
  "Constants follow each system’s interface document: GPS and QZSS, Galileo, BeiDou"),
 ("Step", "Formula or setting", "Detail"), W3,
 [("Choose ephemeris", "Healthy, closest toe, |t − toe| ≤ 7,200 s", "QZSS: health AND 0xFE, BeiDou GEO rejected (none here)"),
  ("Transmit time", "t_tx = t_rx − P / c − δt_s", "Iterated together with the satellite clock"),
  ("BeiDou time", "t_BDT = t_GPS − 14 s", "Before using BeiDou toe and toc"),
  ("Mean motion", "n = √(μ / A³) + Δn", "μ = 3.986005e14 (GPS, QZSS), 3.986004418e14 (Galileo, BeiDou)"),
  ("Kepler equation", "E = M + e · sin E", "Solved by iteration"),
  ("Orbit corrections", "Argument of latitude, radius, inclination + Cuc, Cus, Crc, Crs, Cic, Cis", "Standard broadcast model"),
  ("Node longitude", "Ω = Ω0 + (Ω̇ − ωe) · tk − ωe · toe", "ωe = 7.2921151467e-5 rad/s (BeiDou 7.292115e-5)"),
  ("Satellite clock", "δt_s = a0 + a1·Δt + a2·Δt² + Δt_rel − TGD", "Δt_rel = −2√μ / c² · e · √A · sin E"),
  ("Group delay", "GPS / QZSS TGD, Galileo BGD(E5b/E1), BeiDou TGD1", "Single-frequency users subtract it"),
  ("Earth rotation", "Rotate the satellite by ωe · τ about the z-axis", "Sagnac effect, τ ≈ 0.07 s travel time")],
 "This slide shows how we compute each satellite's position and clock. We choose the healthy broadcast ephemeris closest in time. The position must be computed at the moment the signal left the satellite, so we subtract the travel time, which is the pseudorange divided by the speed of light. Then we solve Kepler's equation and apply the broadcast correction terms. Each system has its own constants, and BeiDou uses its own time, 14 seconds behind GPS. The satellite clock includes a relativity term and the group delay for single-frequency users. Finally, the Earth rotates during the 0.07 seconds the signal travels, so we rotate the satellite position by that small angle.")

detail_slide(29, 2, "Atmosphere corrections and their size on our walk",
 ("Both delays are subtracted from every pseudorange, using broadcast or standard values only",
  "They are applied once the solution is within 50 km of the Earth’s surface"),
 ("Model or test", "Setting", "Effect on our walk"), W3,
 [("Klobuchar ionosphere", "8 broadcast coefficients α, β, pierce point, peak at 14:00 local, 5 ns at night", "Mean slant delay 7.3 m"),
  ("Frequency scaling", "Delay × (f_L1 / f)²", "Needed for BeiDou B1I (1561.098 MHz)"),
  ("Saastamoinen troposphere", "Standard atmosphere: 1013.25 hPa, 15 °C at sea level, humidity 0.7", "Mean slant delay 4.5 m"),
  ("Height guard", "Troposphere = 0 outside −100 m … 10 km height", "Avoids overflow while the first iterations converge"),
  ("No corrections", "Height bias, 16:53–17:17", "Up mean +28.6 m"),
  ("Both corrections", "Same period", "Up mean +10.3 m, residual RMS 4.48 → 3.96 m"),
  ("+ 10° mask, C/N₀ weights", "Same period", "Up mean +2.9 m, Up STD 9.6 → 4.9 m"),
  ("Dual-frequency check", "Up mean with no ionosphere / Klobuchar / ionosphere-free", "+10.9 / +2.2 / +0.9 m: Klobuchar removes ≈ 88 %"),
  ("Remove Klobuchar", "From the final least squares", "Vertical 95 % 10.4 → 18.5 m"),
  ("Remove troposphere", "From the final least squares", "Vertical 95 % 10.4 → 16.6 m")],
 "Both atmosphere models use only broadcast or standard values. The Klobuchar model uses the eight ionosphere coefficients from the GPS message. The Saastamoinen model uses a standard atmosphere. On our walk the ionosphere delayed each signal by about 7 metres and the troposphere by about 4.5 metres. Without either model, our height was 28.6 metres too high. With both, it was 10.3 metres too high, and with the mask and signal-strength weights only 2.9 metres. A dual-frequency check showed that Klobuchar removed about 88 percent of the ionosphere's effect on the height. Removing either model from the final solution mainly hurts the height.")

detail_slide(30, 2, "Weighted least squares: settings",
 ("Each epoch is solved on its own by Gauss–Newton iteration",
  "The first epoch starts at the Earth’s centre, every later epoch starts from the previous position"),
 ("Setting", "Value", "Why"), W3,
 [("Unknowns", "x, y, z and one clock per system: G, J, E, C (7)", "Each clock absorbs that system’s time offset"),
  ("Design matrix row", "[−e_x, −e_y, −e_z, 1 in the satellite’s clock column]", "e = unit vector from receiver to satellite"),
  ("Stop rule", "|Δx| < 1 mm, at most 10 iterations", "About 6 iterations from the Earth’s centre"),
  ("Elevation mask", "10°", "Low signals travel far through air and buildings"),
  ("Elevation weights", "σ = √(0.3² + (0.3 / sin el)²) m", "Used in ladder steps 1–4"),
  ("C/N₀ weights", "σ² = 0.3² + 10⁴ · 10^(−C/N₀ / 10) m²", "45 dB-Hz: σ ≈ 0.6 m, 25 dB-Hz: σ ≈ 5.6 m"),
  ("DOP", "Q = (HᵀH)⁻¹ rotated to East-North-Up", "PDOP, HDOP, VDOP every epoch"),
  ("Precision estimate", "σ0 = √(vᵀWv / (n − m))", "Formal error = σ0 × DOP"),
  ("Typical epoch", "Median 27 satellites, PDOP 1.17", "1,939 of 1,945 epochs solved")],
 "These are the settings of our least-squares solution. With four systems there are seven unknowns: the position and one receiver clock per system. Each row of the design matrix holds the negative line-of-sight vector and a one in the column of that satellite's system. We iterate until the correction is smaller than one millimetre. The key choice is the weighting. With C/N0 weights, a strong satellite at 45 dB-Hz has a standard deviation of about 0.6 metres, but a weak one at 25 dB-Hz has about 5.6 metres, so it counts about eighty times less. A typical epoch uses 27 satellites with a PDOP of 1.17.")

detail_slide(31, 2, "RAIM: test, calibration and exclusion",
 ("After each solution, a chi-square test asks whether the residuals fit the expected noise",
  "If they do not, the satellite whose removal helps most is excluded, and the epoch is solved again"),
 ("Item", "Setting or value", "Finding"), W3,
 [("Test statistic", "T = Σ v² / σ² (weighted residuals)", "Compared with k · χ²(n − m)"),
  ("Threshold", "Wilson–Hilferty approximation, z = 3.09", "False-alarm probability 0.1 %"),
  ("Variance factor k", "Median of T / (n − m), 16:53–17:17", "3.05, then 2.84 after the QZSS fixes"),
  ("Without calibration", "k = 1", "Test failed in 72 % of epochs"),
  ("Exclusion", "Leave-one-out: drop the satellite that lowers T most", "Up to 3 satellites, keep ≥ 1 degree of freedom"),
  ("With calibration", "k = 2.84", "Test failed in 12.1 % of epochs, ≥ 1 satellite removed in 234"),
  ("Example 16:47:32", "E16 residual +47.8 m", "T 720 → 30.6 without E16"),
  ("Example 16:51:30", "G22 residual +194.5 m", "T 5,089 → 73 without G22"),
  ("Most excluded", "G22 46, C38 46, G02 37, E16 32, G17 28 epochs", "Mostly 16:46:55–16:51:59, early tracking"),
  ("Effect", "Horizontal 95 %: 6.8 → 5.4 m", "One epoch became worse (24.8 → 27.5 m)")],
 "RAIM tests whether the residuals of each solution fit the noise we expect. The test statistic is the sum of the weighted squared residuals, compared with a chi-square threshold at a false-alarm probability of 0.1 percent. On campus the real noise is larger than our weights assume, so without calibration the test failed in 72 percent of epochs. We calibrated a variance factor from the data, 2.84, and now the test fails in about 12 percent. When it fails, we remove the satellite whose removal lowers the statistic most, for example E16 with a 48-metre error and G22 with a 195-metre error. RAIM improves the 95 percent value from 6.8 to 5.4 metres.")

detail_slide(32, 2, "RTKLIB check: configuration and results",
 ("RTKLIB-EX 2.5.1 rnx2rtkp, built from source, processed the same RINEX files",
  "For this check only, our code used RTKLIB’s variance model so that the weights are identical"),
 ("Setting", "Value", "Note"), W3,
 [("Mode", "Single point positioning, L1 only", "pos1-posmode = single, frequency = l1"),
  ("Systems", "GPS only (navsys 1), and G + E + J + C (navsys 57)", "Two runs"),
  ("Elevation mask", "10°", "Same as ours"),
  ("Models", "Broadcast orbits, Klobuchar, Saastamoinen", "sateph brdc, ionoopt brdc, tropopt saas"),
  ("RAIM", "Off (posopt5)", "Compare the plain solution"),
  ("Output", "ECEF x, y, z with GPS time of week", "Matched to our epochs by time"),
  ("RTKLIB weights", "0.9²(1 + 1/sin el) + 0.3² + URA² + (0.5 I)² + (0.3 / (sin el + 0.1))²", "Copied into our code for the check"),
  ("With our own weights", "Median difference 56 cm", "The only difference is the weighting"),
  ("Result, GPS only", "1,927 epochs, 95 % within 0.2 mm", "Same implementation"),
  ("Result, 4 systems", "1,939 epochs: median 0.2 mm, 95 % 1.8 cm, max 7.7 cm", "After the two fixes below"),
  ("Bugs found", "QZSS health bit 0 (L6 only), separate GPS–QZSS clock", "Both fixed in our code")],
 "These are the exact RTKLIB settings for the verification. We ran rnx2rtkp in single-point mode on the first frequency, with the same mask and models as our code, and with RAIM switched off. With our own weights the median difference was 56 centimetres, which only reflects the different weighting. So for this check we copied RTKLIB's variance model into our code. Then GPS alone agrees within 0.2 millimetres, and all four systems within 1.8 centimetres for 95 percent of epochs. The check found two problems in our QZSS handling, which we fixed.")

detail_slide(33, 2, "EKF: configuration",
 ("The filter starts from a least-squares fix that passed RAIM with at least 8 satellites",
  "These settings were used for every Kalman filter result in this deck"),
 ("Setting", "Value", "Note"), W3,
 [("State (11)", "Position (3), velocity (3), clock b, drift d, biases QZSS, Galileo, BeiDou", "ECEF, metres and metres per second"),
  ("Initial state", "Position and clocks from least squares, velocity 0, drift 110 m/s", "Drift seen in the data: ≈ 108–113 m/s"),
  ("Initial 1σ", "Position 10 m, velocity 2 m/s, clock 10 m, drift 50 m/s, biases 10 m", ""),
  ("Motion model", "Constant velocity, Δt = 1 s", "r ← r + v·Δt, b ← b + d·Δt"),
  ("Process noise", "Acceleration 1.0 m²/s³ horizontal, 0.1 m²/s³ vertical", "Clock and drift 1.0, biases 10⁻⁴ per second"),
  ("Pseudorange noise", "2.84 × C/N₀ variance (as least squares), 10° mask", ""),
  ("Doppler noise", "σ² = 0.03² + 30 · 10^(−C/N₀ / 10) (m/s)²", "45 dB-Hz: 0.04 m/s, 30 dB-Hz: 0.18 m/s"),
  ("Doppler model", "−λD + c·δṫ_s = e · (v_sat − v) + d", "Satellite velocity by central difference, ±0.5 s"),
  ("Innovation gate", "Reject a measurement if |ν| > 4 √S", "Checked one by one"),
  ("Covariance update", "Joseph form", "Keeps P symmetric and positive"),
  ("Restart", "After 5 epochs with no accepted measurement", "Re-initialised from least squares")],
 "This slide gives the exact filter settings. The state has eleven values: position, velocity, the receiver clock and its drift, and three biases between systems. We start from a least-squares fix that passed RAIM with at least eight satellites. The model assumes constant velocity, with random accelerations to allow for walking, ten times smaller vertically. Pseudoranges use the same weights as least squares. Doppler measurements are very precise, about 4 centimetres per second for a strong signal, which is why Doppler improves the velocity so much. Each measurement must pass a four-sigma gate, and the filter restarts if nothing is accepted for five seconds.")

detail_slide(34, 2, "Teammates’ experiments, rerun in our code",
 ("Same settings as the teammates: GPS + BeiDou, 15° mask, elevation weights, Klobuchar + Saastamoinen",
  "Where their code produced a position, the two codes agree: 9.56 m (ours) vs 9.87 m (theirs)"),
 ("Experiment", "Ours: H 95 % / V 95 % (m)", "Theirs: H 95 % / V 95 % (m)"), (5.0, 6.5, 6.5),
 [("GPS only", "21.0 / 42.2", "14.6 / 24.8"),
  ("GPS + BeiDou (baseline)", "19.3 / 33.7", "9.9 / 19.4"),
  ("Without Klobuchar", "19.0 / 41.5", "14.8 / 33.7"),
  ("Equal weights (OLS)", "22.1 / 35.5", "11.1 / 21.5"),
  ("C/N₀ mask 30 dB-Hz", "8.9 / 16.0", "7.0 / 14.1"),
  ("+ RAIM (k = 11.8 for these weights)", "5.6 / 11.4", "7.1 / 14.2"),
  ("+ Hatch filter", "5.45 / 11.5", "7.2 / 14.3"),
  ("EKF, pseudorange", "5.1 / 8.5", "6.9 / 11.9"),
  ("EKF + Doppler", "4.15 / 5.9", "4.6 / 8.5"),
  ("EKF + Doppler + ZUPT", "4.15 / 5.9", "4.6 / 8.5"),
  ("Epochs with a position", "99.7 %", "88 % (GPS only 91 %)")],
 "We reran every experiment from our teammates in our own code, with their settings. The first rows look very different, for example 19.3 against 9.9 metres for the baseline. The reason is the epochs. Their code produced no position in about 11 percent of the seconds, and those were the hardest ones: there our solution is off by 39 metres at the 95 percent level. On the seconds where both codes have a position, ours gives 9.56 metres and theirs 9.87, so the two implementations agree. With RAIM and the filters, our version reaches lower values than theirs, and ZUPT gives no gain in either code.")

detail_slide(35, 2, "GLONASS and dual frequency: how we implemented them",
 ("Both were tested on top of our final least-squares solution with C/N₀ weights and RAIM",
  "Neither gave a clear gain on our walk"),
 ("Item", "Implementation", "Result"), W3,
 [("GLONASS orbit", "PZ-90 state at toe, integrated by 4th-order Runge–Kutta in 60-s steps, J2 + lunar–solar terms", "Residuals 0–4 m, like the other systems"),
  ("GLONASS clock, time", "δt = −τN + γN · (t − toe), navigation time in UTC (+18 s)", "No group delay term"),
  ("GLONASS frequency", "f = 1602 + k · 0.5625 MHz, k from the message", "One clock unknown for all GLONASS satellites"),
  ("GLONASS result", "Horizontal 95 % 5.4 → 5.1 m, vertical 10.4 → 10.8 m", "Inter-frequency biases hurt the height"),
  ("Dual-frequency signals", "GPS, QZSS L1 C/A + L2C, Galileo E1 + E5b", "BeiDou B2I left out (BeiDou-3 values unusable)"),
  ("Combination", "P_IF = (f1² P1 − f2² P2) / (f1² − f2²)", "Noise × 2.98 (GPS), × 2.81 (Galileo)"),
  ("Satellite clock", "Group delay not subtracted: the clock refers to this pair", "RAIM variance factor × 8.9"),
  ("Dual-frequency result", "Horizontal 95 % 9.0 → 15.7 m, vertical 13.8 → 24.9 m", "96.5 % of epochs solved"),
  ("RTKLIB repeat", "GLONASS 20.8 → 23.0 m, ionosphere-free 21.4 → 25.3 m", "RTKLIB default weights, no RAIM")],
 "GLONASS works differently from the other systems. Its message gives the satellite's position, velocity and acceleration at one time, and we integrate the equations of motion to the time we need. Each satellite also sends on its own frequency. The orbit is correct, since the residuals are as small as for other systems, but adding GLONASS improves the horizontal result only slightly and makes the height worse, because the receiver's delay depends on frequency. The ionosphere-free combination removes the ionosphere but almost triples the noise, so on campus it is clearly worse.")

detail_slide(36, 2, "Hatch filter and ZUPT: how we implemented them",
 ("Both follow the teammates’ settings, so the results compare directly",
  "Neither improved our best model"),
 ("Item", "Implementation", "Result"), W3,
 [("Hatch formula", "Ps(n) = P(n) / N + (N − 1) / N · [Ps(n−1) + λ · (L(n) − L(n−1))]", "N = epochs since restart, at most 100"),
  ("Restart rules", "Missing phase, time gap, loss-of-lock flag, |P − prediction| > 15 m", "Same rules as the teammates’ code"),
  ("Phase continuity", "57 % of ranges smoothed, median unbroken run 2 s", "Teammates: 45 %, 2 s"),
  ("Hatch result", "Least squares 5.4 → 5.1 m, inside the EKF 3.75 → 3.75 m", "Too few long runs to help the filter"),
  ("Stop detector", "Doppler velocity per epoch, ≥ 5 satellites, residual RMS ≤ 1 m/s", "Still = speed < 0.2 m/s for ≥ 3 s"),
  ("Still epochs found", "29 in the whole walk", "The 45-s stop was only partly detected"),
  ("ZUPT update", "Pseudo-measurement v = 0 with σ = 0.02 m/s", "After the normal update"),
  ("ZUPT result", "EKF + Doppler 4.0 → 4.0 m, best model 3.75 → 3.75 m", "Doppler already holds the velocity near zero")],
 "The Hatch filter smooths the pseudorange with the change in carrier phase. It only works while the phase is continuous, and on campus the phase broke very often: the typical unbroken run was two seconds. So it helps least squares a little but adds nothing inside the Kalman filter. The zero-velocity update tells the filter that we are standing still. Our stop detector uses Doppler only and found 29 still seconds. Because Doppler already gives the filter a precise velocity, the zero-velocity update changes nothing.")

# ---------------- Section 3 ----------------
detail_slide(37, 3, "How we evaluate: reference, matching and metrics",
 ("We have no surveyed position, so every number is agreement with the receiver’s own position",
  "All statistics in this section follow the recipe below"),
 ("Step", "Setting", "Note"), W3,
 [("Reference", "NAV-PVT: the receiver’s own dual-frequency position", "Accuracy estimate hAcc ≈ 1 m in open sky"),
  ("Reference filter", "hAcc < 3 m: 1,728 of 1,917 epochs with a fix", "Precision analysis: hAcc < 5 m"),
  ("Matching", "By GPS time of week, rounded to 1 s", "One NAV-PVT record per second"),
  ("Difference", "Our ECEF − reference, rotated to East-North-Up at the reference", "Horizontal = √(E² + N²)"),
  ("Median and 95 %", "Percentiles of the horizontal and |Up| differences", ""),
  ("STD E / N / U", "Standard deviation of each component", ""),
  ("Noise", "Position minus its 11-s moving mean, 16:53–17:17", "Least squares: 1.18 m horizontal, 1.98 m Up"),
  ("Formal error", "σ0 × HDOP, σ0 × VDOP", "Least squares: 3.10 m / 5.04 m"),
  ("Stop scatter", "STD during 17:02:16–17:02:58 (≈ 45 s still)", ""),
  ("Track roughness", "RMS of the second difference of East and North (m/s²)", "From 16:53 onward"),
  ("Curve", "Median difference 17:01–17:03", "Rooftop and library")],
 "Because we never knew the true position, every number in this section is agreement with the receiver's own dual-frequency position. We match the two by GPS time, rotate the difference into east, north and up at the reference, and only use seconds where the receiver reports better than 3 metres. From these differences we compute the median, the 95 percent value and the standard deviation of each component. We also separate fast noise from slow errors with an 11-second moving mean, and compare the real spread with the formal error from least squares.")

detail_slide(38, 3, "Precision in detail: final least squares",
 ("Final least squares (C/N₀ weights + RAIM), compared where the receiver reports hAcc < 5 m",
  "The noise is much smaller than the difference: the errors change slowly, so averaging does not help"),
 ("Quantity", "Value", "Meaning"), W3,
 [("Epochs solved", "1,939 of 1,945 (99.7 %)", "Median 27 satellites"),
  ("DOP", "PDOP 1.17, HDOP 0.61, VDOP 1.00", "Geometry is good almost everywhere"),
  ("Difference 16:53–17:17", "E −0.29 ± 2.66, N +0.81 ± 2.28, U +2.43 ± 4.48 m", "Small biases, larger spread"),
  ("Horizontal", "RMS 3.60 m, 95 % 5.40 m", ""),
  ("Noise vs difference", "1.18 m vs 3.60 m", "Errors are correlated in time"),
  ("Formal vs real", "σ0 × DOP 3.10 / 5.04 m vs STD ≈ 2.5 / 4.5 m", "The formal error is realistic"),
  ("Library stop", "Horizontal STD 2.11 m (4.11 without RAIM), Up 5.15 m", "Worse than the noise while walking"),
  ("Inter-system biases", "QZSS −0.94 ± 2.40, Galileo −2.99 ± 1.71, BeiDou +6.27 ± 1.11 m", "Relative to GPS, steady"),
  ("Clock drift", "≈ 108–113 m/s (0.36 µs per second)", "From Doppler and from the clock estimate"),
  ("Height", "Up STD about twice the horizontal", "All satellites are above us")],
 "This slide gives the detailed statistics of the final least-squares solution. Almost every epoch is solved, with 27 satellites and a PDOP of 1.17. Between 16:53 and the end, the difference to the receiver has small biases but a spread of 2 to 4.5 metres. The fast noise is only 1.2 metres, much smaller than the total difference of 3.6 metres. That tells us the errors change slowly, like multipath along a building, so averaging over a few seconds does not remove them. The formal error from least squares matches the real spread well. During the stop by the library the scatter was larger than the noise while walking.")

detail_slide(39, 3, "All phenomena: causes, evidence and fixes",
 ("Every unexpected result we found, sorted by cause",
  "Receiver effects come first, then the environment, then how we process and compare"),
 ("Phenomenon", "Cause and evidence", "Fix and what remains"), W3,
 [("Cold start", "Receiver: no fix for 28 s, reference off by up to km, first height −134.6 m", "Use the reference only when hAcc is small"),
  ("C37 60 ms jump", "Receiver: wrong value already in the raw message, lock time reset", "Range check 19,000–43,000 km"),
  ("G19 early errors", "Early tracking of a weak, low signal: code and Doppler both wrong", "10° mask, RAIM would also catch it"),
  ("E16, G22 outliers", "Early tracking or multipath: +48 m and +195 m", "RAIM, one epoch became worse"),
  ("Rooftop 17:01–17:02", "Environment: all signals weaker at once, PDOP still good", "C/N₀ weights, RAIM, filter: up to 16 m remain"),
  ("Lost satellites", "Slow reacquisition after the rooftop: G03 ≈ 2 min, E16 ≈ 5 min", "Multi-GNSS keeps enough satellites"),
  ("Height too high", "Atmosphere: +28.6 m without models", "Klobuchar + Saastamoinen + weights: +2.9 m"),
  ("Weak signals too long", "Multipath / NLOS: +3.6 m mean residual at ≤ 25 dB-Hz", "C/N₀ weights and 30 dB-Hz mask"),
  ("Noise ≪ difference", "Errors correlated in time: 1.2 m vs 3.6 m", "Cannot be averaged away"),
  ("BeiDou-3 B2 values", "Hardware biases: residuals of hundreds of km", "BeiDou left out of the dual-frequency test"),
  ("Poor reference", "62 epochs with hAcc ≥ 5 m inflate the difference", "Filter on hAcc, report agreement only")],
 "This table collects every unexpected result from the project. The first group comes from the receiver itself: the cold start, the 60-millisecond jump of C37, and wrong early measurements from G19, E16 and G22. The second group comes from the environment: the rooftop, satellites that took minutes to come back, and weak signals whose ranges are too long because they were reflected. The last group concerns how we process and compare: the atmosphere bias in height, errors that change slowly and cannot be averaged away, and a reference that is itself poor at the start. For each one, the right column gives the fix and what remains.")


# ---------------- diagram slides (files 40-44, copies of slide 18) ----------------
def diagram_slide(n, sec, title, b1, b2, b3, img_file, note):
    T(n, "TextBox 17", title); set_width(n, "TextBox 17", 15.5)
    T(n, "TextBox 18", b1); T(n, "TextBox 19", *([b2] if isinstance(b2, list) else [b2])); T(n, "TextBox 20", b3)
    retarget_image(n, "image28.png", img_file)
    label, colour = PILL[sec]
    T(n, "TextBox 24", label)
    sp = shape(n, "TextBox 24"); sx = int(sp.find('.//a:off', ns).get('x'))
    tree = doc(f"slides/slide{n}.xml").getroot().find('.//p:spTree', ns)
    for el in tree:
        off = el.find('.//a:off', ns)
        if el is not sp and off is not None and abs(int(off.get('x')) - sx) < 0.2 * E and int(off.get('y')) / E > 10.4:
            for c in el.iter('{%s}srgbClr' % A):
                if c.get('val') == "A4520C": c.set('val', colour)
    notes(n, note)

diagram_slide(40, 3, "Where the difference to the receiver comes from",
  "The signal passes five stages before it becomes our position, and each stage adds its own error",
  [("On campus the largest effect comes from ", 0), ("buildings and trees", 1), (", not from the atmosphere or the satellites", 0)],
  "The receiver’s own position, our reference, is itself only about 1 m accurate", "diag_signal_path.png",
  "This diagram follows one signal from the satellite to our position. The satellite's broadcast orbit and clock are applied correctly, as the RTKLIB check showed. The ionosphere delays each signal by about 7 metres and the troposphere by about 4.5 metres, and both models remove most of that. The largest effect on campus comes from buildings and trees: blocked and reflected signals reach residuals of 12 to 37 metres when they are weak. The receiver adds its own effects: a drifting clock, which we solve every second, and occasional tracking errors. The next slides look at each case.")
diagram_slide(41, 2, "Every measurement passes the same checks",
  "Each check removes one kind of bad measurement before it can pull the position",
  [("The red boxes show what each check ", 0), ("actually caught", 1), (" on our walk", 0)],
  "Weak signals are not removed by the weights: they count about 80 times less (25 vs 45 dB-Hz)", "diag_checks.png",
  "This flowchart shows the path of every measurement, every second. First, a range check removes impossible values, like the C37 jump. Then the satellite needs a healthy orbit, and it must be at least 10 degrees above the horizon, which removes G19's early errors. Each remaining measurement is weighted by its signal strength. After least squares, the chi-square test catches outliers such as E16 and G22. Finally, the Kalman filter rejects any measurement more than four sigma from its prediction.")
diagram_slide(42, 3, "Cold start: what happens in the first minutes",
  "Satellites can be tracked at once, but each orbit must first be decoded from the signal",
  [("Our code had a position after ", 0), ("6 s", 1), (", the receiver’s own position needed 3.6 min to get below 3 m", 0)],
  "Lesson: switch on and wait about five minutes in open sky before walking", "diag_coldstart.png",
  "This timeline shows the first five minutes. The grey area is the number of satellites the receiver tracked, and the green line is how many of them already had a usable orbit. Orbits arrive one by one, because each satellite broadcasts its own. Our code had its first position after 6 seconds, the receiver after 28 seconds. After 72 seconds, 90 percent of the tracked satellites had an orbit, but the receiver's own position only became better than 3 metres after 3.6 minutes. That is why we wait for the reference before judging precision.")
diagram_slide(43, 3, "Rooftop: how a blocked sky moves the position",
  "Under the rooftop the direct signals are blocked, so the receiver hears reflections",
  [("Geometry stays good, but every remaining range is ", 0), ("too long", 1), (", so the position shifts", 0)],
  "A filter removes noise that changes from second to second, not an error that all satellites share", "diag_rooftop.png",
  "This diagram explains the rooftop case step by step. Under the roof, the direct path to many satellites is blocked, so the number of satellites drops from 30 to 17. The signals that remain are mostly reflections, for example from the library wall, so they arrive weaker and have travelled further. Geometry stays good, with PDOP at most 2.6, but every remaining range is too long. The result is a position pulled about 15 metres to the side. A filter can smooth noise, but not an error that all the remaining satellites share.")
diagram_slide(44, 3, "Receiver tracking errors: C37 and G19",
  "Both errors were already in the receiver’s raw measurements, before any of our processing",
  [("C37 lost exactly ", 0), ("60 ms", 1), (" (3 navigation bits), G19 was wrong by up to 2 km while weak and low", 0)],
  "Fixed by the range check (C37) and the 10° elevation mask (G19); RAIM would also catch them", "diag_receiver.png",
  "Two errors came from the receiver itself. On the left, BeiDou C37: for five epochs its pseudorange dropped by exactly 60 milliseconds times the speed of light, about 18,000 kilometres. That is three navigation bits of 20 milliseconds, so the receiver probably counted the bits wrongly after re-acquiring the satellite. On the right, GPS G19: while it was weak and low, its code and Doppler were both wrong, by up to 2 kilometres, then it settled. The range check removes C37 and the elevation mask removes G19.")

# ---------------- order, labels, contents ----------------
SECTIONS = {1: [3, 4, 5, 6, 7, 26, 27],
            2: [8, 28, 29, 30, 31, 41, 9, 32, 10, 33, 11, 12, 13, 34, 35, 36],
            3: [15, 37, 38, 40, 24, 16, 42, 17, 43, 18, 19, 44, 39, 20, 25, 21]}
APPENDIX = [22, 23, 14]
NEW_ORDER[:] = [1, 2] + SECTIONS[1] + SECTIONS[2] + SECTIONS[3] + APPENDIX
LABEL = {}
for sec, files in SECTIONS.items():
    for i, n in enumerate(files, 1):
        LABEL[n] = f"{sec}.{i}"
        if 40 <= n <= 44:
            T(n, "TextBox 16", LABEL[n])
        elif n >= 26:
            T(n, "TextBox 11", LABEL[n])
        else:
            T(n, find_by_text(n, r"\d\.\d+"), LABEL[n])
for pos, n in enumerate(NEW_ORDER, 1):
    if page_box(n): T(n, page_box(n), str(pos))
pos_of = {n: i for i, n in enumerate(NEW_ORDER, 1)}
def rng(files): return f"slides {pos_of[files[0]]}–{pos_of[files[-1]]}"
TOC_REPL = [("slides 3–7", rng(SECTIONS[1])), ("slides 8–14", rng(SECTIONS[2])), ("slides 15–21", rng(SECTIONS[3])),
            ("(slides 22–23)", f"(slides {pos_of[22]}–{pos_of[14]})")]
T(20, find_by_text(20, r"filter design: slide \d+"), f"filter design: {LABEL[10]}, {LABEL[33]}")
T(13, "TextBox 8", "Error: as on the previous slide. All rows run in our own Python code, on the same recording")
T(12, find_by_text(12, r"Iterated weighted least squares.*"), "Iterated weighted least squares until the step is below 1 mm, needs at least 4 satellites")

for nm in [find_by_text(2, r"slides \d+–\d+")] if False else []: pass
_t2=doc("slides/slide2.xml")

for _nm in ("TextBox 14","TextBox 19","TextBox 24"): set_width(2,_nm,2.2)

# two-digit labels (x.10 and above): widen the label box and move the title right
for n, lab in LABEL.items():
    if len(lab.split(".")[1]) < 2: continue
    t = doc(f"slides/slide{n}.xml")
    lab_sp = shape(n, "TextBox 16") if 40 <= n <= 44 else (shape(n, "TextBox 11") if n >= 26 else shape(n, find_by_text(n, re.escape(lab))))
    lx = int(lab_sp.find('.//a:off', ns).get('x')); lw = int(lab_sp.find('.//a:ext', ns).get('cx'))
    lab_sp.find('.//a:ext', ns).set('cx', str(lw + int(0.4 * E)))
    for sp in t.iter('{%s}sp' % P):
        off = sp.find('.//a:off', ns)
        if sp is lab_sp or off is None: continue
        x, y = int(off.get('x')), int(off.get('y'))
        if abs(y - int(lab_sp.find('.//a:off', ns).get('y'))) < 0.1 * E and lx < x < lx + 1.6 * E:
            off.set('x', str(x + int(0.4 * E)))

notes(15, "Verification showed that the code is correct. Validation asks whether the positions are good. We never knew the true position, so we compare with the receiver's own dual-frequency position, which is about one metre accurate, and only where it reports better than 3 metres. Our best model has a median of 1.57 metres, and 95 percent of epochs are within 3.75 metres horizontally and 4.25 metres vertically. Least squares alone, the orange dots, is noisier, with 5.4 metres at 95 percent. Two periods break the pattern: the start and a spike at minute 17. Slide " + LABEL[24] + " shows where they are on campus.")
