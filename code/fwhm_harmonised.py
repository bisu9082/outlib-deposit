"""조화 파이프라인 적용 후 봉우리 폭 재측정.
R2 지적: stride 근거를 원시 fid에서 쟀는데 학습은 조화 프로파일로 한다. 표현이 다르다.
Zenodo가 조화 RKI(717MB)를 504로 거절하므로, 공개된 파라미터
(preprocessing_parameters.json)를 같은 스펙트럼에 그대로 적용해 비교한다.
파이프라인 순서는 공개 명세 그대로:
  mass range -> clip -> sqrt -> SG(9,2) -> grey_opening baseline(201) -> clip
  -> TIC(10000) -> 1 Da aggregation
"""
import json, numpy as np, pandas as pd
from scipy.signal import savgol_filter, find_peaks, peak_widths
from scipy.ndimage import grey_opening, uniform_filter1d
import sys; sys.path.insert(0,'scripts')
from fwhm_measure import entries, fetch, parse_acqu, decode   # 원시 접근 재사용

RAW = pd.read_csv('results/fwhm_peaks.csv')
GEN = sorted(RAW.genus.unique())
print(f"원시 측정 대상 {len(GEN)}속 / {len(RAW)} 봉우리")

def harmonise(mz, y):
    k = (mz >= 2000) & (mz <= 20000); mz, y = mz[k], y[k]
    y = np.maximum(y, 0)
    y = np.sqrt(y)                                   # step 2
    y = savgol_filter(y, 9, 2)                       # step 3
    base = uniform_filter1d(grey_opening(y, size=201, mode='nearest'), 201, mode='nearest')
    y = np.maximum(y - base, 0)                      # step 4 + clip
    if y.sum() > 0: y = y / y.sum() * 10000.0        # step 5
    edges = np.arange(2000, 20001, 1.0)              # step 7: 1 Da aggregation
    idx = np.clip(np.searchsorted(edges, mz) - 1, 0, len(edges) - 2)
    dense = np.zeros(len(edges) - 1)
    np.add.at(dense, idx, y)
    centres = edges[:-1] + 0.5
    return centres, dense

rows = []
for g in GEN:
    cands = [n for n in entries if n.endswith("/fid") and n.split("/")[0] == g]
    if not cands: continue
    name = sorted(cands)[0]
    try:
        p = parse_acqu(fetch(name.rsplit("/",1)[0] + "/acqu").decode("latin-1"))
        mz, y = decode(fetch(name), p)
    except Exception as e:
        print("  건너뜀", g, type(e).__name__); continue
    c, d = harmonise(mz, y)
    if d.max() <= 0: continue
    pk, _ = find_peaks(d, height=np.percentile(d, 99), distance=10)
    if len(pk) < 5: continue
    w, _, _, _ = peak_widths(d, pk, rel_height=0.5)   # 1 Da 격자이므로 폭 = Da
    for m_, f_ in zip(c[pk], w):
        rows.append((g, float(m_), float(f_)))
    print(f"  {g:<22} 봉우리 {len(pk):>3} | FWHM 중앙값 {np.median(w):6.2f} Da")

a = np.array([(r[1], r[2]) for r in rows])
raw_med = float(RAW.fwhm.median())
har_med = float(np.median(a[:,1]))
print(f"\n원시   FWHM 중앙값 {raw_med:6.2f} Da  (n={len(RAW)})")
print(f"조화후 FWHM 중앙값 {har_med:6.2f} Da  (n={len(a)})")
print(f"배수 {har_med/raw_med:.2f}x")
out = {"raw_median": round(raw_med,2), "harmonised_median": round(har_med,2),
       "ratio": round(har_med/raw_med,2), "n_peaks": len(a),
       "n_genera": len(set(r[0] for r in rows)), "by_window": {}}
print("\nm/z 구간별 (조화후)")
for lo,hi in [(2000,6000),(6000,10000),(10000,20000)]:
    k=(a[:,0]>=lo)&(a[:,0]<hi)
    if k.sum()>=3:
        med=float(np.median(a[k,1])); out["by_window"][f"{lo}-{hi}"]={"n":int(k.sum()),"median":round(med,2)}
        print(f"  {lo:>6}-{hi:<6} n={k.sum():>4} 중앙값 {med:6.2f} Da")
json.dump(out, open('results/fwhm_harmonised.json','w'), indent=1)
pd.DataFrame(rows, columns=['genus','mz','fwhm']).to_csv('results/fwhm_harmonised_peaks.csv', index=False)
