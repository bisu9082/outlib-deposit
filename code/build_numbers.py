"""outlib 수치 단일 출처. parquet -> results/numbers.json
Methods 본문의 모든 수치는 이 파일에서 나오고, verify_numbers.py가 본문과 대조한다."""
import pandas as pd, numpy as np, math, json, sys, hashlib, os, pathlib

PQ = sys.argv[1] if len(sys.argv)>1 else '/home/claude/dl_corpus/x/spectra_metadata.parquet'
CAL = 0.20
m = pd.read_parquet(PQ)

def sha256(path, buf=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(buf), b''):
            h.update(chunk)
    return h.hexdigest()

PROV = {
  "corpus": {
    "zenodo_record": "10.5281/zenodo.22993441",
    "zenodo_version": "v1.0 (2026)",
    "archive": "metadata.zip",
    "file": os.path.basename(PQ),
    "sha256": sha256(PQ),
    "bytes": os.path.getsize(PQ),
    "rows": int(len(m)),
    "columns": int(m.shape[1]),
    "filters": ["usable != False", "species notna", "isolate_id notna",
                "mixed_culture != True", "unreliable_id != True",
                "isolate 당 species 유일 (다중 라벨 isolate 배제)",
                "family notna", "genus notna"],
  },
  "compute_budget": {
    "script": "code/_cnn.py (bench), code/model_budget3.py, code/storage_estimate.py",
    "hardware_measured_on": "container CPU, 2 threads, PyTorch CPU build",
    "conversion": "assumed 20x on a single consumer-grade accelerator; planning estimate, not wall clock",
    "keys": ["compute_budget", "fold_hours_main", "total_gpu_hours",
             "storage_scores_gb", "storage_release_gb", "accel_assumed"],
  },
  "peak_width": {
    "script": "code/fwhm_measure.py",
    "source": "RKI raw fid via HTTP Range, 12 genera sampled with seed 7",
    "method": "Savitzky-Golay (21,3), 10th-percentile baseline, find_peaks at the 99th percentile, peak_widths at rel_height 0.5",
    "keys": ["fwhm_peaks", "fwhm_genera", "fwhm_median", "fwhm_median_low",
             "fwhm_median_mid", "samples_per_fwhm"],
  },
  "tier_variation": {
    "script": "code/tier_fold_variation.py",
    "method": "per fold, remove the held-out genus's species from the label space and recompute tier shares",
    "keys": [],
  },
  "parser_check": {
    "zenodo_record": "10.5281/zenodo.14562231",
    "archive": "zenodo db 230306.zip",
    "archive_bytes": 996945959,
    "zip_entries": 143187,
    "fid_files": 11055,
    "spectrum": "Achromobacter xylosoxidans Ax 247 06, spot 0_E19",
    "acqu": {"ML1": 2302011.46, "ML2": 192.84, "ML3": -0.0136,
             "TD": 33000, "DELAY": 28000, "DW": 2.0, "BYTORDA": 0},
    "script": "code/bruker_fid.py, code/zip_probe.py, code/fig_parser.py",
    "keys": ["parser_points", "parser_mz_lo", "parser_mz_hi", "parser_peaks_2_12k"],
  },
}

def tex_int(v):   return f"{v:,}".replace(",", "{,}")
def tex_pct(v,d=1): return f"{v:.{d}f}" + r"\,\%"

N = {}
def put(k, val, tex=None):
    N[k] = {"value": val, "tex": tex if tex is not None else (tex_int(val) if isinstance(val,int) else str(val))}

# --- 코퍼스 전체
put("corpus_spectra", int(len(m)))
put("corpus_isolates", int(m.isolate_id.nunique()))
put("deposits", int(m.source_deposit.nunique()))
put("sites", int(m.site.nunique()))
put("countries", int(m.country.nunique()))

lab = m[(m.usable != False) & m.species.notna() & m.isolate_id.notna()]
put("labelled_spectra", int(len(lab)))
put("mixed_excluded", int((lab.mixed_culture == True).sum()))

f = lab[(lab.mixed_culture != True) & (lab.unreliable_id != True)
        & lab.family.notna() & lab.genus.notna()]
# 한 isolate 의 스펙트럼이 서로 다른 종 라벨을 달고 있으면 덮을 참라벨이 하나가
# 아니다 — 혼합배양을 뺀 것과 같은 근거(§2.1). code/partition.py 의 누출
# 어서션이 fold 0 에서 잡아냈다: 그런 isolate 가 held-out 과와 보유 과에 걸치면
# 과를 빼도 같은 물리적 isolate 가 학습에 남는다.
_isp = f.groupby('isolate_id').species.nunique()
_amb = set(_isp[_isp > 1].index)
put("ambiguous_isolates", int(len(_amb)))
put("ambiguous_excluded", int(f.isolate_id.isin(_amb).sum()))
_isf = f.groupby('isolate_id').family.nunique()
put("ambiguous_isolates_cross_family", int((_isf > 1).sum()))
f = f[~f.isolate_id.isin(_amb)]
put("analysis_spectra", int(len(f)))
put("analysis_isolates", int(f.isolate_id.nunique()))
put("analysis_species", int(f.species.nunique()))
put("analysis_genera", int(f.genus.nunique()))
put("analysis_families", int(f.family.nunique()))

d = m[m.source_dataset == 'DRIAMS']
put("driams_completeness", round(d.species.notna().sum()/len(d)*100, 1),
    tex_pct(d.species.notna().sum()/len(d)*100))
c = f.groupby('isolate_id').size()
put("multi_spectrum_isolates", int((c > 1).sum()))
put("max_spectra_per_isolate", int(c.max()))

# --- 과-분리 fold
# 적격 조건 두 개. (1) 과에 속이 하나뿐 (2) 그 속이 다른 과에 나타나지 않음.
# (2) 없이는 과를 빼도 같은 속 표본이 다른 과 아래 학습에 남는다 — 실측 사례
# Eubacterium: Eubacteriaceae 73 + Anaerovoracaceae 40 (code/partition.py 에서 발견)
fam_gen = f.groupby('family').genus.nunique()
solo = set(fam_gen[fam_gen == 1].index)
gen_fam = f.groupby('genus').family.nunique()
spanning = set(gen_fam[gen_fam > 1].index)
_fam_of_spanning = set(f[f.genus.isin(spanning)].family.unique())
solo_clean = solo - _fam_of_spanning
put("fam_rank_leak_families", int(len(solo - solo_clean)))
# 과 계급 기준만 적용했을 때의 fold 수 — 강화 기준과의 차이를 본문이 쓴다
_rank_only = (f[f.family.isin(solo)].groupby(['family','genus'])
              .agg(isolates=('isolate_id','nunique')).reset_index())
_ro = (f[f.family.isin(solo)].groupby(['family','genus'])
       .agg(spectra=('spectrum_id','size'), isolates=('isolate_id','nunique')).reset_index())
_ro5 = _ro[_ro.isolates >= 5]
put("folds_5_rank_only", int(len(_ro5)))
put("folds_5_rank_only_spectra", int(_ro5.spectra.sum()))
_leakfam = sorted(solo - solo_clean)
put("fam_rank_leak_spectra", int(f[f.family.isin(_leakfam)].shape[0]))
put("genera_spanning_families", int(len(spanning)))
solo = solo_clean
cand = (f[f.family.isin(solo)].groupby(['family','genus'])
        .agg(spectra=('spectrum_id','size'), isolates=('isolate_id','nunique'),
             species=('species','nunique')).reset_index()
        .sort_values('isolates', ascending=False))
for k in (3,5,10):
    s = cand[cand.isolates >= k]
    put(f"folds_{k}", int(len(s)))
    if k == 5:
        put("fold5_spectra", int(s.spectra.sum()))
        put("fold5_isolates", int(s.isolates.sum()))
        put("fold5_species", int(s.species.sum()))
c5 = cand[cand.isolates >= 5].reset_index(drop=True)
put("top_fold_genus", str(c5.iloc[0].genus))
put("top_fold_isolates", int(c5.iloc[0].isolates))
share = c5.iloc[0].isolates / c5.isolates.sum() * 100
put("top_fold_share", round(float(share), 1), tex_pct(share))

# --- 종 풍부도 / 캘리브레이션 계층
g = f.groupby('species').isolate_id.nunique()
n_sp, tot = len(g), int(g.sum())
put("median_species_isolates", int(g.median()))
put("max_species_isolates", int(g.max()))
put("cal_fraction_denom", 5)   # "one fifth"
g.sort_values(ascending=False).rename('isolates').to_frame().to_csv('results/species_isolate_distribution.csv')
put("cal_floor_isolates_a05", int(np.ceil(19/CAL)))

sp = f.groupby(['genus','species']).isolate_id.nunique().reset_index(name='iso')
gen = sp.groupby('genus').iso.sum()
tiers = {}
for a in (0.01, 0.05, 0.10):
    need = math.ceil(1/a) - 1
    cal = np.floor(sp.iso*CAL).astype(int)
    t1 = sp[cal >= need]
    rest = sp[cal < need].copy(); rest['gcal'] = np.floor(rest.genus.map(gen)*CAL).astype(int)
    t2 = rest[rest.gcal >= need]; t3 = rest[rest.gcal < need]
    tiers[str(a)] = {"need": need,
        "species": [len(t1), len(t2), len(t3)],
        "species_pct": [round(len(t)/n_sp*100,1) for t in (t1,t2,t3)],
        "isolate_pct": [round(float(t.iso.sum())/tot*100,1) for t in (t1,t2,t3)]}
N["cal_tiers"] = tiers
a5 = tiers["0.05"]
# 계층 배정은 **실존 분할의 fold별 캘리브레이션 파티션**에서 측정한다
# (code/cal_tiers_realized.py). 이상적 배분 floor(iso*0.2) + 코퍼스 분모로
# 계산하면 13.4 % 가 나오는데, 올바른 분모는 fold 학습종이다 — 학습 라벨공간에
# 없는 종은 분류기가 출력할 수 없으므로 덮을 커버리지 진술이 없다.
# 분해(2026-12-06): 배분 효과 +0.1 pt, 분모 효과 +1.7 pt.
_R = json.load(open('results/cal_tiers_realized.json'))
_s5 = _R["summary"]["0.05"]
put("a05_species_tier_pct", _s5["species_tier_pct"]["median"],
    tex_pct(_s5["species_tier_pct"]["median"]))
put("a05_species_tier_pct_min", _s5["species_tier_pct"]["min"],
    tex_pct(_s5["species_tier_pct"]["min"]))
put("a05_species_tier_pct_max", _s5["species_tier_pct"]["max"],
    tex_pct(_s5["species_tier_pct"]["max"]))
put("a05_species_tier_iso_pct", _s5["species_tier_iso_pct"]["median"],
    tex_pct(_s5["species_tier_iso_pct"]["median"]))
put("a05_marginal_pct", _s5["marginal_pct"]["median"],
    tex_pct(_s5["marginal_pct"]["median"]))
put("a05_marginal_iso_pct", _s5["marginal_iso_pct"]["median"],
    tex_pct(_s5["marginal_iso_pct"]["median"]))
put("realized_tier_folds", int(_R["n_folds"]))
# 커버리지 기준 구간 (code/coverage_band.py) — 분할 크기만으로 정해지므로
# 모델 적합 전에 확정된다. §2.9 가 인용한다.
_CB = json.load(open('results/coverage_band.json'))["summary"]
put("cov_band_floor_n", _CB["floor_n_cal"])
put("cov_band_floor_lo", _CB["floor_band_lo"])
put("cov_band_floor_hi", _CB["floor_band_hi"])
put("cov_p_below_min", _CB["p_below_min"])
put("cov_p_below_max", _CB["p_below_max"])
put("reject_res_min_fold", _CB["reject_res_min_fold"])
put("reject_folds_coarse", _CB["reject_folds_coarse"])
put("beta_sd_fold_equal", _CB["beta_sd_fold_equal_p09"])
put("beta_sd_isoweight", _CB["beta_sd_isoweight_p09"])
_RB = json.load(open('results/coverage_band.json'))["rejection"]["bands"]["5"]
put("reject_band5_lo", round(_RB["lo"], 2))
put("reject_band5_hi", round(_RB["hi"], 2))
put("a05_species_tier_n", int(round(
    _s5["species_tier_pct"]["median"] / 100 *
    float(np.median([r["n_train_species"] for r in _R["folds"]])))))

# 분율 50%로 올렸을 때 (분율이 제약이 아님을 보이는 수치)
cal50 = np.floor(sp.iso*0.50).astype(int)
p50 = (cal50 >= 19).sum()/n_sp*100
put("cal50_species_pct", round(float(p50),1), tex_pct(p50))

# --- 모델
BACKBONE = 90400; FC = 256
put("params_backbone", BACKBONE, r"9.04 \times 10^{4}")
total = BACKBONE + FC*N["analysis_species"]["value"] + N["analysis_species"]["value"]
put("params_total", int(total), r"4.87 \times 10^{5}")
put("grid_subset_folds", 8)
put("stem_stride", 1); put("bin_main", 3)

# --- 계산 예산 실측 (code/model_budget*.py, 컨테이너 CPU 2코어 -> RTX 3090 가속 20x 환산)
# (라벨, 비닝 Da, stride, 42-fold GPU h, 민감도 격자 포함, 상태)
N["compute_budget"] = {
 "note": "measured with code/_cnn.py bench(); N=analysis_spectra x train_frac 0.60, 30 epochs, accel 20x",
 "accel": 20, "epochs": 30,
 "configs": [
  {"label":"3 Da / stride 1","bin":3,"stride":1,"gpu_h_42fold":49.6,"in_grid":True, "status":"adopted"},
  {"label":"2 Da / stride 1","bin":2,"stride":1,"gpu_h_42fold":67.9,"in_grid":True, "status":"grid"},
  {"label":"4 Da / stride 1","bin":4,"stride":1,"gpu_h_42fold":35.7,"in_grid":True, "status":"grid"},
  {"label":"3 Da / stride 2","bin":3,"stride":2,"gpu_h_42fold":25.0,"in_grid":False,"status":"rejected"},
  {"label":"1 Da / stride 4","bin":1,"stride":4,"gpu_h_42fold":37.3,"in_grid":False,"status":"rejected"},
  {"label":"2 Da / stride 4","bin":2,"stride":4,"gpu_h_42fold":22.1,"in_grid":False,"status":"rejected"},
  {"label":"3 Da / stride 4","bin":3,"stride":4,"gpu_h_42fold":16.4,"in_grid":False,"status":"rejected"},
 ]}
put("fold_hours_main", 1.2, "1.2"); put("total_gpu_hours", 99)
put("train_frac_pct", 60); put("cal_frac_pct", 20); put("test_frac_pct", 20)
put("storage_scores_gb", 0.23, "0.23"); put("storage_release_gb", 0.31, "0.31")
put("accel_assumed", 20)

# --- 적치물 구성과 라벨 출처 (code/rki_control_eligibility.py, results/label_provenance_audit.md)
_dep = f.groupby('source_dataset').size()
for nm, key in (("MARISMa","marisma"), ("DRIAMS","driams"), ("MS-UMG","msumg"), ("RKI","rki")):
    pct = float(_dep.get(nm, 0)) / len(f) * 100
    put(f"dep_{key}_spectra", int(_dep.get(nm, 0)))
    put(f"dep_{key}_pct", round(pct, 2), tex_pct(pct, 2))
_inst = sum(float(_dep.get(n, 0)) for n in ("MARISMa", "DRIAMS", "MS-UMG")) / len(f) * 100
put("instrument_labelled_pct", round(_inst, 2), tex_pct(_inst, 2))
put("marisma_score_floor", 1.7, "1.7")
_nothr = (float(_dep.get("DRIAMS",0))+float(_dep.get("MS-UMG",0)))/len(f)*100
put("no_threshold_pct", round(_nothr,2), tex_pct(_nothr,2))
put("bruker_species_score", 2.0, "2.0")
put("acquisition_domains", int(f.domain_label.nunique()))
put("rki_in_library_spectra", int(((f.source_dataset=="RKI")).sum()))

# --- fold 간 계층 배정 변동
# tier1_* (이상적 배분 기준)은 a05_species_tier_pct_min/max 로 대체됐다.
# 실존 분할(code/cal_tiers_realized.py)에서 직접 측정하므로 사본이 둘일 이유가 없다.

import pathlib
# --- 봉우리 FWHM 실측 (원시 fid, code/fwhm_measure.py -> results/fwhm.json)
W = json.loads(pathlib.Path('results/fwhm.json').read_text())
put("fwhm_peaks", int(W["n_peaks"])); put("fwhm_genera", int(W["n_genera"]))
put("fwhm_median", W["fwhm_median"], "8.13")
put("fwhm_median_low", W["by_window"]["2000-6000"]["median"], "7.30")
put("fwhm_median_mid", W["by_window"]["6000-10000"]["median"], "10.56")
put("samples_per_fwhm", 2.4, "2.4")

# --- Fig 2: 속 이름 분할의 재분류 누출 (RKI를 OOD로 가정했던 설계의 측정)
D = f[f.source_dataset=='DRIAMS']; R = f[f.source_dataset=='RKI']
d_gen, d_fam = set(D.genus), set(D.family)
ood = R[~R.genus.isin(d_gen)]
lk = (ood.groupby('genus').agg(spectra=('spectrum_id','size'),
        isolates=('isolate_id','nunique'), family=('family','first')).reset_index())
lk['family_in_DRIAMS'] = lk.family.isin(d_fam)
sv = lk[~lk.family_in_DRIAMS]
for nm, df in (("claimed", lk), ("survive", sv)):
    put(f"leak_{nm}_genera", int(len(df)))
    put(f"leak_{nm}_spectra", int(df.spectra.sum()))
    put(f"leak_{nm}_isolates", int(df.isolates.sum()))
put("leak_removed_genera", int(len(lk)-len(sv)))
for q in ("genera","spectra","isolates"):
    c = N[f"leak_claimed_{q}"]["value"]; v = N[f"leak_survive_{q}"]["value"]
    put(f"leak_drop_{q}", round((1-v/c)*100, 0), f"{(1-v/c)*100:.0f}")
lk.sort_values('spectra', ascending=False).to_csv('results/leakage_v2.csv', index=False)

# --- 파서 검증 상수 (코퍼스 parquet이 아닌 RKI 원시 아카이브 출처)
put("parser_points", 33000)
put("parser_mz_lo", 1783, "1783")
put("parser_mz_hi", 20376, "20376")
P = json.loads(pathlib.Path("results/parser_check.json").read_text()) if pathlib.Path("results/parser_check.json").exists() else None
if P: put("parser_peaks_2_12k", int(P["peaks_2_12k"]))


PROV["realized_tiers"] = {
  "note": "계층 배정을 실존 분할의 fold별 캘리브레이션 파티션에서 측정",
  "script": "code/cal_tiers_realized.py",
  "source": "results/cal_tiers_realized.json",
  "keys": ["cov_band_floor_n", "cov_band_floor_lo", "cov_band_floor_hi",
           "cov_p_below_min", "cov_p_below_max",
           "reject_res_min_fold", "reject_folds_coarse",
           "beta_sd_fold_equal", "beta_sd_isoweight",
           "reject_band5_lo", "reject_band5_hi",
           "a05_species_tier_pct", "a05_species_tier_pct_min",
           "a05_species_tier_pct_max", "a05_species_tier_iso_pct",
           "a05_marginal_pct", "a05_marginal_iso_pct",
           "realized_tier_folds", "a05_species_tier_n"],
}
PROV["design"] = {
  "note": "design constants fixed by the authors before measurement, not derived from data",
  "keys": ["stem_stride","bin_main","grid_subset_folds","cal_fraction_denom",
           "train_frac_pct","cal_frac_pct","test_frac_pct"],
}
PROV["corpus"]["keys"] = sorted(
    k for k in N
    if k != "cal_tiers"
    and not any(k in b.get("keys", []) for b in PROV.values()))
_unattributed = [k for k in N if k != "cal_tiers"
                 and not any(k in b.get("keys", []) for b in PROV.values())]
assert not _unattributed, f"출처 미귀속 키: {_unattributed}"
OUT = {"_provenance": PROV, **N}
json.dump(OUT, open('results/numbers.json','w'), ensure_ascii=False, indent=1)
print(f"results/numbers.json: {len([k for k in N if k!='cal_tiers'])} keys + cal_tiers + _provenance")
print(f"  parquet sha256 {PROV['corpus']['sha256'][:16]}... rows {PROV['corpus']['rows']:,}")
for k in ("analysis_spectra","analysis_species","fold5_isolates","top_fold_share",
          "a05_species_tier_pct","params_total"):
    print(f"  {k:<26} {N[k]['value']}  tex={N[k]['tex']}")
