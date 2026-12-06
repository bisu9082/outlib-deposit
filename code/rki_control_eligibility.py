"""RKI가 상속-전처리 대조군으로 쓸 수 있는가?
조건: (1) RKI 스펙트럼이 42 fold의 held-out 분류군과 겹쳐야 비교가 성립
      (2) 라이브러리 내 비교용으로도 충분한 양이 있어야 한다"""
import pandas as pd, numpy as np, json
m=pd.read_parquet('/home/claude/dl_corpus/x/spectra_metadata.parquet')
f=m[(m.usable!=False)&m.species.notna()&m.isolate_id.notna()
    &(m.mixed_culture!=True)&(m.unreliable_id!=True)&m.family.notna()&m.genus.notna()]
print(f"분석 코퍼스 {len(f):,} 스펙트럼")
print("\n적치물별 구성")
for s,g in f.groupby('source_dataset'):
    print(f"  {s:<16} {len(g):>7,} 스펙트럼 ({len(g)/len(f)*100:5.2f}%) | 속 {g.genus.nunique():>3} | 분리주 {g.isolate_id.nunique():>7,}")

# 42 fold 후보 재구성
fam_gen=f.groupby('family').genus.nunique(); solo=set(fam_gen[fam_gen==1].index)
cand=(f[f.family.isin(solo)].groupby(['family','genus']).agg(
      spectra=('spectrum_id','size'), isolates=('isolate_id','nunique')).reset_index())
folds=cand[cand.isolates>=5]
R=f[f.source_dataset=='RKI']
print(f"\n42 fold held-out 속: {len(folds)}")
ov=folds[folds.genus.isin(set(R.genus))]
print(f"  그중 RKI에 존재하는 속: {len(ov)}")
for _,r in ov.iterrows():
    rr=R[R.genus==r.genus]
    print(f"    {r.genus:<22} fold전체 {r.spectra:>5} / RKI {len(rr):>4} 스펙트럼, 분리주 {rr.isolate_id.nunique():>4}")

print(f"\n라이브러리 내(보유 그룹) RKI 물량")
held=set(folds.genus)
rin=R[~R.genus.isin(held)]
print(f"  RKI 중 보유 그룹 소속: {len(rin):,} 스펙트럼 | 속 {rin.genus.nunique()} | 종 {rin.species.nunique()} | 분리주 {rin.isolate_id.nunique():,}")
# RKI 속이 다른 적치물에도 있는가 (상속 전처리 효과를 같은 분류군에서 비교 가능한가)
other=f[f.source_dataset!='RKI']
shared=sorted(set(rin.genus)&set(other.genus))
print(f"  그중 다른 적치물과 공유하는 속: {len(shared)} / {rin.genus.nunique()}")
sh=rin[rin.genus.isin(shared)]
print(f"    공유 속의 RKI 물량: {len(sh):,} 스펙트럼, 분리주 {sh.isolate_id.nunique():,}")
json.dump(dict(rki_spectra=int(len(R)), fold_overlap=int(len(ov)),
  rki_in_library=int(len(rin)), shared_genera=len(shared),
  shared_spectra=int(len(sh))), open('results/rki_control.json','w'), indent=1)
