"""Fig S1 — 측정된 봉우리 폭이 스템 stride를 정한다. (2패널)
A: 봉우리 폭 실측 분포   B: 후보 구성의 봉우리당 표본 수와 예산"""
import json, numpy as np, pandas as pd
import sys; sys.path.insert(0, "scripts")
from figspec import out as _out
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
from matplotlib.patches import Patch

d=pd.read_csv('results/fwhm_peaks.csv'); W=json.load(open('results/fwhm.json'))
N=json.load(open('results/numbers.json'))
BLUE="#257de0"; ORANGE="#f47230"; GREY="#9a9a9a"; INK="#191919"; INK2="#666666"
GRID="#e7e7e7"; BASE="#c2c2c2"; LBLUE="#8ec3f2"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":8.5,"axes.edgecolor":BASE,
 "axes.labelcolor":INK2,"xtick.color":INK2,"ytick.color":INK2,"axes.linewidth":0.7,
 "figure.facecolor":"white","axes.facecolor":"white"})
fig,(axA,axB)=plt.subplots(1,2,figsize=(11.2,4.8),gridspec_kw={"width_ratios":[1.22,1.0]})

# ---- A
axA.scatter(d.mz,d.fwhm,s=15,color=BLUE,alpha=0.40,linewidths=0,zorder=3)
for lo,hi in [(2000,6000),(6000,10000),(10000,20000)]:
    k=(d.mz>=lo)&(d.mz<hi)
    if k.sum()<3: continue
    med=float(d.fwhm[k].median())
    axA.plot([lo,hi],[med,med],color=INK,linewidth=2.2,zorder=5)
    axA.annotate(f"{med:.2f} Da   ({med/3:.1f} samples at 3 Da)",xy=(lo+0.62*(hi-lo),med*0.80),ha="center",va="top",
        fontsize=8.4,color=INK,fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.18",fc="white",ec="none",alpha=0.85))
axA.axhline(12,color=ORANGE,linewidth=1.8,linestyle=(0,(5,2)),zorder=4)
axA.axhline(3,color=BLUE,linewidth=1.8,linestyle=(0,(5,2)),zorder=4)
axA.annotate("stride 4: 12 Da between samples  (rejected)",xy=(12850,12*1.09),ha="right",
    fontsize=8.2,color=ORANGE,fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.2",fc="white",ec="none",alpha=0.9))
axA.annotate("stride 1: 3 Da between samples  (adopted)",xy=(12850,3*0.72),ha="right",va="top",
    fontsize=8.2,color=BLUE,fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.2",fc="white",ec="none",alpha=0.9))
axA.set_xlim(2000,13000); axA.set_ylim(1.6,26); axA.set_yscale("log")
axA.yaxis.set_minor_locator(NullLocator())
axA.yaxis.set_major_locator(FixedLocator([2,3,5,8,12,20]))
axA.yaxis.set_major_formatter(FixedFormatter(["2","3","5","8","12","20"]))
axA.set_xlabel(r"$m/z$"); axA.set_ylabel("Peak FWHM (Da, log)")
axA.xaxis.grid(True,color=GRID,linewidth=0.7); axA.yaxis.grid(True,color=GRID,linewidth=0.7)
axA.set_axisbelow(True)
for s in ("top","right"): axA.spines[s].set_visible(False)
axA.set_title(f"A  Measured peak width  ({W['n_peaks']} peaks, {W['n_genera']} genera)",
              fontsize=9.8,loc="left",pad=9,color=INK)

# ---- B: 후보 구성 (실측 예산, code/model_budget*.py)
MEDLOW=W["by_window"]["2000-6000"]["median"]
CB=N["compute_budget"]["configs"]
cfg=[(c["label"], c["bin"]*c["stride"], c["gpu_h_42fold"], c["in_grid"], c["status"]) for c in CB]
cfg=sorted(cfg,key=lambda c:-c[1])
y=np.arange(len(cfg)); spp=[MEDLOW/c[1] for c in cfg]
STAT={"adopted":BLUE,"grid":LBLUE,"considered":GREY,"rejected":ORANGE}
cols=[STAT[c[4]] for c in cfg]
axB.barh(y,spp,height=0.62,color=cols,linewidth=0,zorder=3)
for yi,c in enumerate(cfg):
    if c[4]=="adopted":
        axB.barh(yi,spp[yi],height=0.62,facecolor="none",edgecolor=INK,
                 linewidth=1.6,zorder=4)
axB.axvline(2,color=INK,linewidth=1.3,linestyle=(0,(4,2)),zorder=4)
axB.annotate("two samples\nper peak",xy=(2.10,0.45),fontsize=8.2,color=INK,fontweight="bold")
XL=5.9
for yi,(c,s_) in enumerate(zip(cfg,spp)):
    axB.text(XL-0.05,yi,f"{s_:.1f}",va="center",ha="right",fontsize=8.2,
             color=INK if c[3] else INK2,fontweight="bold")
    axB.text(XL-0.75,yi,f"{c[2]:.0f} GPU h",va="center",ha="right",fontsize=7.8,color=INK2)
axB.set_yticks(y); axB.set_yticklabels([c[0] for c in cfg],fontsize=8.1)
lab=axB.get_yticklabels()
for t,c in zip(lab,cfg):
    if c[4]=="adopted": t.set_fontweight("bold"); t.set_color(INK)
axB.set_xlim(0,XL); axB.set_xlabel("Samples across the median peak (2\u20136 kDa)")
axB.set_xticks([0,1,2,3,4])
axB.xaxis.grid(True,color=GRID,linewidth=0.7); axB.set_axisbelow(True)
axB.tick_params(axis="y",length=0)
for s in ("top","right","left"): axB.spines[s].set_visible(False)
axB.legend(handles=[Patch(facecolor=BLUE,label="Adopted: main configuration"),
                    Patch(facecolor=LBLUE,label="Retained in the sensitivity grid, which brackets the criterion"),
                    Patch(facecolor=ORANGE,label="Rejected: a stride above unity confounds bin width")],
           loc="upper center",bbox_to_anchor=(0.5,-0.16),frameon=False,fontsize=7.8,ncol=1)
axB.set_title("B  What each configuration costs and resolves",fontsize=9.8,loc="left",pad=9,color=INK)

fig.suptitle("Measured peak width, not compute budget, sets the sampling interval",
             fontsize=11,x=0.012,ha="left",y=0.985,color=INK)
fig.tight_layout(rect=[0,0.05,1,0.935])
_PDF, _PNG = _out("figS1")
fig.savefig(_PDF); fig.savefig(_PNG, dpi=200)
print("samples/peak:",[f"{c[0]}={MEDLOW/c[1]:.2f}" for c in cfg])
