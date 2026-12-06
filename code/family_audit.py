import sys, json, pandas as pd
meta = pd.read_parquet(sys.argv[1])
lab = meta[meta.species.notna()]
D = lab[lab.source_dataset=='DRIAMS']; R = lab[lab.source_dataset=='RKI']
d_gen, d_fam = set(D.genus.dropna()), set(D.family.dropna())
ood = R[~R.genus.isin(d_gen)]

g = ood.groupby(['family','genus']).agg(spectra=('spectrum_id','size'),
                                        species=('species','nunique'),
                                        isolates=('isolate_id','nunique')).reset_index()
g['family_in_DRIAMS'] = g.family.isin(d_fam)
g = g.sort_values(['family_in_DRIAMS','spectra'], ascending=[True,False])

print("=== RKI 라이브러리 밖 속 — 과 수준 중복 판정 ===")
print(g.to_string(index=False))

hard = g[~g.family_in_DRIAMS]
soft = g[g.family_in_DRIAMS]
print(f"\n[A] 과까지 DRIAMS에 없음 (진짜 미지)  : {len(hard):2d} 속 | {hard.spectra.sum():5d} 스펙트럼 | {hard.isolates.sum():4d} 분리주")
print(f"[B] 속만 없고 과는 있음 (근연 누출위험): {len(soft):2d} 속 | {soft.spectra.sum():5d} 스펙트럼 | {soft.isolates.sum():4d} 분리주")
print(f"\n[A] 속 목록: {sorted(hard.genus)}")
print(f"[A] 과 목록: {sorted(set(hard.family))}")
print(f"\n[A] 중 스펙트럼 20건 이상: {(hard.spectra>=20).sum()} 속")
print(f"[A] 중 분리주 3개 이상    : {(hard.isolates>=3).sum()} 속")
g.to_csv('results/rki_ood_family_audit.csv', index=False)

print("\n=== 설계 게이트 판정 (기준: 속 15 & 스펙트럼 500) ===")
print(f"  [A]만      : 속 {len(hard)} / 스펙트럼 {hard.spectra.sum()}  -> {'통과' if len(hard)>=15 and hard.spectra.sum()>=500 else '미달'}")
print(f"  [A]+[B]    : 속 {len(g)} / 스펙트럼 {g.spectra.sum()}  -> {'통과' if len(g)>=15 and g.spectra.sum()>=500 else '미달'}")
