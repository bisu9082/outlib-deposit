import pandas as pd, numpy as np, math, json
m=pd.read_parquet('/home/claude/dl_corpus/x/spectra_metadata.parquet')
f=m[(m.usable!=False)&m.species.notna()&m.isolate_id.notna()
    &(m.mixed_culture!=True)&(m.unreliable_id!=True)&m.family.notna()&m.genus.notna()]
CAL=0.20
sp=f.groupby(['genus','species']).isolate_id.nunique().reset_index(name='iso')
sp['cal']=np.floor(sp.iso*CAL).astype(int)
gen=sp.groupby('genus').agg(iso=('iso','sum')).reset_index()
gen['cal']=np.floor(gen.iso*CAL).astype(int)
gcal=dict(zip(gen.genus,gen.cal))
tot_iso=sp.iso.sum(); n_sp=len(sp)
rows=[]
for a in (0.01,0.05,0.10):
    need=math.ceil(1/a)-1
    t1=sp[sp.cal>=need]
    rest=sp[sp.cal<need].copy()
    rest['gcal']=rest.genus.map(gcal)
    t2=rest[rest.gcal>=need]; t3=rest[rest.gcal<need]
    rows.append(dict(alpha=a,need=need,
      sp1=len(t1),sp2=len(t2),sp3=len(t3),
      iso1=int(t1.iso.sum()),iso2=int(t2.iso.sum()),iso3=int(t3.iso.sum())))
    print(f"alpha={a}  (필요 캘리브레이션 분리주 >= {need})")
    for nm,d in (("종 수준 분위수",t1),("속 수준 풀링",t2),("한계 분위수 풀링",t3)):
        print(f"   {nm:<16} 종 {len(d):>5} ({len(d)/n_sp*100:5.1f}%) | 분리주 {d.iso.sum():>7,} ({d.iso.sum()/tot_iso*100:5.1f}%)")
    print()
json.dump(dict(cal_fraction=CAL,n_species=int(n_sp),n_isolates=int(tot_iso),tiers=rows),
          open('results/cal_tiers.json','w'),indent=1)
