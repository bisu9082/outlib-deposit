"""Fig 2 수치 재계산 — 정정된 코퍼스 정의(mixed_culture 제외) 경유."""
import pandas as pd, numpy as np, json, sys
PQ='/home/claude/dl_corpus/x/spectra_metadata.parquet'
m=pd.read_parquet(PQ)
lab=m[(m.usable!=False)&m.species.notna()&m.isolate_id.notna()
      &(m.mixed_culture!=True)&(m.unreliable_id!=True)&m.family.notna()&m.genus.notna()]

D=lab[lab.source_dataset=='DRIAMS']; R=lab[lab.source_dataset=='RKI']
d_gen=set(D.genus); d_fam=set(D.family)
print(f"DRIAMS 라벨공간: 속 {len(d_gen)} | 과 {len(d_fam)} | 스펙트럼 {len(D):,}")
print(f"RKI           : 속 {R.genus.nunique()} | 스펙트럼 {len(R):,} | 분리주 {R.isolate_id.nunique():,}")

# 이름만으로 라이브러리 밖처럼 보이는 RKI 속
ood=R[~R.genus.isin(d_gen)]
g=(ood.groupby('genus').agg(spectra=('spectrum_id','size'),
     isolates=('isolate_id','nunique'), species=('species','nunique'),
     family=('family','first')).reset_index())
g['family_in_DRIAMS']=g.family.isin(d_fam)

claim=dict(genera=int(len(g)), spectra=int(g.spectra.sum()), isolates=int(g.isolates.sum()))
surv=g[~g.family_in_DRIAMS]
survive=dict(genera=int(len(surv)), spectra=int(surv.spectra.sum()), isolates=int(surv.isolates.sum()))
print(f"\n이름 기준 주장  : 속 {claim['genera']} | 스펙트럼 {claim['spectra']:,} | 분리주 {claim['isolates']:,}")
print(f"과 감사 생존    : 속 {survive['genera']} | 스펙트럼 {survive['spectra']:,} | 분리주 {survive['isolates']:,}")
for k in claim:
    print(f"   {k:<9} -{(1-survive[k]/claim[k])*100:4.0f}%")
print("\n생존 속:", ", ".join(f"{r.genus} ({r.family}, iso {r.isolates})" for _,r in surv.iterrows()))
print("탈락 속:", ", ".join(sorted(g[g.family_in_DRIAMS].genus)))
g.sort_values('spectra',ascending=False).to_csv('results/leakage_v2.csv',index=False)
json.dump(dict(claim=claim,survive=survive,
  drop_pct={k:round((1-survive[k]/claim[k])*100,1) for k in claim}),
  open('results/leakage_v2.json','w'),indent=1)
