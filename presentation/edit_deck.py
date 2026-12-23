import copy, re, shutil, sys
from lxml import etree
from PIL import Image
U="/home/claude/deck/un/ppt/"; F="/home/claude/fig/out/"
A="http://schemas.openxmlformats.org/drawingml/2006/main"; P="http://schemas.openxmlformats.org/presentationml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
ns={'a':A,'p':P,'r':R}
E=914400
docs={}
def doc(path):
    if path not in docs: docs[path]=etree.parse(U+path)
    return docs[path]
def shape(n,name):
    t=doc(f"slides/slide{n}.xml")
    for sp in t.iter('{%s}sp'%P):
        if sp.find('.//p:cNvPr',ns).get('name')==name: return sp
    raise KeyError((n,name))
def fill_body(body,paras):
    ps=body.findall('a:p',ns)
    # template runs
    allr=[r for p in ps for r in p.findall('a:r',ns)]
    isb=lambda r: r.find('a:rPr',ns) is not None and r.find('a:rPr',ns).get('b') in ('1','true')
    norm=next((r for r in allr if not isb(r)),allr[0])
    bold=next((r for r in allr if isb(r)),None)
    if bold is None:
        bold=copy.deepcopy(norm); rp=bold.find('a:rPr',ns)
        if rp is None: rp=etree.SubElement(bold,'{%s}rPr'%A); bold.insert(0,rp)
        rp.set('b','1')
        for tf in rp: 
            if tf.get('typeface')=='Inter': tf.set('typeface','Inter Bold')
    for i,item in enumerate(paras):
        if i<len(ps): p=ps[i]
        else:
            p=copy.deepcopy(ps[-1]); ps[-1].addnext(p); ps.append(p)
        for r in p.findall('a:r',ns)+p.findall('a:br',ns): p.remove(r)
        runs=[(item,False)] if isinstance(item,str) else item
        anchor=p.find('a:pPr',ns)
        pos=0 if anchor is None else 1
        for txt,b in runs:
            r=copy.deepcopy(bold if b else norm); r.find('a:t',ns).text=txt
            p.insert(pos,r); pos+=1
    for p in ps[len(paras):]: body.remove(p)
def T(n,name,*paras): fill_body(shape(n,name).find('.//p:txBody',ns),list(paras))
def notes(n,*paras):
    t=doc(f"notesSlides/notesSlide{n}.xml")
    for sp in t.iter('{%s}sp'%P):
        ph=sp.find('.//p:ph',ns)
        if ph is not None and ph.get('type')=='body':
            fill_body(sp.find('p:txBody',ns),list(paras)); return
    raise KeyError(n)
def img(media,src):
    old=Image.open(U+"media/"+media); new=Image.open(F+src)
    ra,rb=old.size[0]/old.size[1],new.size[0]/new.size[1]
    assert abs(ra-rb)/ra<0.02,(media,ra,rb)
    new.convert("RGB").save(U+"media/"+media)
def delete(n,names):
    t=doc(f"slides/slide{n}.xml"); tree=t.getroot().find('.//p:spTree',ns)
    for el in list(tree):
        c=el.find('.//p:cNvPr',ns)
        if c is not None and c.get('name') in names: tree.remove(el)
def add_pic(n,src,x,y,w,h,descr):
    t=doc(f"slides/slide{n}.xml"); tree=t.getroot().find('.//p:spTree',ns)
    relp=U+f"slides/_rels/slide{n}.xml.rels"; rt=etree.parse(relp); rr=rt.getroot()
    ids=[int(r.get('Id')[3:]) for r in rr]; rid=f"rId{max(ids)+1}"
    mname=f"new_s{n}_{src}"; shutil.copy(F+src,U+"media/"+mname)
    e=etree.SubElement(rr,rr[0].tag); e.set('Id',rid); e.set('Type',"http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"); e.set('Target',"../media/"+mname)
    rt.write(relp,xml_declaration=True,encoding="UTF-8",standalone=True)
    maxid=max(int(c.get('id')) for c in t.getroot().iter('{%s}cNvPr'%P))
    xml=f'''<p:pic xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"><p:nvPicPr><p:cNvPr id="{maxid+1}" name="Picture {maxid+1}" descr="{descr}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr><a:xfrm><a:off x="{int(x*E)}" y="{int(y*E)}"/><a:ext cx="{int(w*E)}" cy="{int(h*E)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'''
    tree.append(etree.fromstring(xml))

# ---------- slide 3
T(3,"TextBox 29","1.8 cm from RTKLIB")
T(3,"TextBox 32","1.6 m median")
T(3,"TextBox 35","3 problems, 4 fixes")
img("image7.png","mini_rtklib.png"); img("image8.png","mini_best.png")
notes(3,"The task had four parts. We recorded 32 minutes, wrote our own SPP in Python and checked it against RTKLIB, analysed the precision, and spent most of the effort on explaining what went wrong and testing fixes. With RTKLIB's settings our positions agree with RTKLIB to 1.8 centimetres in 95 percent of epochs. Our best model stays within 3.75 metres of the receiver's own track in 95 percent of epochs. Precision itself is not graded, which is why we did not avoid trees and buildings.")
# ---------- slide 7
T(7,"TextBox 24",[("SPP uses ",0),("GPS, BeiDou,",1)],[("Galileo",1),(" and ",0),("QZSS",1),(" (L1 / B1I)",0)])
T(7,"TextBox 25","About 27 satellites per","epoch (median)")
T(7,"TextBox 26","Grey ring: below the 10° mask,","not used")
img("image15.png","skyplot.png")
notes(7,"Here is the walk on the left and the sky on the right. We use four systems on the first frequency: GPS, BeiDou, Galileo and the Japanese QZSS, which is visible from Guangzhou. That gives about 27 satellites per epoch above our 10 degree mask. Each line shows how a satellite moved during the 32 minutes, and the dot is where it ended.")
# ---------- slide 8
T(8,"TextBox 56","Gauss–Newton,","7 unknowns","(Ch. 7)")
T(8,"TextBox 29","RAWX, SFRBX,","two decoders agree","(Ch. 9)")
T(8,"TextBox 17","Unknowns: one clock per system (G, J, E, C)")
s=open(U+"slides/slide8.xml").read()
notes(8,"Our pipeline: decode the raw file, compute each satellite's orbit and clock, apply the Sagnac, ionosphere and troposphere corrections, then solve weighted least squares. The unknowns are the position and one receiver clock per system, seven in total with four systems, because each system has its own time offset. A chi-square test then checks whether the residuals fit the expected noise. If not, RAIM removes the worst satellite. The plot shows one real epoch converging from the Earth's centre in six iterations.")
# ---------- slide 9
T(9,"TextBox 14","Same settings in our code and in RTKLIB (Ch. 9.3 options): G + J + E + C, L1, 10° mask, Klobuchar,","Saastamoinen, broadcast orbits and RTKLIB’s own weights. 1,939 epochs compared")
T(9,"TextBox 15",[("Difference: horizontal median ",0),("0.2 mm",1),(", 95 % 1.8 cm, max 7.7 cm. GPS only: 95 % 0.2 mm.",0)],[("The check found two bugs in our QZSS handling (health flag, own clock offset), now fixed",0)])
T(9,"TextBox 16","Our SPP − RTKLIB, all epochs in 1 mm steps (log scale)")
delete(9,{f"AutoShape {i}" for i in (22,24,26,88,96)}|{f"TextBox {i}" for i in (23,25,27,89,90,91,92,93,94,95,97)}|{f"Group {i}" for i in range(28,86,3)})
add_pic(9,"rtklib_hist.png",4.52,4.20,10.96,5.78,"Histogram of horizontal difference between our SPP and RTKLIB")
notes(9,"Before trusting any result, we checked our code against RTKLIB, the reference software from the course. We ran RTKLIB with the same settings and gave our code RTKLIB's weighting model. With GPS only the two agree to 0.2 millimetres in 95 percent of epochs. With all four systems the median difference is 0.2 millimetres and 95 percent are within 1.8 centimetres. This check was useful: it found two bugs. QZSS satellites were marked unhealthy because of a flag that only concerns the L6 signal, and RTKLIB solves a separate clock offset for QZSS. After both fixes the results match. So the differences we show later come from the method, not from bugs.")
# ---------- slide 10
T(10,"TextBox 25","State: 11 unknowns, carried from second to second")
T(10,"TextBox 31",[("ZUPT: ",1),("v = 0 when stopped. Tested, no gain once Doppler is used",0)])
notes(10,"Least squares solves every second from scratch. The extended Kalman filter keeps a state from second to second: position, velocity, receiver clock and clock drift, plus three inter-system biases, eleven unknowns. It predicts with a constant-velocity model and then corrects with the measurements. Pseudoranges correct the position and Doppler measures the velocity directly. Measurements more than four sigma from the prediction are rejected. We also tested a zero-velocity update with our teammates' code, but once Doppler is used it adds nothing.")
# ---------- slide 11
T(11,"TextBox 23","Horizontal difference to the receiver, 95 % of epochs where it reports < 3 m. One change per step")
T(11,"TextBox 24","More satellites help little on campus:","4 systems, 27 satellites: 21.0 → 19.1 m")
T(11,"TextBox 25","Weighting by C/N₀ is the biggest gain:","19.2 → 6.8 m (vertical 34.4 → 12.2 m)")
T(11,"TextBox 26","RAIM, EKF and Doppler: 6.8 → 4.0 m,","with a 30 dB-Hz mask 3.75 m (best)")
T(11,"TextBox 27","Made it worse (in RTKLIB)")
T(11,"TextBox 28","+ GLONASS: 20.8 → 23.0 m","(inter-frequency biases)")
T(11,"TextBox 29","Ionosphere-free L1 + L2: 21.4 → 25.3 m,","noise ×3")
delete(11,{f"TextBox {i}" for i in (35,39,40,44,45,49,50,54,55,59,60,64,65,69)}|{f"Group {i}" for i in (36,41,46,51,56,61,66)}|{"AutoShape 70"})
add_pic(11,"ladder.png",1.14,1.97,10.75,4.92,"Improvement ladder: 95 percent horizontal difference for each step")
notes(11,"To choose our settings, we changed one thing at a time and measured the difference to the receiver's own track, using only epochs where the receiver reports better than 3 metres. Adding satellites helps surprisingly little here: four systems with 27 satellites only bring 21 metres down to 19. The big step is weighting each measurement by its signal strength, C over N zero: 19.2 down to 6.8 metres. Fault exclusion, the Kalman filter and Doppler then bring it to 4 metres, and removing signals below 30 dB-Hz inside the filter gives our best result, 3.75 metres. Two options made things worse when we tested them in RTKLIB: GLONASS, because of its frequency-dependent biases, and the dual-frequency ionosphere-free combination, which removes the ionosphere but triples the noise. The next two slides explain each method.")
# ---------- slide 12
T(12,"TextBox 23","About 9 satellites, 15° mask: enough to solve, but weak against bad signals")
T(12,"TextBox 24","7, 9.3"); T(12,"TextBox 25","21.0 m")
T(12,"TextBox 27","2  Multi-GNSS WLS,","4 systems")
T(12,"TextBox 28","x = [x, y, z, c·δt(G), c·δt(J), c·δt(E), c·δt(C)]")
T(12,"TextBox 29","One clock per system absorbs the inter-system biases (ISB)")
T(12,"TextBox 30","About 27 satellites, but the error hardly moves: 21.0 → 19.1 m")
T(12,"TextBox 32","19.1 m")
T(12,"TextBox 37","Tested on the final WLS: vertical 10.4 → 18.5 m")
T(12,"TextBox 39","5.6 m")
T(12,"TextBox 41","4  WLS with","C/N₀ weights")
T(12,"TextBox 42","σ² = 0.3² + 10⁴ · 10^(−C/N₀ / 10)")
T(12,"TextBox 43","Weak signals get little weight, whatever their elevation")
T(12,"TextBox 44","The biggest single gain: 19.2 → 6.8 m")
T(12,"TextBox 46","6.8 m")
T(12,"TextBox 51","Worse in RTKLIB on our 4 systems: 20.8 → 23.0 m")
T(12,"TextBox 53","23.0 m")
T(12,"TextBox 55","6  Ionosphere-free","combination*")
T(12,"TextBox 58","Worse: 21.4 → 25.3 m (G, J, E), 96 % of epochs solved")
T(12,"TextBox 60","25.3 m")
T(12,"TextBox 8","Error: horizontal, 95 % of epochs, against the receiver’s track where it reports < 3 m.  * Tested in RTKLIB on our 4-system data")
notes(12,"This table and the next give the details behind the ladder. GPS alone gives 21 metres. All four systems give about 27 satellites, but on campus that only reaches 19 metres, because the extra satellites are just as affected by buildings. Removing the Klobuchar model mainly hurts the height, from 10 to 18 metres. The biggest gain comes from weighting by signal strength instead of elevation, 19.2 to 6.8 metres. GLONASS and the ionosphere-free combination were tested in RTKLIB on the same data, and both made things worse.")
# ---------- slide 13
T(13,"TextBox 7","Algorithms in detail: RAIM, C/N₀ mask, Hatch filter, EKF")
T(13,"TextBox 20","7  WLS + RAIM (FDE),","calibrated χ²")
T(13,"TextBox 21","T = Σ v²/σ²  >  k·χ²(n − m)  →  drop one satellite")
T(13,"TextBox 22","k = 2.84 calibrated from our data, so the test fires only on real faults")
T(13,"TextBox 23","6.8 → 5.4 m. Removes E16 and G22 outliers")
T(13,"TextBox 24","7.6"); T(13,"TextBox 25","5.4 m")
T(13,"TextBox 27","8  + C/N₀ mask","(30 dB-Hz)")
T(13,"TextBox 28","keep a satellite only if C/N₀ ≥ 30 dB-Hz")
T(13,"TextBox 29","Weak signals are often reflected or blocked, so their ranges are too long (+3.6 m)")
T(13,"TextBox 30","Small gain once the weights are right: 5.4 → 5.1 m")
T(13,"TextBox 31","8.6"); T(13,"TextBox 32","5.1 m")
T(13,"TextBox 34","9  Hatch filter†","(carrier smoothing)")
T(13,"TextBox 37","No gain (7.1 → 7.2 m): usable phase for only 45 % of ranges, typical run 2 s")
T(13,"TextBox 44","Smoother track: 5.4 → 4.8 m, vertical 10.4 → 7.8 m")
T(13,"TextBox 45","11.1"); T(13,"TextBox 46","4.8 m")
T(13,"TextBox 51","Bridges short bad periods: 4.0 m, vertical 5.5 m")
T(13,"TextBox 53","4.0 m")
T(13,"TextBox 55","12  EKF + Doppler","+ C/N₀ mask (best)")
T(13,"TextBox 56","C/N₀ ≥ 30 dB-Hz inside the filter update")
T(13,"TextBox 57","Clean ranges for the filter. ZUPT† gave no extra gain (4.6 → 4.6 m)")
T(13,"TextBox 58","Best: 3.75 m, vertical 4.25 m")
T(13,"TextBox 59","8.6, 11.1"); T(13,"TextBox 60","3.75 m")
T(13,"TextBox 8","Error: as on slide 12. All rows run in our Python code.  † Run in the group’s code (gnss-spp-python), on the same file")
notes(13,"RAIM uses a chi-square test on the residuals. On campus the raw test failed in most epochs, so we calibrated the variance factor from the data, 2.84, and now it only fires on real faults such as the E16 and G22 outliers: 6.8 to 5.4 metres. A 30 dB-Hz mask adds a little more. The Hatch filter, tested with our teammates' code, did not help because the carrier phase was usable for only 45 percent of the ranges. The Kalman filter with pseudoranges reaches 4.8 metres and with Doppler 4 metres. Adding the signal mask inside the filter gives our best model, 3.75 metres horizontal and 4.25 metres vertical. A zero-velocity update gave no extra gain.")
# ---------- slide 14
T(14,"TextBox 23","Gauss–Newton WLS, DOP, inter-system bias (4 systems), RAIM")
T(14,"TextBox 29","EKF (ZUPT tested)")
T(14,"TextBox 34","Ionosphere-free L1 + L2:","21.4 → 25.3 m")
T(14,"TextBox 36","GLONASS added:","20.8 → 23.0 m")
T(14,"TextBox 54","Our own additions: C/N₀ weighting, a calibrated χ² test, the 4σ EKF gate, two QZSS fixes.")
# ---------- slide 15
T(15,"TextBox 27","Horizontal difference (top) and satellites used (bottom)")
T(15,"TextBox 29","Best model:")
T(15,"TextBox 30",[("Median horizontal ",0),("1.57 m",1)])
T(15,"TextBox 31",[("95 % within ",0),("3.75 m",1)])
T(15,"TextBox 32","STD E / N / U = 1.5 / 1.4 / 2.0 m")
T(15,"TextBox 33","Vertical 95 % 4.25 m (WLS + RAIM:","5.4 m H, 10.4 m V, PDOP 1.14)")
img("image25.png","precision.png")
notes(15,"This is the precision of the whole walk. The reference is the F9P's own dual-frequency solution, about 1 metre accurate, so these are agreement figures, not absolute truth, and we only use epochs where it reports better than 3 metres. Our best model has a median of 1.57 metres and 95 percent within 3.75 metres horizontally and 4.25 metres vertically. Least squares alone, the orange dots, is noisier, with 5.4 metres at 95 percent. Two periods break the pattern: the start-up on the left, and a spike at minute 17. The next two slides explain them.")
# ---------- slide 17
T(17,"TextBox 29","Satellites 30 → 17")
T(17,"TextBox 30","C/N₀ 35 → 29")
T(17,"TextBox 31","PDOP 1.05 → 2.6")
T(17,"TextBox 32","Error: median 2 m, max 16 m")
T(17,"TextBox 33","Reason: walking under a building rooftop,","then a 45-s stop by the library and tall","trees. Sky blocked, remaining signals weak","and reflected (multipath / NLOS)")
T(17,"TextBox 34","All our solutions cut the corner the same","way, ~15 m west of the receiver: biased","signals cannot be smoothed away")
img("image27.png","curve.png")
notes(17,"The second problem is this spike. At 17:01 we walked under a building rooftop, the only route there, and then stopped for about 45 seconds next to the library and tall trees. The number of satellites dropped from 30 to 17 and the mean signal strength from 35 to 29 dB-Hz, but PDOP stayed good, at most 2.6. So geometry is not the cause: the remaining signals are reflected. Least squares jumps up to 28 metres. The filter reduces this to 15.7 metres, but all our solutions cut the corner about 15 metres west of the receiver, because biased ranges cannot be averaged away. The receiver's own track may also be less certain here.")
# ---------- slide 18
T(18,"TextBox 20","Reason: below 30 dB-Hz the 95 % residual is 8–13 m (reflected signals), above 40 dB-Hz ≈ 4 m. Fix: C/N₀ weights, 19.2 → 6.8 m")
# ---------- slide 19
T(19,"TextBox 20","Receiver clock drifts ≈ 110 m/s: the F9P does not steer its clock for raw data, so the clock is solved every epoch")
T(19,"TextBox 21","Inter-system biases are steady: BeiDou +6.4 m, Galileo −2.9 m, QZSS −0.9 m")
T(19,"TextBox 23","C37, C56, C58 had no valid ephemeris that day: excluded")
img("image29.png","clocks.png")
notes(19,"A few other things surprised us. The receiver clock drifts by about 110 metres every second. The F9P does not correct its clock when it outputs raw data, so we solve the clock every epoch and the filter carries the drift. The biases between systems are steady: BeiDou is about 6 metres behind GPS, Galileo and QZSS within 3 metres. The height is two to three times worse than the horizontal, because we only see satellites above us. Finally, one BeiDou satellite, C37, had a 60 millisecond jump in its raw pseudorange, about 18,000 kilometres, and three BeiDou satellites had no broadcast orbit that day, so they were excluded.")
# ---------- slide 20
rows={36:["WLS (C/N₀ weights + RAIM)","1.87","5.4","10.4","3.8","1.51 / 4.86","4.20"],
      44:["EKF, pseudorange only","1.77","4.8","7.8","3.2","0.70 / 3.26","1.62"],
      52:["EKF + Doppler","1.58","4.0","5.5","3.0","0.46 / 0.47","0.48"],
      60:["EKF + Doppler + ZUPT†","1.79","4.6","8.5","4.2","1.1 / 1.3","0.49"],
      68:["EKF + Doppler + mask (best)","1.57","3.75","4.25","2.1","0.59 / 0.42","0.53"]}
for st,vals in rows.items():
    for k,v in enumerate(vals): T(20,f"TextBox {st+k}",v)
T(20,"TextBox 17","Doppler: stop scatter 1.5 → 0.5 m")
T(20,"TextBox 18","ZUPT† adds nothing with Doppler")
img("image30.png","stop.png")
notes(20,"This table compares the filters. Each column is one way to judge them: agreement over the whole walk, agreement at the curve, scatter during the 45 second stop, and how rough the track is. The pseudorange-only filter is already smoother than least squares. Doppler is the biggest gain, because it measures the velocity directly: the scatter at the stop drops from 1.5 to half a metre. Masking signals below 30 dB-Hz inside the filter gives the best model on every accuracy column. The ZUPT row was run in our teammates' code and adds nothing once Doppler is used.")
# ---------- slide 21
T(21,"TextBox 21",[("Our SPP works:",1),(" 1.8 cm from RTKLIB",0)])
T(21,"TextBox 23",[("21.0 → 3.75 m:",1),(" C/N₀ weights, RAIM,",0)],"EKF + Doppler and a 30 dB-Hz mask")
T(21,"TextBox 35",[("More is not always better:",1),(" more satellites,",0)],"GLONASS, dual frequency, Hatch filter")
img("image31.png","conclusion.png")
notes(21,"To sum up. First, our own SPP is correct: with the same settings it agrees with RTKLIB to 1.8 centimetres, and the check even found two bugs. Second, on campus the surroundings, not the satellite geometry, set the error. Third, four changes together cut the 95 percent error from 21 metres with GPS alone to 3.75 metres: weighting by signal strength, fault exclusion, the Kalman filter with Doppler, and a 30 dB-Hz mask. Fourth, more is not always better. More satellites, GLONASS, dual frequency and carrier smoothing did not help on our walk, because the signals were weak and often interrupted. All of this uses only our own recording. Next we would repeat the walk as a closed loop after a warm-up, and add an IMU to bridge the blocked sections.")


# ================= v3: replication in our code + plain wording =================
T(9,"TextBox 14","We ran our code and RTKLIB with the same settings (Ch. 9.3): four systems, L1, 10° mask, Klobuchar,","Saastamoinen, broadcast orbits and RTKLIB’s own weights. All 1,939 epochs were compared.")
T(9,"TextBox 15",[("The two agree within ",0),("1.8 cm",1),(" in 95 % of epochs (median 0.2 mm). With GPS only, they agree within 0.2 mm.",0)],"The check also found two bugs in how we handled QZSS. Both are now fixed.")
notes(9,"Before we trust any result, we need to know that our code is correct. RTKLIB is the reference software from the course, so we ran RTKLIB and our code with exactly the same settings, including RTKLIB's own weights. With GPS only, the two agree within 0.2 millimetres. With all four systems, 95 percent of epochs agree within 1.8 centimetres. The comparison was also useful because it found two bugs in our QZSS handling. First, we marked QZSS satellites as unhealthy because of a flag that only concerns another signal. Second, RTKLIB gives QZSS its own clock offset. After both fixes, the results match. So every difference we show later comes from the method, not from a programming error.")
T(10,"TextBox 31",[("ZUPT: ",1),("tested in our code, no gain once Doppler is used",0)])
notes(10,"Least squares solves every epoch on its own and forgets the past. The extended Kalman filter keeps a state from one second to the next. The state has eleven unknowns: position, velocity, the receiver clock and its drift, and three biases between the systems. Each second the filter first predicts the new state with a constant-velocity model. It then corrects the prediction with the measurements. Pseudoranges correct the position, and Doppler measures the velocity directly. Measurements more than four sigma away from the prediction are rejected. We also added a zero-velocity update, which tells the filter that we stand still. It gave no extra gain once Doppler was used.")
T(11,"TextBox 24","Adding satellites helps only a little:","21.0 m with GPS, 19.1 m with 4 systems")
T(11,"TextBox 25","Weighting by C/N₀ gives the largest gain,","from 19.2 m to 6.8 m")
T(11,"TextBox 26","RAIM, the EKF and Doppler reach 4.0 m,","and 3.75 m with a 30 dB-Hz mask")
T(11,"TextBox 27","Tested, but little or no gain")
T(11,"TextBox 28","GLONASS: slightly better horizontally,","but a larger vertical error")
T(11,"TextBox 29","Ionosphere-free L1 + L2: clearly worse,","because the noise becomes three times larger")
notes(11,"To choose our settings, we changed one thing at a time and measured the difference to the receiver's own position, using only epochs where the receiver reports better than 3 metres. Adding satellites helps surprisingly little: going from GPS alone to four systems, with about 27 satellites, only brings the error from 21 to 19 metres. The largest gain comes from weighting each measurement by its signal strength, C over N zero, which brings it from 19.2 to 6.8 metres. RAIM, the Kalman filter and Doppler then reach 4 metres, and a 30 dB-Hz mask inside the filter gives our best result, 3.75 metres. We also ran the tests from our teammates in our own code. GLONASS gives a small horizontal gain, but the vertical error grows, because every GLONASS satellite has its own frequency and therefore its own hardware bias. The ionosphere-free combination removes the ionosphere but triples the noise, so it is clearly worse. The next two slides give the details.")
T(12,"TextBox 23","About 9 satellites above 15°. Enough for a position, but weak against reflected signals")
T(12,"TextBox 30","About 27 satellites, yet the error hardly changes: 21.0 → 19.1 m")
T(12,"TextBox 37","On the final WLS (row 7): mainly the height suffers, vertical 10.4 → 18.5 m")
T(12,"TextBox 44","Largest single gain: 19.2 → 6.8 m. Equal weights (OLS) are worse: 21.8 m")
T(12,"TextBox 48","5  WLS + GLONASS","(FDMA signals)")
T(12,"TextBox 51","On the final WLS: 5.4 → 5.1 m, but vertical 10.4 → 10.8 m")
T(12,"TextBox 53","5.1 m")
T(12,"TextBox 55","6  Ionosphere-free","combination")
T(12,"TextBox 58","On the final WLS (G, J, E): 9.0 → 15.7 m, 96 % of epochs solved")
T(12,"TextBox 60","15.7 m")
T(12,"TextBox 8","Error: horizontal difference to the receiver, 95 % of epochs where it reports < 3 m. All rows run in our own Python code")
notes(12,"This table and the next give the details behind the ladder. GPS alone gives 21 metres. Four systems give about 27 satellites, but the error only reaches 19 metres, because the extra satellites are blocked and reflected by the same buildings. Rows 3, 5 and 6 each change one part of our final least-squares solution. Without the Klobuchar model mainly the height suffers, from 10 to 18 metres. Weighting by signal strength gives the largest single gain, and equal weights are worse than both. GLONASS improves the horizontal result slightly but makes the height worse. The ionosphere-free combination is clearly worse, from 9 to almost 16 metres, because it triples the noise. All rows were run in our own code.")
T(13,"TextBox 34","9  Hatch filter","(carrier smoothing)")
T(13,"TextBox 37","Small gain on WLS (5.4 → 5.1 m), none in the EKF. Phase usable for 57 % of ranges, typical run 2 s")
T(13,"TextBox 39","5.1 m")
T(13,"TextBox 57","Clean ranges for the filter. ZUPT gave no extra gain (3.75 m with and without)")
T(13,"TextBox 8","Error: as on slide 12. All rows run in our own Python code, on the same recording")
notes(13,"RAIM uses a chi-square test on the residuals. On campus the standard test raised an alarm in most epochs, because the real noise is larger than the textbook value. We therefore calibrated the variance factor from our data, 2.84, and now the test only reacts to real faults such as the E16 and G22 outliers. The 30 dB-Hz mask adds a small gain. The Hatch filter smooths the pseudorange with the carrier phase. It helps a little in least squares, but the phase was continuous for only about two seconds at a time, so it adds nothing inside the Kalman filter. The Kalman filter reaches 4.8 metres with pseudoranges and 4 metres with Doppler. With the signal mask inside the filter, our best model reaches 3.75 metres horizontally and 4.25 metres vertically. The zero-velocity update gave no extra gain.")
T(14,"TextBox 32","Tested, small or no gain")
T(14,"TextBox 34","Ionosphere-free L1 + L2:","9.0 → 15.7 m")
T(14,"TextBox 36","GLONASS added: 5.4 → 5.1 m,","vertical 10.4 → 10.8 m")
T(14,"TextBox 38","Hatch filter (smoothing):","5.4 → 5.1 m, none in the EKF")
T(14,"TextBox 54","Our own additions: C/N₀ weighting, a calibrated χ² test, the 4σ EKF gate, two QZSS fixes, GLONASS orbits.")
notes(14,"We compared our work with all the lesson slides. On the left are the algorithms we use. In the middle are three that we tested in our own code, with small or no gain on our walk. On the right are the ones we could not do with this recording: precise point positioning needs orbit and clock products from outside, RTK needs a second receiver, and GNSS plus IMU needs an IMU. The BDGIM model is sent on BeiDou signals that our receiver did not record. One algorithm is still open: the Hopfield model, which does the same job as the Saastamoinen model we use. Now Speaker 3 will show how good the positions are and what went wrong.")
T(15,"TextBox 28","Reference: the receiver’s own dual-","frequency position (about 1 m), used","only where it reports < 3 m")
T(15,"TextBox 30",[("Half of the epochs within ",0),("1.57 m",1)])
T(15,"TextBox 31",[("95 % within ",0),("3.75 m",1)])
T(15,"TextBox 33","Height is weaker: 95 % within 4.25 m")
T(16,"TextBox 30","Satellites used rise from about 11","to 24 in the first four minutes")
T(16,"TextBox 31","The receiver’s own position needs","3.6 minutes to get below 3 m")
T(16,"TextBox 33","We walked out of a building right","after switching on, with no warm-up")
T(16,"TextBox 34","Orbits were still being decoded, and","part of the sky was blocked")
img("image26.png","coldstart.png")
notes(16,"The first problem is the start. We switched the receiver on and walked straight out of a building. The top chart shows the satellites our code could use. In the first minute there are about 11, and it takes four minutes to reach 24, because the receiver must first decode each satellite's orbit from the signal, and part of the sky was blocked. The bottom chart is the receiver's own accuracy estimate. It starts at over a thousand metres and needs 3.6 minutes to fall below 3 metres. Our own code already has a position after 6 seconds, but with fewer satellites. The lesson is simple: warm up for five minutes in open sky. We only use the receiver as a reference once it reports better than 3 metres.")
T(17,"TextBox 29","Satellites drop from 30 to 17")
T(17,"TextBox 30","Signals weaken from 35 to 29 dB-Hz")
T(17,"TextBox 31","PDOP stays good, at most 2.6")
T(17,"TextBox 32","Best model: up to 16 m off")
T(17,"TextBox 33","Reason: under the building rooftop","and beside the library and trees, the","direct signals are blocked, and the","remaining ones are reflected")
T(17,"TextBox 34","All solutions pass about 15 m west","of the receiver. Filtering removes","noise, but not a shared bias")
T(18,"TextBox 18","Expected (Ch. 7): position error = PDOP × range error, so the error should follow PDOP")
T(18,"TextBox 19",[("Found on campus: the correlation with PDOP is only ",0),("r = 0.24",1),(". The error follows signal strength",0)])
T(18,"TextBox 20","Below 30 dB-Hz, 95 % of residuals reach 12–37 m. Above 40 dB-Hz they stay near 5 m. This is why we weight by C/N₀")
img("image28.png","signal_pdop.png")
notes(18,"The course formula says that the position error equals PDOP times the range error, so we expected the error to follow PDOP. On campus it hardly does: the correlation is only 0.24. What follows the error is signal strength. On the left, the residuals grow quickly below 30 dB-Hz, up to 37 metres, while above 40 dB-Hz they stay near 5 metres. Weak signals are usually reflected, so they travel a longer path. This is why weighting by signal strength gave the largest gain on slide 11.")
T(19,"TextBox 20","The receiver clock drifts by about 110 m/s, so we estimate the clock again in every epoch")
T(19,"TextBox 21","The biases between systems stay steady: BeiDou +6.4 m, Galileo −2.9 m, QZSS −0.9 m")
T(19,"TextBox 22","Height is 2–3 times worse than horizontal, because no satellites are below the horizon")
T(19,"TextBox 23","C37, C56 and C58 had no valid orbit that day, so we could not use them")
rows4=["EKF + Doppler + ZUPT","1.58","4.0","5.5","3.0","0.46 / 0.48","0.48"]
for k,v in enumerate(rows4): T(20,f"TextBox {60+k}",v)
T(20,"TextBox 18","ZUPT adds nothing with Doppler")
notes(20,"This table compares the filters in four ways: agreement over the whole walk, agreement at the curve, the scatter while we stood still for 45 seconds, and how jumpy the track is. The filter with pseudoranges only is already smoother than least squares. Doppler gives the largest gain, because it measures the velocity directly. The scatter during the stop falls from 1.5 metres to half a metre, and the track becomes about nine times smoother. The zero-velocity update adds nothing on top of Doppler. Masking signals below 30 dB-Hz inside the filter gives the best model on every accuracy column.")
T(21,"TextBox 22",[("Surroundings, not geometry,",1),(" set the error on",0)],"campus (PDOP: r = 0.24)")
T(21,"TextBox 35",[("More is not always better:",1),(" GLONASS,",0)],"dual frequency, Hatch filter and ZUPT")
T(21,"TextBox 20","Horizontal difference, 95 % of epochs")
notes(21,"To sum up. First, our own SPP is correct: with the same settings it agrees with RTKLIB within 1.8 centimetres, and the check even found two bugs. Second, on campus the surroundings, not the satellite geometry, set the error. Third, four steps together cut the error from 21 metres with GPS alone to 3.75 metres: weighting by signal strength, RAIM, the Kalman filter with Doppler, and a 30 dB-Hz mask. Fourth, more is not always better. GLONASS, dual frequency, the Hatch filter and the zero-velocity update gave little or no gain on our walk, because the signals were weak and often interrupted. All of this uses only our own recording. Next time we would warm up for five minutes, walk a closed loop, and add an IMU for the blocked sections.")


T(9,"TextBox 15",[("The two agree within ",0),("1.8 cm",1),(" in 95 % of epochs. With GPS only, they agree within 0.2 mm.",0)],"The check also found two bugs in how we handled QZSS. Both are now fixed.")
T(11,"TextBox 24","More satellites help only a little:","21.0 m (GPS) to 19.1 m (4 systems)")
T(11,"TextBox 25","C/N₀ weighting gives the largest gain:","from 19.2 m to 6.8 m")
T(11,"TextBox 26","RAIM, EKF and Doppler reach 4.0 m,","and 3.75 m with a 30 dB-Hz mask")
T(11,"TextBox 28","GLONASS: small horizontal","gain, larger vertical error")
T(11,"TextBox 29","Ionosphere-free: clearly worse,","noise three times larger")
T(15,"TextBox 28","Reference: the receiver’s own","two-frequency position (≈1 m),","used where it reports < 3 m")
T(15,"TextBox 30",[("Median ",0),("1.57 m",1)])
T(17,"TextBox 29","Satellites 30 → 17")
T(17,"TextBox 30","C/N₀ 35 → 29")
T(17,"TextBox 31","PDOP 1.05 → 2.6")
T(17,"TextBox 32","Error: up to 16 m")
T(18,"TextBox 20","Below 30 dB-Hz the 95 % residual is 12–37 m, above 40 dB-Hz about 5 m, so we weight by C/N₀")
T(19,"TextBox 21","System biases stay steady: BeiDou +6.4 m, Galileo −2.9 m, QZSS −0.9 m")
T(19,"TextBox 23","C37, C56, C58 had no valid orbit that day: not used")
T(21,"TextBox 20","Horizontal difference, 95 %")


# ================= v4: slide 14 moved to the end as appendix A3 =================
NEW_ORDER=[1,2,3,4,5,6,7,8,9,10,11,12,13,15,24,16,17,18,19,20,25,21,22,23,14]
def page_box(n):
    t=doc(f"slides/slide{n}.xml")
    for sp in t.iter('{%s}sp'%P):
        off=sp.find('.//a:off',ns); txt=''.join(sp.itertext()).strip()
        if off is not None and int(off.get('x'))/E>18.9 and int(off.get('y'))/E>10.3 and txt.isdigit(): return sp.find('.//p:cNvPr',ns).get('name')
for pos,n in enumerate(NEW_ORDER,1):
    if pos!=n: T(n,page_box(n),str(pos))
T(14,"TextBox 6","A3")
T(14,"TextBox 7","Appendix: lesson algorithms used")
T(14,"TextBox 11","Speaker 2 · Q&A")
notes(14,"Backup slide, for questions only. It maps our project to the lesson slides. On the left are the algorithms we use. In the middle are three that we tested in our own code, with small or no gain on our walk. On the right are the ones we could not do with this recording: precise point positioning needs orbit and clock products from outside, RTK needs a second receiver, and GNSS plus IMU needs an IMU.")
t13=doc("notesSlides/notesSlide13.xml")
for sp in t13.iter('{%s}sp'%P):
    ph=sp.find('.//p:ph',ns)
    if ph is not None and ph.get('type')=='body':
        r=sp.findall('.//a:r',ns)[-1]; tx=r.find('a:t',ns); tx.text=tx.text+" Now Speaker 3 will show how good the positions are and what went wrong."


# ================= v5: statement titles, route slide, limitations slide, question, A2 =================
def find_by_text(n, pattern):
    t=doc(f"slides/slide{n}.xml")
    for sp in t.iter('{%s}sp'%P):
        if re.fullmatch(pattern, ''.join(sp.itertext()).strip()): return sp.find('.//p:cNvPr',ns).get('name')
    raise KeyError((n,pattern))
def set_width(n,name,w):
    shape(n,name).find('.//a:xfrm/a:ext',ns).set('cx',str(int(w*E)))
def remove_shape(n,name):
    sp=shape(n,name); sp.getparent().remove(sp)
def clone_shape(n,src,x,y,w,h):
    sp=shape(n,src); new=copy.deepcopy(sp); t=doc(f"slides/slide{n}.xml")
    mx=max(int(c.get('id')) for c in t.getroot().iter('{%s}cNvPr'%P))
    c=new.find('.//p:cNvPr',ns); c.set('id',str(mx+1)); c.set('name',f"TextBox {mx+1}")
    new.find('.//a:xfrm/a:off',ns).set('x',str(int(x*E))); new.find('.//a:xfrm/a:off',ns).set('y',str(int(y*E)))
    new.find('.//a:xfrm/a:ext',ns).set('cx',str(int(w*E))); new.find('.//a:xfrm/a:ext',ns).set('cy',str(int(h*E)))
    sp.getparent().append(new); return f"TextBox {mx+1}"
def retarget_image(n, old_media, src):
    relp=U+f"slides/_rels/slide{n}.xml.rels"; r=open(relp).read(); new=f"new_s{n}_{src}"
    assert old_media in r,(n,old_media); shutil.copy(F+src,U+"media/"+new)
    open(relp,"w").write(r.replace("../media/"+old_media,"../media/"+new))
def set_cell(n,row,col,text):
    t=doc(f"slides/slide{n}.xml"); trs=list(t.iter('{%s}tr'%A)); tc=list(trs[row].iter('{%s}tc'%A))[col]
    fill_body(tc.find('a:txBody',ns),[text])

TITLES={3:("The assignment","The assignment and our question"),
 4:("Hardware setup","Hardware: one receiver, raw data every second"),
 5:("Recording the raw data","The raw file keeps every measurement"),
 6:("Decoding the raw file with our own code","Our decoder reads the same values as RTKLIB"),
 7:("The recorded walk","A 32-minute walk with about 27 satellites"),
 8:("SPP algorithm design","Our SPP: weighted least squares, 7 unknowns"),
 9:("Implementation check","Verification: our code matches RTKLIB"),
 10:("Extended Kalman filter \\(EKF\\) design","The EKF carries position and velocity forward"),
 11:("Choosing the algorithms","C/N₀ weighting gives the largest gain"),
 12:("Algorithms in detail: weighted least squares \\(WLS\\)","Least squares: what each change did"),
 13:("Algorithms in detail: RAIM, C/N₀ mask, Hatch filter, EKF","RAIM and filtering: what each change did"),
 15:("Precision of the walk","Validation: 95 % of the walk within 3.75 m"),
 16:("Problem 1: cold start","Problem 1: the receiver needs a warm-up"),
 17:("Problem 2: error spike at the “high curve”","Problem 2: under the rooftop, up to 16 m off"),
 18:("Problem 3: signal strength vs. PDOP","Problem 3: weak signals, not PDOP, drive the error"),
 19:("Other unexpected phenomena","Other findings: clock drift and steady biases"),
 20:("Solution: what the extended Kalman filter fixes","Doppler in the EKF steadies the track")}
# duplicated slides still carry their source titles: rename them first
T(24,find_by_text(24,"Problem 2: error spike at the “high curve”"),"Large differences come from two places")
T(25,find_by_text(25,"Conclusions"),"Limitations"); set_width(25,"TextBox 19",12.0)
for n,(old,new) in TITLES.items():
    nm=find_by_text(n,old); T(n,nm,new); set_width(n,nm,13.5)
for n,lab in zip([15,24,16,17,18,19,20,25,21],[f"3.{i}" for i in range(1,10)]):
    T(n,find_by_text(n,r"3\.\d"),lab)

# slide 3: research question
q=clone_shape(3,"TextBox 25",1.0,8.6,18.2,0.5)
T(3,q,[("Our question: ",1),("how precise is our own SPP on a real campus walk, and what limits it?",0)])
# slide 11: what the reference is
T(11,"TextBox 23","Difference to the receiver’s own position (≈1 m), 95 % of epochs where it reports < 3 m")

# ---- new slide 24: route coloured by difference (copy of slide 17) ----
T(24,"TextBox 26","16:44–17:17")
T(24,"TextBox 27","Best model: where (left) and when (right). Colour = difference to the receiver")
set_width(24,"TextBox 27",8.5)
T(24,"TextBox 28","Two places stand out")
for nm in ("TextBox 29","TextBox 30","TextBox 31","TextBox 32"): set_width(24,nm,6.4)
T(24,"TextBox 29","A  Start: the reference is still settling")
T(24,"TextBox 30","B  Rooftop and library stop: up to 16 m")
T(24,"TextBox 31","Elsewhere: median 1–2 m")
T(24,"TextBox 32","Shown: 1,917 epochs with a receiver fix")
T(24,"TextBox 33","Away from buildings and roofs the","difference stays below 2 m most of","the time: the method works when","the sky is open")
T(24,"TextBox 34","The next slides explain A and B,","then why weak signals matter")
retarget_image(24,"image27.png","route_error.png")
notes(24,"Before we look at the problems one by one, here is where they happen. On the left is the route of our best model, coloured by its difference to the receiver. On the right is the same difference over time. Most of the walk is green or yellow, within about 2 metres. Two places stand out. A is the start, where the receiver's own position was still settling, so even the reference is uncertain there. B is the building rooftop and the stop next to the library, where we are up to 16 metres off. The next slides explain both places, and then why weak signals cause this.")

# ---- new slide 25: limitations (copy of slide 21) ----
remove_shape(25,"TextBox 26")
T(25,"TextBox 20","Best model, 95 % horizontal difference")
set_width(25,"TextBox 21",7.8)
T(25,"TextBox 21",[("No true position:",1),(" only the receiver’s (≈1 m)",0)])
T(25,"TextBox 22",[("Optimistic filter:",1),(" with every epoch, the",0)],"95 % value grows from 3.75 to 6.76 m")
T(25,"TextBox 23",[("Tuned on the same walk:",1),(" the 2.84",0)],"factor and the 30 dB-Hz mask")
T(25,"TextBox 35",[("One recording:",1),(" 32 minutes, one",0)],"afternoon, one receiver")
T(25,"TextBox 24",[("No IMU:",1),(" blocked sections such as B",0)],"cannot be bridged")
remove_shape(25,"TextBox 25")
retarget_image(25,"image31.png","limits.png")
notes(25,"Before the conclusions, we want to be clear about what our numbers can and cannot show. First, we never knew the true position. We compare with the receiver's own position, which is about one metre accurate. Second, we only judge epochs where the receiver reports better than 3 metres. That removes the hardest moments. If we keep every epoch with a fix, the median hardly changes, from 1.57 to 1.71 metres, but the 95 percent value grows from 3.75 to 6.76 metres. So our headline number is optimistic. Third, we chose the variance factor and the 30 dB-Hz mask on the same walk that we evaluate. Fourth, it is one recording, one afternoon, one receiver, and without an IMU we cannot bridge blocked sections like B.")

# ---- notes that mention verification / validation ----
notes(9,"Before we trust any result, we need to know that our code is correct. We call this verification. RTKLIB is the reference software from the course, so we ran RTKLIB and our code with exactly the same settings, including RTKLIB's own weights. With GPS only, the two agree within 0.2 millimetres. With all four systems, 95 percent of epochs agree within 1.8 centimetres. The comparison also found two bugs in our QZSS handling. First, we marked QZSS satellites as unhealthy because of a flag that only concerns another signal. Second, RTKLIB gives QZSS its own clock offset. After both fixes, the results match. So every difference we show later comes from the method, not from a programming error.")
notes(15,"Verification showed that the code is correct. Validation asks whether the positions are good. We never knew the true position, so we compare with the receiver's own dual-frequency position, which is about one metre accurate, and only where it reports better than 3 metres. Our best model has a median of 1.57 metres, and 95 percent of epochs are within 3.75 metres horizontally and 4.25 metres vertically. Least squares alone, the orange dots, is noisier, with 5.4 metres at 95 percent. Two periods break the pattern: the start and a spike at minute 17. The next slide shows where they are on campus.")
notes(3,"The task had four parts: collect data, design our own SPP, analyse the precision and explain the problems. Behind them is one question: how precise is our own SPP on a real campus walk, and what limits it? We recorded 32 minutes and about 2 kilometres. Our code agrees with RTKLIB within 1.8 centimetres, our best model has a median difference of 1.6 metres to the receiver, and we found three problems and tested four fixes. Precision itself is not graded, so we did not avoid trees and buildings.")
notes(21,"So, our question was: how precise is our own SPP on a real campus walk, and what limits it? First, our own SPP is correct: with the same settings it agrees with RTKLIB within 1.8 centimetres. Second, on campus the surroundings, not the satellite geometry, set the error. Third, four steps cut the 95 percent difference from 21 metres with GPS alone to 3.75 metres: weighting by signal strength, RAIM, the Kalman filter with Doppler, and a 30 dB-Hz mask. Fourth, more is not always better. GLONASS, dual frequency, the Hatch filter and the zero-velocity update gave little or no gain on our walk. For future work, we would record a second walk after a five-minute warm-up and judge it against a surveyed point, because we only had one recording. We would also add an IMU for the blocked sections. Thank you.")

# ---- appendix A2: our own files ----
T(23,"TextBox 14","RINEX is the standard text format: RTKLIB convbin converts the .ubx file, and our own Python code reads it")
T(23,"TextBox 29","convbin"); T(23,"TextBox 33","RINEX"); T(23,"TextBox 34",".obs, .nav"); T(23,"TextBox 39","our Python")
rowsA2=[("1 Record","zedf9p_campus_20261216_164440.ubx","Raw data from our walk, 10.3 MB"),
 ("2 Convert","convbin → .obs, .nav","RINEX: measurements, orbits, Klobuchar values"),
 ("","rinex_obs.py, rinex_nav.py, glonass.py","Our readers for measurements and orbits"),
 ("","sat_orbit.py, atmosphere.py","Satellite orbit and clock, ionosphere, troposphere"),
 ("3 Our SPP","spp.py","WLS, χ² test and RAIM, one position per epoch"),
 ("4 Filter","ekf.py, ekf_zupt.py, hatch.py","Kalman filter with Doppler, ZUPT, Hatch filter"),
 ("5 Check","step2_rtklib_check.py","Our SPP against RTKLIB, same settings"),
 ("","step4_improvement_ladder.py, step7_group_replication.py","The ladder and every tested option"),
 ("6 Plot","make_figs.py → *.png","The figures in these slides")]
for i,row in enumerate(rowsA2,1):
    for j,v in enumerate(row):
        if v: set_cell(23,i,j,v)
notes(23,"Backup slide, for questions only. A UBX file is the raw recording from the u-blox receiver. It is binary, so it needs a decoder. RTKLIB's convbin converts it into the standard RINEX format, and our own Python code reads those files. Our teammates also wrote a decoder of their own, and it gives the same measurements as convbin to half a millimetre. The table lists the files of our pipeline, from the raw recording to the figures.")


set_width(24,"TextBox 28",6.0)
set_width(25,"TextBox 20",7.0)
T(23,"TextBox 14","RINEX is the standard text format: convbin writes it, our own Python code reads it")


T(21,"TextBox 25",[("Next:",1),(" a second walk after a warm-up,",0)],"judged against a surveyed point, and","an IMU for the blocked sections")


_t25=doc("slides/slide25.xml").getroot().find('.//p:spTree',ns)
for _g in list(_t25):
    _c=_g.find('.//p:cNvPr',ns)
    if _c is not None and _c.get('name')=="Group 16": _t25.remove(_g)
shape(21,"TextBox 26").find('.//a:xfrm/a:off',ns).set('y',str(int(9.0*E)))


# ================= v6: no chapter references =================
T(8,"TextBox 29","RAWX, SFRBX,","two decoders agree")
T(8,"TextBox 38","position, clock,","relativity, TGD")
T(8,"TextBox 47","Sagnac, Klobuchar,","Saastamoinen")
T(8,"TextBox 56","Gauss–Newton,","7 unknowns")
T(8,"TextBox 65","do the residuals","fit the noise?")
T(9,"TextBox 14","We ran our code and RTKLIB with the same settings: four systems, L1, 10° mask, Klobuchar,","Saastamoinen, broadcast orbits and RTKLIB’s own weights. All 1,939 epochs were compared.")
remove_shape(10,"TextBox 24")
for n in (12,13):
    remove_shape(n,find_by_text(n,"Lesson"))
    t=doc(f"slides/slide{n}.xml")
    for sp in list(t.iter('{%s}sp'%P)):
        txt=''.join(sp.itertext()).strip()
        if re.fullmatch(r"\d+(\.\d+)?(, \d+(\.\d+)?)*",txt) and int(sp.find('.//a:off',ns).get('x'))/E>12 and int(sp.find('.//a:off',ns).get('x'))/E<17:
            sp.getparent().remove(sp)
for nm in [f"TextBox {i}" for i in (16,18,20,22,24,26,28,33,35,37,42,44,46,48)]:
    remove_shape(14,nm)
T(14,"TextBox 8","Compared with all SE5227 lesson slides so far")
T(14,"TextBox 53",[("Still open: ",1),("the Hopfield troposphere model. It does the same job as Saastamoinen.",0)])
T(18,"TextBox 18","Expected from the course: position error = PDOP × range error, so the error should follow PDOP")
T(22,"TextBox 12","General guide based on the RTKLIB on Linux part of the course")


for nm in [f"TextBox {i}" for i in (17,19,21,23,25,27,29,34,36,38,43,45,47,49)]:
    x=shape(14,nm).find('.//a:xfrm',ns); o=x.find('a:off',ns); e=x.find('a:ext',ns)
    o.set('x',str(int(o.get('x'))-int(1.2*E))); e.set('cx',str(int(e.get('cx'))+int(1.2*E)))
T(12,find_by_text(12,r"I = 0.*"),"I = 0  instead of  I = F·[5 ns + A·cos(…)]")

exec(open("/home/claude/deck/work/details.py").read())
for p,t in docs.items(): t.write(U+p,xml_declaration=True,encoding="UTF-8",standalone=True)
# equation image on slide 8
im=Image.open(F+"eq_state.png"); h=90; w=round(im.size[0]*h/im.size[1]); im=im.resize((w,h),Image.LANCZOS); im.save(U+"media/image18.png")
f=w/701
s=open(U+"slides/slide8.xml").read()
for v in ("5925947","5925934","4444451"): s=s.replace(f'"{v}"',f'"{round(int(v)*f)}"')
open(U+"slides/slide8.xml","w").write(s)
print("done", f)

# ---- v4 file-level edits: slide order and contents slide ----
pres=open(U+"presentation.xml").read()
ids={}
rels=open(U+"_rels/presentation.xml.rels").read()
for m in re.finditer(r'<p:sldId id="(\d+)" r:id="(rId\d+)"/>',pres):
    tgt=re.search(r'Id="%s"[^>]*Target="slides/slide(\d+)\.xml"'%m.group(2),rels) or re.search(r'Target="slides/slide(\d+)\.xml"[^>]*Id="%s"'%m.group(2),rels)
    ids[int(tgt.group(1))]=m.group(0)
lst="".join(ids[n] for n in NEW_ORDER)
pres=re.sub(r'(<p:sldIdLst>).*?(</p:sldIdLst>)',lambda m:m.group(1)+lst+m.group(2),pres,flags=re.S)
open(U+"presentation.xml","w").write(pres)
s2=open(U+"slides/slide2.xml").read()
app=[b for a,b in TOC_REPL if a.startswith("(")][0]
for a,b in [(TOC_REPL[0][0],TOC_REPL[0][1]),(TOC_REPL[1][0],TOC_REPL[1][1]),
            (">WLS, RTKLIB check, EKF, all algorithms, lesson check<",">WLS, RTKLIB check, EKF, all algorithms<"),
            (TOC_REPL[2][0],TOC_REPL[2][1]),(">(slides 22–23): Raspberry Pi server, data files<",">"+app+": Raspberry Pi server, data files, course algorithms<")]:
    assert a in s2,a; s2=s2.replace(a,b)
open(U+"slides/slide2.xml","w").write(s2)
print("reordered")
