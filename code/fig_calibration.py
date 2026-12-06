"""Fig 2 — 종 풍부도가 조건부 보증의 범위를 정한다."""
import json, numpy as np, pandas as pd
import sys; sys.path.insert(0, "scripts")
from figspec import out as _out
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Patch

N=json.load(open('results/numbers.json'))
# 계층 구성은 **실존 분할**에서 측정한 값을 쓴다(results/cal_tiers_realized.json).
# numbers.json 의 cal_tiers 블록은 이상적 비례 배분 + 코퍼스 분모 기준이라
# 패널 A 의 코퍼스 개수와 섞으면 같은 그림 안에서 분모가 둘이 된다.
R=json.load(open('results/cal_tiers_realized.json'))['summary']['0.05']
T={'species_pct':[R['species_tier_pct']['median'],R['genus_tier_pct']['median'],
                  R['marginal_pct']['median']],
   'isolate_pct':[R['species_tier_iso_pct']['median'],R['genus_tier_iso_pct']['median'],
                  R['marginal_iso_pct']['median']]}
RNG=(R['species_tier_pct']['min'],R['species_tier_pct']['max'])
sp=pd.read_csv('results/species_isolate_distribution.csv')
BLUE="#257de0"; ORANGE="#f47230"; GREY="#9a9a9a"; INK="#191919"; INK2="#666666"
# 순차 램프(조건화 계층): 약속상 계층은 순차형이다. 이분색과 섞지 않는다.
SEQ=["#12436f","#257de0","#d6e6fa"]
GRID="#e7e7e7"; BASE="#c2c2c2"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":8.5,"axes.edgecolor":BASE,
 "axes.labelcolor":INK2,"xtick.color":INK2,"ytick.color":INK2,"axes.linewidth":0.7,
 "figure.facecolor":"white","axes.facecolor":"white"})
fig,(axA,axB)=plt.subplots(1,2,figsize=(10.2,4.5),gridspec_kw={"width_ratios":[1.45,1.0]})

# A: 종 풍부도 (내림차순) + alpha=0.05 바닥선
v=np.sort(sp.isolates.values)[::-1]; x=np.arange(1,len(v)+1)
FLOOR=N["cal_floor_isolates_a05"]["value"]   # floor(iso*0.20) >= 19
axA.fill_between(x,v,0.9,color=BLUE,alpha=0.16,linewidth=0)
axA.plot(x,v,color=BLUE,linewidth=1.8)
axA.axhline(FLOOR,color=INK,linewidth=1.5,linestyle=(0,(4,2)))
k=int((v>=FLOOR).sum())
axA.axvline(k,color=GREY,linewidth=1.0,linestyle=(0,(2,2)),alpha=0.75)
axA.set_xscale("log"); axA.set_yscale("log")
axA.set_xlim(1,len(v)); axA.set_ylim(0.9,6e4)
axA.set_xlabel("Species, ranked by abundance"); axA.set_ylabel("Isolates per species (log)")
axA.annotate(f"{k} of {len(v)} species above the floor\n(corpus basis)",
   xy=(k,FLOOR), xytext=(k*1.6,2200), fontsize=8.2, color=INK,
   arrowprops=dict(arrowstyle="-", color=GREY, linewidth=0.8))
axA.annotate(r"floor for a species-level quantile at $\alpha$ = 0.05"+f" ({FLOOR} isolates)",
   xy=(1.15,FLOOR*0.40), fontsize=8.0, color=INK)
axA.annotate(f"median {int(np.median(v))} isolates",xy=(len(v)*0.055,1.15),fontsize=8.0,color=INK2)
axA.xaxis.grid(True,color=GRID,linewidth=0.7); axA.yaxis.grid(True,color=GRID,linewidth=0.7)
axA.set_axisbelow(True)
for s in ("top","right"): axA.spines[s].set_visible(False)
axA.set_title("A  Most species are rare",fontsize=9.8,loc="left",pad=9,color=INK)

# B: 계층 구성 — 종 기준 vs 분리주 기준
labs=["Tier 1  species-level quantile","Tier 2  pooled to genus","Tier 3  pooled to marginal"]
cols=SEQ
rows=[("Counted by\nspecies",T["species_pct"]),("Counted by\nisolates",T["isolate_pct"])]
# 합이 100 이 아니면 계층 배정이 깨진 것이다
for _n,_v in rows:
    assert abs(sum(_v)-100)<0.6, f"{_n}: 계층 합 {sum(_v)} != 100"
ypos=[0.62,0.18]
for (name,vals),yy in zip(rows,ypos):
    left=0
    for val,c in zip(vals,cols):
        axB.barh(yy,val,height=0.26,left=left,color=c,linewidth=0)
        if val>=14:
            axB.text(left+val/2,yy,f"{val:.1f} %",ha="center",va="center",fontsize=8.6,
                     color="white" if c!=SEQ[2] else INK,fontweight="bold")
        elif val>=5:
            axB.text(left+val/2,yy-0.165,f"{val:.1f} %",ha="center",va="top",
                     fontsize=8.4,color=SEQ[0],fontweight="bold")
        left+=val
    axB.text(-2.5,yy,name,ha="right",va="center",fontsize=8.4,color=INK)
axB.annotate(f"{T['species_pct'][0]} % of species carry {T['isolate_pct'][0]} % of isolates",
   xy=(0.5,0.985),xycoords="axes fraction",ha="center",va="top",fontsize=9.0,
   color=INK,fontweight="bold")
# fold 간 범위는 1.7 % 폭이라 수염으로 그리면 2픽셀이 된다 — 읽을 수 없는 마크는
# 그리지 않고 글로 적는다.
axB.text(0.5,0.885,f"tier 1 varies {RNG[0]}\u2013{RNG[1]} % across the "
         f"{N['realized_tier_folds']['value']} folds",
         transform=axB.transAxes,ha="center",va="top",fontsize=7.8,color=INK2)
axB.set_xlim(0,100); axB.set_ylim(0,1)
axB.set_xlabel("Share (%)"); axB.set_yticks([])
axB.xaxis.grid(True,color=GRID,linewidth=0.7); axB.set_axisbelow(True)
for s in ("top","right","left"): axB.spines[s].set_visible(False)
axB.legend(handles=[Patch(facecolor=c,label=l) for c,l in zip(cols,labs)],
   loc="upper center",bbox_to_anchor=(0.5,-0.17),frameon=False,fontsize=7.8,ncol=1)
axB.set_title("B  Where the conditional claim holds",fontsize=9.8,loc="left",pad=9,color=INK)

fig.suptitle("Species abundance bounds class-conditional coverage",
             fontsize=11,x=0.012,ha="left",y=0.985,color=INK)
fig.tight_layout(rect=[0.015,0.04,1,0.93])
_PDF, _PNG = _out("fig2")
fig.savefig(_PDF)
fig.savefig(_PNG, dpi=200)
print("floor species:",k,"| tiers sp",T["species_pct"],"| iso",T["isolate_pct"])
