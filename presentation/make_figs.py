import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
for f in fm.findSystemFonts():
    if "Inter" in f: fm.fontManager.addfont(f)
plt.rcParams.update({"font.family":"Inter","font.size":14,"axes.spines.top":False,"axes.spines.right":False,
    "axes.edgecolor":"#555","axes.labelcolor":"#333","xtick.color":"#444","ytick.color":"#444","savefig.dpi":200})
DG,MG,LG,GR,OR,RD="#044622","#3C8D77","#7FB5A5","#B9C2BD","#E07B24","#C0392B"
SYS={"G":DG,"C":OR,"E":"#3A6EA5","J":"#8E5AA8"}
O="out/"
tr=pd.read_csv("tracks_for_slides.csv",parse_dates=["time_bj"]); tr["hms"]=tr.time_bj.dt.strftime("%H:%M:%S")
t0=pd.Timestamp("2026-12-16 16:44:41"); tr["min"]=(tr.time_bj-t0).dt.total_seconds()/60
lad=[("1  GPS only, elevation weights, 15° mask",21.0,GR),("2  + BeiDou",19.3,GR),("3  + Galileo + QZSS (4 systems)",19.1,GR),
     ("4  10° elevation mask",19.2,GR),("5  C/N₀ weights",6.8,OR),("6  + RAIM (calibrated χ² FDE)",5.4,LG),
     ("7  EKF, pseudorange",4.8,LG),("8  EKF + Doppler",4.0,MG),("8 + 30 dB-Hz mask (best)",3.75,DG)]

# 1 ladder
fig,ax=plt.subplots(figsize=(10.75,4.92))
y=np.arange(len(lad))[::-1]
ax.barh(y,[v for _,v,_ in lad],color=[c for *_,c in lad],height=0.62)
for yi,(l,v,c) in zip(y,lad):
    ax.text(v+0.3,yi,f"{v:.1f} m" if v!=3.75 else "3.75 m",va="center",fontsize=15,fontweight="bold",color=DG if c in(DG,MG) else ("#B35A10" if c==OR else "#333"))
ax.set_yticks(y); ax.set_yticklabels([l for l,*_ in lad],fontsize=15)
ax.set_xlim(0,24); ax.set_xlabel("Horizontal difference to the receiver, 95 % of epochs (m)")
ax.spines["left"].set_visible(False); ax.tick_params(axis="y",length=0)
ax.annotate("biggest single gain\n19.2 → 6.8 m",xy=(9.6,y[4]),xytext=(12.5,y[4]),fontsize=11,color="#B35A10",
            va="center",arrowprops=dict(arrowstyle="->",color="#B35A10"))
fig.tight_layout(); fig.savefig(O+"ladder.png"); plt.close()

# 2 rtklib histogram
r=pd.read_csv("rtklib_comparison.csv"); m=r[(r.weights=="rtklib")&(r.case.str.contains("BeiDou"))].dH*1000
fig,ax=plt.subplots(figsize=(10.96,5.78))
bins=np.arange(0,22,1.0); vals=np.clip(m,0,20.5)
ax.hist(vals,bins=bins,color=MG,edgecolor="white")
ax.set_yscale("log"); ax.set_xlabel("Horizontal difference, our SPP − RTKLIB (mm)"); ax.set_ylabel("Epochs (log scale)")
ax.set_xticks([0,5,10,15,20]); ax.set_xticklabels(["0","5","10","15","> 20"])
q50,q95,mx=np.median(m),np.quantile(m,.95),m.max()
ax.axvline(q95,color=OR,ls="--",lw=1.5); ax.text(q95-0.3,40,f"95 %: {q95:.0f} mm",color="#B35A10",fontsize=15,ha="right")
ax.text(0.14,0.97,f"4 systems (G, J, E, C), {len(m):,} epochs\nmedian {q50:.1f} mm · max {mx:.0f} mm\nGPS only: 95 % 0.2 mm",transform=ax.transAxes,ha="left",va="top",fontsize=15,color="#333")
fig.tight_layout(); fig.savefig(O+"rtklib_hist.png"); plt.close()

# 3 skyplot
s=pd.read_csv("sky.csv")
fig=plt.figure(figsize=(7.08,7.08)); ax=fig.add_subplot(projection="polar")
ax.set_theta_zero_location("N"); ax.set_theta_direction(-1)
th=np.linspace(0,2*np.pi,200); ax.fill_between(th,80,90,color="#DDDDDD",zorder=0)
for sat,g in s.groupby("sat"):
    col=SYS[sat[0]]; ax.plot(np.radians(g.az),90-g.el,color=col,lw=1.6,alpha=0.8)
    last=g.iloc[-1]
    if last.el>0:
        ax.scatter(np.radians(last.az),90-last.el,s=210,color=col,zorder=3,edgecolor="white")
        ax.text(np.radians(last.az),90-last.el,sat,fontsize=6.5,color="white",ha="center",va="center",zorder=4,fontweight="bold")
ax.set_rlim(0,90); ax.set_rticks([0,30,60,80]); ax.set_yticklabels(["90°","60°","30°","10°"],fontsize=8,color="#777")
ax.set_xticks(np.radians([0,90,180,270])); ax.set_xticklabels(["N","E","S","W"],fontsize=13,fontweight="bold")
from matplotlib.lines import Line2D
ax.legend([Line2D([],[],color=SYS[k],lw=3) for k in "GCEJ"],["GPS","BeiDou","Galileo","QZSS"],loc="lower left",bbox_to_anchor=(-0.08,-0.08),fontsize=10,frameon=False)
fig.tight_layout(); fig.savefig(O+"skyplot.png",transparent=False); plt.close()

# 4 precision time series
fig,(a1,a2)=plt.subplots(2,1,figsize=(11.42,6.3),sharex=True,gridspec_kw={"height_ratios":[3,1]})
w=tr[tr.solution=="WLS + FDE"]; b=tr[tr.solution=="Best model"]
for a in (a1,a2):
    a.axvspan(0,4,color="#EEEEEE"); a.axvspan((pd.Timestamp("2026-12-16 17:01:40")-t0).total_seconds()/60,(pd.Timestamp("2026-12-16 17:02:15")-t0).total_seconds()/60,color="#F7D7D7")
a1.scatter(w["min"],w.dH,s=5,color=OR,label="WLS + RAIM",alpha=0.7)
a1.plot(b["min"],b.dH,color=DG,lw=1.3,label="Best model (EKF + Doppler + mask)")
a1.set_ylim(0,20); a1.set_ylabel("Horizontal diff. (m)"); a1.legend(loc="upper right",frameon=False,markerscale=3)
a1.text(0.3,18.3,"start-up",fontsize=10,color="#666"); a1.text(17.6,18.3,"rooftop",fontsize=10,color=RD)
a2.plot(w["min"],w.n_sat,color=DG,lw=1); a2.set_ylabel("Satellites"); a2.set_xlabel("Minutes since 16:44:41"); a2.set_ylim(0,35)
fig.tight_layout(); fig.savefig(O+"precision.png"); plt.close()

# 5 curve zoom
win=tr[(tr.hms>="17:00:40")&(tr.hms<="17:03:20")]
fig,ax=plt.subplots(figsize=(10.16,5.7))
ref=win[win.solution=="WLS + FDE"]
ax.plot(ref.ref_E,ref.ref_N,color=GR,lw=6,label="Receiver (NAV-PVT)",solid_capstyle="round")
ax.scatter(ref.E,ref.N,s=14,color=OR,label="WLS + RAIM",zorder=3)
e=win[win.solution=="EKF + Doppler"]; ax.plot(e.E,e.N,color=MG,lw=1.8,label="EKF + Doppler")
bb=win[win.solution=="Best model"]; ax.plot(bb.E,bb.N,color=DG,lw=2.2,label="Best model")
st=bb[(bb.hms>="17:02:16")&(bb.hms<="17:02:58")]
ax.scatter(st.E.mean(),st.N.mean(),marker="*",s=260,color=RD,zorder=5,label="45-s stop")
ax.set_aspect("equal","datalim"); ax.set_xlabel("East (m)"); ax.set_ylabel("North (m)"); ax.legend(frameon=False,fontsize=10,loc="best")
fig.tight_layout(); fig.savefig(O+"curve.png"); plt.close()

# 6 clocks
cl=pd.read_csv("clocks_for_slides.csv",parse_dates=["time_bj"]); cl["min"]=(cl.time_bj-t0).dt.total_seconds()/60
fig,(a1,a2)=plt.subplots(1,2,figsize=(13.29,5.65))
a1.plot(cl["min"],cl.b_G/1000,color=DG,lw=1.5); a1.set_title("Receiver clock runs free: ≈ 110 m/s",fontsize=13)
a1.set_xlabel("Minutes"); a1.set_ylabel("Receiver clock (km of range)")
late=cl[(cl["min"]>8)&(cl["min"]<31.5)]
for k,lab in [("isb_C","BeiDou − GPS"),("isb_E","Galileo − GPS"),("isb_J","QZSS − GPS")]:
    a2.plot(late["min"],late[k].rolling(15,center=True).median(),color=SYS[k[-1]],lw=1.6,label=f"{lab}: {late[k].mean():+.1f} m")
a2.axhline(0,color="#999",lw=0.8); a2.set_title("Inter-system biases: steady",fontsize=13); a2.set_xlabel("Minutes"); a2.set_ylabel("Bias (m), 15-s median")
a2.legend(frameon=False,fontsize=11)
fig.tight_layout(); fig.savefig(O+"clocks.png"); plt.close()

# 7 stop scatter
fig,axs=plt.subplots(1,3,figsize=(9.74,2.77),sharex=True,sharey=True)
for a,(nm,col,lab) in zip(axs,[("WLS + FDE",OR,"Least squares + RAIM"),("EKF + Doppler",MG,"EKF + Doppler"),("Best model",DG,"Best model")]):
    g=tr[(tr.solution==nm)&(tr.hms>="17:02:16")&(tr.hms<="17:02:58")]
    a.scatter(g.E-g.E.mean(),g.N-g.N.mean(),s=9,color=col)
    a.set_title(f"{lab}\nSTD E {g.E.std():.2f} m, N {g.N.std():.2f} m",fontsize=10); a.set_aspect("equal")
    a.set_xlim(-5,5); a.set_ylim(-5,5); a.set_xlabel("East (m)",fontsize=8); a.tick_params(labelsize=7)
axs[0].set_ylabel("North (m)",fontsize=8)
fig.tight_layout(); fig.savefig(O+"stop.png"); plt.close()

# 8 conclusion bars
cb=[("GPS only",21.0,GR),("4 systems",19.1,GR),("C/N₀\nweights",6.8,OR),("+ RAIM",5.4,LG),("EKF +\nDoppler",4.0,MG),("+ 30 dB-Hz\nmask",3.75,DG)]
fig,ax=plt.subplots(figsize=(9.58,7.14))
x=np.arange(len(cb)); ax.bar(x,[v for _,v,_ in cb],color=[c for *_,c in cb],width=0.65)
for xi,(l,v,c) in zip(x,cb): ax.text(xi,v+0.4,f"{v:.2f} m" if v==3.75 else f"{v:.1f} m",ha="center",fontsize=16,fontweight="bold",color="#222")
ax.set_xticks(x); ax.set_xticklabels([l for l,*_ in cb],fontsize=15); ax.set_yticks([]); ax.spines["left"].set_visible(False)
ax.set_ylim(0,24); fig.tight_layout(); fig.savefig(O+"conclusion.png"); plt.close()

# 9 mini (slide 3)
fig,ax=plt.subplots(figsize=(4.17,2.94))
ax.hist(np.clip(m,0,20.5),bins=bins,color=MG,edgecolor="white"); ax.set_yscale("log"); ax.set_yticks([]); ax.minorticks_off()
ax.set_xlabel("ours − RTKLIB (mm)",fontsize=9); ax.tick_params(labelsize=8); ax.spines["left"].set_visible(False)
ax.text(0.97,0.92,"95 % within 1.8 cm",transform=ax.transAxes,ha="right",fontsize=10,color="#B35A10",fontweight="bold")
fig.tight_layout(); fig.savefig(O+"mini_rtklib.png"); plt.close()
g=b[b.ref_hacc<3]
fig,ax=plt.subplots(figsize=(4.17,2.94))
ax.scatter(g.dE,g.dN,s=2,color=OR,alpha=0.5)
for q,lab in [(0.5,"50 %"),(0.95,"95 %")]:
    rr=g.dH.quantile(q); ax.add_patch(plt.Circle((0,0),rr,fill=False,color=DG,lw=1.5)); ax.text(rr*0.71+0.3,rr*0.71+0.3,f"{lab}: {rr:.2f} m",ha="left",fontsize=10,color=DG,fontweight="bold")
ax.set_aspect("equal"); ax.set_xlim(-6,8); ax.set_ylim(-5,5.5); ax.axis("off")
fig.tight_layout(); fig.savefig(O+"mini_best.png"); plt.close()

# 10 equation
fig=plt.figure(figsize=(7,0.6)); fig.text(0,0.5,r"$x = [x,\ y,\ z,\ c\delta t_G,\ c\delta t_J,\ c\delta t_E,\ c\delta t_C]^T$",fontsize=30,va="center",math_fontfamily="stix")
fig.savefig(O+"eq_state.png",dpi=150,bbox_inches="tight",pad_inches=0.02,transparent=True); plt.close()
print("ok")
