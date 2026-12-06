"""fold마다 held-out 분류군의 종이 라벨공간에서 빠진다 -> 계층 비율이 fold별로 달라진다.
변동 폭을 실측해 §2.5가 어느 기준을 쓰는지 명시할 근거를 만든다."""
import pandas as pd, numpy as np, math, json
m=pd.read_parquet('/home/claude/dl_corpus/x/spectra_metadata.parquet')
f=m[(m.usable!=False)&m.species.notna()&m.isolate_id.notna()
    &(m.mixed_culture!=True)&(m.unreliable_id!=True)&m.family.notna()&m.genus.notna()]
CAL=0.20; NEED=math.ceil(1/0.05)-1
sp=f.groupby(['family','genus','species']).isolate_id.nunique().reset_index(name='iso')
sp['cal']=np.floor(sp.iso*CAL).astype(int)

fam_gen=f.groupby('family').genus.nunique(); solo=set(fam_gen[fam_gen==1].index)
cand=(f[f.family.isin(solo)].groupby(['family','genus']).isolate_id.nunique()
      .reset_index(name='iso')); cand=cand[cand.iso>=5]
print(f"전체 기준: 종 {len(sp)} | 종수준 계층 {int((sp.cal>=NEED).sum())} "
      f"({(sp.cal>=NEED).sum()/len(sp)*100:.1f}%)")
rows=[]
for _,r in cand.iterrows():
    rem=sp[sp.genus!=r.genus]
    t1=int((rem.cal>=NEED).sum()); pct=t1/len(rem)*100
    iso_pct=rem[rem.cal>=NEED].iso.sum()/rem.iso.sum()*100
    rows.append((r.genus,len(rem),t1,pct,iso_pct))
d=pd.DataFrame(rows,columns=['holdout','species','tier1','tier1_pct','tier1_iso_pct'])
print(f"\nfold {len(d)}개")
for c,lab in [('tier1','종수준 계층 종 수'),('tier1_pct','종 비율 %'),('tier1_iso_pct','분리주 비율 %')]:
    print(f"  {lab:<18} 최소 {d[c].min():.2f} | 중앙 {d[c].median():.2f} | 최대 {d[c].max():.2f} | 폭 {d[c].max()-d[c].min():.2f}")
d.to_csv('results/tier_fold_variation.csv',index=False)
json.dump(dict(corpus_tier1=int((sp.cal>=NEED).sum()), corpus_species=int(len(sp)),
  tier1_pct_min=round(float(d.tier1_pct.min()),1), tier1_pct_max=round(float(d.tier1_pct.max()),1),
  tier1_iso_pct_min=round(float(d.tier1_iso_pct.min()),1), tier1_iso_pct_max=round(float(d.tier1_iso_pct.max()),1)),
  open('results/tier_fold_variation.json','w'),indent=1)
