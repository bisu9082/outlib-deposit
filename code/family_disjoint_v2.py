import pandas as pd, numpy as np, csv, json
m=pd.read_parquet('/home/claude/dl_corpus/x/spectra_metadata.parquet')
f=m[(m.usable!=False)&m.species.notna()&m.isolate_id.notna()
    &(m.mixed_culture!=True)&(m.unreliable_id!=True)&m.family.notna()&m.genus.notna()]
print(f"코퍼스: 스펙트럼 {len(f):,} | 종 {f.species.nunique():,} | 속 {f.genus.nunique()} | 과 {f.family.nunique()} | 분리주 {f.isolate_id.nunique():,}\n")

# 과-분리 적격: 그 속을 떼어내면 그 과가 학습에서 완전히 사라지는 속
fam_gen = f.groupby('family').genus.nunique()
solo_fam = set(fam_gen[fam_gen==1].index)
cand = f[f.family.isin(solo_fam)].groupby(['family','genus']).agg(
    spectra=('spectrum_id','size'), isolates=('isolate_id','nunique'),
    species=('species','nunique')).reset_index().sort_values('isolates',ascending=False)
print(f"과-분리 적격 속(1속 1과): {len(cand)}개\n")
print("분리주 하한별 fold")
for k in (1,3,5,10,20):
    s=cand[cand.isolates>=k]
    print(f"  >= {k:>2} : fold {len(s):>3} | 스펙트럼 {s.spectra.sum():>6,} | 분리주 {s.isolates.sum():>6,} | 종 {s.species.sum():>4}")
c5=cand[cand.isolates>=5].reset_index(drop=True)
top=c5.iloc[0]
print(f"\n최대 fold: {top.genus} ({top.family}) 분리주 {top.isolates:,} = held-out 분리주의 {top.isolates/c5.isolates.sum()*100:.1f}%")
cand.to_csv('results/corpus_family_disjoint_candidates_v2.csv',index=False)

n=len(c5); idx=[round(i*(n-1)/7) for i in range(8)]
sub=c5.iloc[idx]
sub.insert(0,'rank',range(1,9))
sub.to_csv('results/grid_subset_folds.csv',index=False)
print("\n격자 부분집합 8 fold")
print(sub[['rank','family','genus','isolates','spectra','species']].to_string(index=False))
json.dump(dict(spectra=int(len(f)),species=int(f.species.nunique()),genera=int(f.genus.nunique()),
  families=int(f.family.nunique()),isolates=int(f.isolate_id.nunique()),
  folds={str(k):dict(n=int((cand.isolates>=k).sum()),
     spectra=int(cand[cand.isolates>=k].spectra.sum()),
     isolates=int(cand[cand.isolates>=k].isolates.sum())) for k in (3,5,10)},
  top_fold=dict(genus=top.genus,isolates=int(top.isolates),
     share=round(float(top.isolates/c5.isolates.sum()),4))),
  open('results/corpus_v2.json','w'),indent=1)
