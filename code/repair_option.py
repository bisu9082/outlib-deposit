import sys, pandas as pd
meta = pd.read_parquet(sys.argv[1])
lab = meta[meta.species.notna()].copy()
print("코퍼스 전체(라벨 보유):", len(lab), "스펙트럼 |",
      lab.species.nunique(), "종 |", lab.genus.nunique(), "속 |", lab.family.nunique(), "과")
print("분리주:", lab.isolate_id.nunique())

# 복구안: 코퍼스 전체에서 과-분리 LOGO fold 구성 가능성
gi = lab.groupby(['family','genus']).agg(spectra=('spectrum_id','size'),
                                         isolates=('isolate_id','nunique'),
                                         species=('species','nunique'),
                                         sources=('source_dataset','nunique')).reset_index()
fam_gen = gi.groupby('family').genus.nunique()

# 어떤 속을 떼면 그 과 전체가 학습에서 사라지는가(=과-분리 holdout 가능)
solo = fam_gen[fam_gen==1].index          # 과에 속이 하나뿐 -> 그 속을 떼면 과도 사라짐
cand = gi[gi.family.isin(solo)].copy()
print(f"\n과에 속이 하나뿐인 과: {len(solo)}개")
for thr in (3,5,10,20):
    s = cand[cand.isolates>=thr]
    print(f"  분리주 >= {thr:2d} : fold {len(s):3d}개 | 스펙트럼 {s.spectra.sum():6d} | 분리주 {s.isolates.sum():5d}")

top = cand[cand.isolates>=5].sort_values('isolates',ascending=False)
print(f"\n상위 fold 후보(분리주>=5) {len(top)}개 중 20개:")
print(top.head(20)[['family','genus','spectra','isolates','species','sources']].to_string(index=False))

# 참고: 속 수준만 분리(과는 공유) 했을 때
for thr in (5,10):
    s = gi[gi.isolates>=thr]
    print(f"\n[참고] 속 수준 LOGO (과 공유 허용), 분리주>={thr}: fold {len(s)}개 | 분리주 합 {s.isolates.sum()}")
cand.to_csv('results/corpus_family_disjoint_candidates.csv', index=False)
