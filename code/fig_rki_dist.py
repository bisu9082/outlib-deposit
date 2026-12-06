import sys
import pandas as pd, numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE="#257de0"; INK="#191919"; INK2="#666666"; GRID="#e7e7e7"; BASE="#c2c2c2"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":8.5,
    "axes.edgecolor":BASE,"axes.labelcolor":INK2,"xtick.color":INK2,
    "ytick.color":INK2,"axes.titlecolor":INK,"figure.facecolor":"white",
    "axes.facecolor":"white","axes.linewidth":0.7})

g = pd.read_csv(sys.argv[1])            # genus, species, spectra, strains
fig, (axA, axB) = plt.subplots(1, 2, figsize=(9.3, 4.5),
                               gridspec_kw={"width_ratios":[1.32,1.0]})

# ---- Panel A: spectra per genus, top 15 + remainder ----
g = g.sort_values("spectra", ascending=False)
top = g.head(15)[["genus","spectra"]].copy()
rest = g.iloc[15:]
top.loc[len(top)] = [f"remaining {len(rest)} genera", rest["spectra"].sum()]
top = top.iloc[::-1]
cols = [BASE if str(n).startswith("remaining") else BLUE for n in top["genus"]]
y = np.arange(len(top))
axA.barh(y, top["spectra"], height=0.62, color=cols, linewidth=0)
axA.set_yticks(y); axA.set_yticklabels(top["genus"], fontsize=8)
for yi, v in zip(y, top["spectra"]):
    axA.text(v+70, yi, f"{int(v):,}", va="center", ha="left", fontsize=7.6, color=INK)
axA.set_xlim(0, 4900); axA.set_xlabel("Spectra (n)")
axA.xaxis.grid(True, color=GRID, linewidth=0.7); axA.set_axisbelow(True)
for s in ("top","right","left"): axA.spines[s].set_visible(False)
axA.tick_params(axis="y", length=0)
tot = g["spectra"].sum(); top5 = g.head(5)["spectra"].sum()
axA.set_title("A  Spectra per genus — 5 genera hold "
              f"{top5/tot*100:.1f}% of {int(tot):,} spectra",
              fontsize=9.5, loc="left", pad=9)

# ---- Panel B: genera by number of species ----
sp = g["species"].astype(int)
buckets = [("1",(sp==1).sum()),("2",(sp==2).sum()),("3–5",((sp>=3)&(sp<=5)).sum()),
           ("6–10",((sp>=6)&(sp<=10)).sum()),("11+",(sp>=11).sum())]
lbl=[b[0] for b in buckets]; val=[int(b[1]) for b in buckets]
x=np.arange(len(val))
axB.bar(x, val, width=0.56, color=[BLUE]*len(val), linewidth=0)
axB.set_xticks(x); axB.set_xticklabels(lbl)
for xi,v in zip(x,val):
    axB.text(xi, v+0.7, str(v), ha="center", va="bottom", fontsize=8, color=INK)
axB.set_xlabel("Species per genus"); axB.set_ylabel("Genera (n)")
axB.set_ylim(0, max(val)*1.18)
axB.yaxis.grid(True, color=GRID, linewidth=0.7); axB.set_axisbelow(True)
for s in ("top","right"): axB.spines[s].set_visible(False)
mono = val[0]
axB.set_title(f"B  {mono} of {len(g)} genera are monotypic "
              f"({mono/len(g)*100:.0f}%)", fontsize=9.5, loc="left", pad=9)

fig.suptitle("RKI MALDI-ToF MS database v4.2 — taxonomic composition "
             "(1,601 strains · 264 species · 73 genera)",
             fontsize=10.5, x=0.012, ha="left", y=0.985, color=INK)
fig.tight_layout(rect=[0,0,1,0.935])
fig.savefig("results/fig_rki_composition.pdf")
fig.savefig("results/fig_rki_composition.png", dpi=200)
print("buckets:", buckets)
print("saved results/fig_rki_composition.{pdf,png}")
