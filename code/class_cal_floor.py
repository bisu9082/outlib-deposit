import pandas as pd, numpy as np, math, json
m = pd.read_parquet('/home/claude/dl_corpus/x/spectra_metadata.parquet')
lab = m[(m.usable != False) & m.species.notna() & m.isolate_id.notna()]
if 'mixed_culture' in lab: lab = lab[lab.mixed_culture != True]
if 'unreliable_id' in lab: lab = lab[lab.unreliable_id != True]
print(f"라벨·사용가능 스펙트럼 {len(lab):,} | 종 {lab.species.nunique():,} | 속 {lab.genus.nunique():,} | 과 {lab.family.nunique():,}")

g = lab.groupby('species').agg(isolates=('isolate_id','nunique'), spectra=('spectrum_id','size'))
g = g.sort_values('isolates', ascending=False)
tot_iso = g.isolates.sum(); n_sp = len(g)
print(f"분리주 총 {tot_iso:,} | 종 {n_sp:,}\n")

print("종별 분리주 분포")
for q in (0.5,0.25,0.1,0.05):
    print(f"  상위 {int(q*100):>2}% 종이 분리주의 {g.isolates.head(int(n_sp*q)).sum()/tot_iso*100:5.1f}% 보유")
print(f"  중앙값 {g.isolates.median():.0f} | 1사분위 {g.isolates.quantile(.25):.0f} | 최대 {g.isolates.max():,}")

print("\n분리주 하한별 종 수 / 커버 분리주")
for k in (1,2,5,10,19,20,50,99,100):
    s=g[g.isolates>=k]
    print(f"  >= {k:>3} 분리주 : 종 {len(s):>5} ({len(s)/n_sp*100:5.1f}%) | 분리주 {s.isolates.sum():>7,} ({s.isolates.sum()/tot_iso*100:5.1f}%)")

print("\n=== class-conditional 등각 유효성 (캘리브레이션 분율 20%) ===")
CAL=0.20
g['cal'] = np.floor(g.isolates*CAL).astype(int)
for a in (0.01,0.05,0.10):
    need = math.ceil(1/a)-1
    ok = g[g.cal>=need]
    print(f"  alpha={a:<5} 필요 캘리브레이션 분리주 >= {need:>3} : 유효 종 {len(ok):>5} / {n_sp} ({len(ok)/n_sp*100:5.1f}%) | 해당 분리주 비중 {ok.isolates.sum()/tot_iso*100:5.1f}%")
json.dump(dict(n_species=int(n_sp), n_isolates=int(tot_iso),
  valid={str(a): int((g.cal>=math.ceil(1/a)-1).sum()) for a in (0.01,0.05,0.10)}),
  open('results/class_cal_floor.json','w'), indent=1)
g.to_csv('results/species_isolate_distribution.csv')
