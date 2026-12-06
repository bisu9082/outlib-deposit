import sys, pandas as pd, numpy as np
p = sys.argv[1]
xl = pd.ExcelFile(p)

def grab(sheet, hdr_row, cols):
    df = xl.parse(sheet, header=None)
    out = df.iloc[hdr_row+1:, cols].copy()
    out.columns = ['name','n']
    out = out.dropna(subset=['name'])
    out['n'] = pd.to_numeric(out['n'], errors='coerce')
    return out.dropna(subset=['n']).reset_index(drop=True)

spg  = grab('species per X', 3, [0,1])          # species per genus
stpg = grab('strains per X', 3, [0,1])          # strains per genus
spcg = grab('spectra per X', 3, [0,1])          # spectra per genus
stps = grab('strains per X', 3, [3,4])          # strains per species

for nm, d in [('species/genus',spg), ('strains/genus',stpg), ('spectra/genus',spcg), ('strains/species',stps)]:
    print(f"{nm:16s} rows={len(d):4d} sum={int(d['n'].sum()):6d}")

print("\n--- species per genus ---")
v = spg['n'].astype(int)
print("genera total      :", len(spg))
print("monotypic (1 sp)  :", int((v==1).sum()), f"({(v==1).mean()*100:.0f}%)")
print(">=2 species       :", int((v>=2).sum()))
print(">=3 species       :", int((v>=3).sum()))
print("median / max      :", int(v.median()), "/", int(v.max()))
print("\ntop genera by species count:")
print(spg.sort_values('n',ascending=False).head(10).to_string(index=False))

print("\n--- spectra per genus (holdout 규모) ---")
w = spcg['n'].astype(int)
print("median            :", int(w.median()))
print("genera >=100 spec  :", int((w>=100).sum()))
print("genera >=30 spec   :", int((w>=30).sum()))
print("genera <10 spec    :", int((w<10).sum()))
print("\ntop genera by spectra:")
print(spcg.sort_values('n',ascending=False).head(8).to_string(index=False))
print("\nshare of top5 genera:", f"{w.sort_values(ascending=False).head(5).sum()/w.sum()*100:.1f}%")

print("\n--- strains per species (species-level 학습 가능성) ---")
u = stps['n'].astype(int)
print("species total     :", len(stps))
print("single-strain sp  :", int((u==1).sum()), f"({(u==1).mean()*100:.0f}%)")
print(">=3 strains       :", int((u>=3).sum()))
print(">=5 strains       :", int((u>=5).sum()))

merged = spg.merge(spcg, on='name', suffixes=('_sp','_spec')).merge(stpg, on='name')
merged.columns = ['genus','species','spectra','strains']
merged.sort_values('spectra',ascending=False).to_csv('results/rki_genus_distribution.csv', index=False)
stps.rename(columns={'name':'species','n':'strains'}).to_csv('results/rki_species_strains.csv', index=False)
print("\nwrote results/rki_genus_distribution.csv , results/rki_species_strains.csv")
