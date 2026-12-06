import sys, pandas as pd, numpy as np, json
meta = pd.read_parquet(sys.argv[1])

m = meta[meta.usable != False] if 'usable' in meta else meta
lab = m[m.species.notna()]
print("=== 라벨 가용성 ===")
for s in ['DRIAMS','MARISMa','MS-UMG','RKI']:
    tot = (m.source_dataset==s).sum(); lb = (lab.source_dataset==s).sum()
    print(f"  {s:10s} spectra {tot:7d} | labelled {lb:7d} ({lb/max(tot,1)*100:5.1f}%)")

D = lab[lab.source_dataset=='DRIAMS']; R = lab[lab.source_dataset=='RKI']
M = lab[lab.source_dataset=='MARISMa']; U = lab[lab.source_dataset=='MS-UMG']
d_gen, d_sp = set(D.genus.dropna()), set(D.species.dropna())
r_gen, r_sp = set(R.genus.dropna()), set(R.species.dropna())
print(f"\nDRIAMS  labelled: {len(D):6d} spectra | {len(d_sp):4d} species | {len(d_gen):3d} genera")
print(f"RKI     labelled: {len(R):6d} spectra | {len(r_sp):4d} species | {len(r_gen):3d} genera")

# 운용층 라벨공간: DRIAMS (주) / DRIAMS+MARISMa+MS-UMG (확장)
ext_gen = d_gen | set(M.genus.dropna()) | set(U.genus.dropna())
ext_sp  = d_sp  | set(M.species.dropna()) | set(U.species.dropna())
print(f"확장 운용층(D+MARISMa+MS-UMG): {len(ext_sp):4d} species | {len(ext_gen):3d} genera")

def report(name, gset, sset):
    ood_gen = sorted(r_gen - gset)
    ood_sp  = sorted(r_sp - sset)
    gs = R[R.genus.isin(ood_gen)]
    ss = R[R.species.isin(ood_sp)]
    print(f"\n=== 라이브러리 밖 (기준: {name}) ===")
    print(f"  속  수준: {len(ood_gen):3d} 속  | 스펙트럼 {len(gs):5d}건 | 종 {gs.species.nunique():3d}개")
    print(f"  종  수준: {len(ood_sp):3d} 종  | 스펙트럼 {len(ss):5d}건")
    cnt = gs.groupby('genus').agg(spectra=('spectrum_id','size'),
                                  species=('species','nunique'),
                                  isolates=('isolate_id','nunique')).sort_values('spectra',ascending=False)
    print(f"  fold 후보(속, 스펙트럼>=20): {(cnt.spectra>=20).sum()}개")
    print(cnt.head(18).to_string())
    return ood_gen, cnt

g1, c1 = report("DRIAMS 단독", d_gen, d_sp)
g2, c2 = report("DRIAMS+MARISMa+MS-UMG", ext_gen, ext_sp)

c2.to_csv('results/rki_ood_genera.csv')
json.dump({"ood_genera_driams_only": g1, "ood_genera_extended": g2},
          open('results/ood_genus_lists.json','w'), ensure_ascii=False, indent=1)
print("\n기준(설계 성립): 속 15개 이상 & 스펙트럼 500건 이상")
