import sys, pandas as pd, numpy as np
import sys; sys.path.insert(0, "scripts")
from figspec import out as _out
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Patch

if len(sys.argv) < 2:
    sys.exit("usage: fig_leakage.py results/leakage_v2.csv")
g = pd.read_csv(sys.argv[1])
BLUE="#257de0"; ORANGE="#f47230"; INK="#191919"; INK2="#666666"; GRID="#e7e7e7"; BASE="#c2c2c2"; GREY2="#9a9a9a"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":8.5,"axes.edgecolor":BASE,
 "axes.labelcolor":INK2,"xtick.color":INK2,"ytick.color":INK2,"axes.linewidth":0.7,
 "figure.facecolor":"white","axes.facecolor":"white"})

g = g.sort_values('spectra', ascending=True)
fig, (axA, axB) = plt.subplots(1, 2, figsize=(10.2, 6.4), gridspec_kw={"width_ratios":[1.75,1.0]})

y = np.arange(len(g))
cols = [BLUE if not f else ORANGE for f in g.family_in_DRIAMS]
axA.barh(y, g.spectra, height=0.64, color=cols, linewidth=0)
axA.set_xscale("log")
axA.set_yticks(y); axA.set_yticklabels(
    [n.split(" (ex")[0] for n in g.genus], fontsize=7.6)
for yi, v in zip(y, g.spectra):
    axA.text(v*1.10, yi, f"{int(v)}", va="center", ha="left", fontsize=7.2, color=INK)
axA.set_xlim(1.3, float(g.spectra.max())*2.6); axA.set_xlabel("Spectra (n, log scale)")
axA.xaxis.grid(True, color=GRID, linewidth=0.7); axA.set_axisbelow(True)
for s in ("top","right","left"): axA.spines[s].set_visible(False)
axA.tick_params(axis="y", length=0)
axA.set_xticks([2,5,10,20,50,100,200,500])
from matplotlib.ticker import FixedFormatter, NullLocator
axA.xaxis.set_minor_locator(NullLocator())
axA.xaxis.set_major_formatter(FixedFormatter(["2","5","10","20","50","100","200","500"]))
axA.legend(handles=[Patch(facecolor=BLUE, label="Family absent from training set (true unknown)"),
                    Patch(facecolor=ORANGE, label="Family present (reclassified or near relative)")],
           loc="lower right", bbox_to_anchor=(1.0,-0.015), frameon=False, fontsize=7.8)
axA.set_title("A  Genera that look out-of-library by name alone", fontsize=9.8, loc="left", pad=9, color=INK)

hard = g[~g.family_in_DRIAMS]; soft = g[g.family_in_DRIAMS]
cats = ["Genera", "Spectra", "Isolates"]
claimed = [len(g), int(g.spectra.sum()), int(g.isolates.sum())]
survive = [len(hard), int(hard.spectra.sum()), int(hard.isolates.sum())]
x = np.arange(3); w = 0.34
axB.bar(x-w/2, claimed, w, color=ORANGE, linewidth=0)
axB.bar(x+w/2, survive, w, color=BLUE, linewidth=0)
axB.set_yscale("log"); axB.set_ylim(2, 90000)
for xi,(c,s_) in enumerate(zip(claimed,survive)):
    axB.text(xi-w/2, c*1.18, f"{c}", ha="center", fontsize=8.4, color=INK)
    axB.text(xi+w/2, s_*1.18, f"{s_}", ha="center", fontsize=8.4, color=INK)
    top = c*3.6
    axB.plot([xi-w/2, xi-w/2, xi+w/2, xi+w/2], [c*2.1, top, top, s_*2.3],
             color=GREY2, linewidth=0.9, clip_on=False, zorder=6)
    axB.text(xi, top*1.12, f"\u2212{(1-s_/c)*100:.0f}%", ha="center", va="bottom",
             fontsize=10.2, color=INK, fontweight="bold", zorder=6)
axB.set_xticks(x); axB.set_xticklabels(cats)
axB.set_xlim(-0.6, 2.6)
axB.set_ylabel("Count (log scale)")
axB.yaxis.grid(True, color=GRID, linewidth=0.7); axB.set_axisbelow(True)
for s_ in ("top","right"): axB.spines[s_].set_visible(False)
axB.legend(handles=[Patch(facecolor=ORANGE, label="Claimed by genus-name split"),
                    Patch(facecolor=BLUE, label="Surviving family-disjoint audit")],
           loc="upper center", bbox_to_anchor=(0.5,-0.11), frameon=False, fontsize=7.8, ncol=1)
axB.set_title("B  What survives the audit", fontsize=9.8, loc="left", pad=9, color=INK)

fig.suptitle("Reclassification leakage in genus-level open-set partitioning",
             fontsize=11, x=0.012, ha="left", y=0.985, color=INK)
fig.tight_layout(rect=[0,0.02,1,0.945])
_PDF, _PNG = _out("fig1")
fig.savefig(_PDF)
fig.savefig(_PNG, dpi=200)
print("claimed:", claimed, "| surviving:", survive)
