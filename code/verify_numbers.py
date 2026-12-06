"""Methods 수치 검증. 양방향.
  정방향: REQUIRED 키의 tex 문자열이 본문에 있는가
  역방향: 본문의 모든 측정값 토큰이 numbers.json에 출처가 있는가
하나라도 실패하면 exit 1."""
import json, re, sys, pathlib

N = json.load(open('results/numbers.json'))
PROV = N.pop("_provenance", {})
TEX = [pathlib.Path(p) for p in (sys.argv[1:] or ['latex/02_methods.tex'])]
raw = "\n".join(t.read_text(encoding='utf-8') for t in TEX)
body = re.sub(r'\\(?:citep|citet|ref|eqref|label|cite)\{[^}]*\}', ' ', raw)
body = re.sub(r'(?m)(?<!\\)%.*', '', body)

REQUIRED = [
 "corpus_spectra","corpus_isolates","sites","countries","deposits",
 "labelled_spectra","mixed_excluded",
 "analysis_spectra","analysis_isolates","analysis_species","analysis_genera","analysis_families",
 "driams_completeness","multi_spectrum_isolates","max_spectra_per_isolate",
 "folds_3","folds_5","folds_10","fold5_spectra","fold5_isolates","fold5_species",
 "top_fold_isolates","top_fold_share",
 "median_species_isolates","max_species_isolates",
 "a05_species_tier_n","a05_species_tier_pct","a05_species_tier_iso_pct",
 "a05_marginal_pct","a05_marginal_iso_pct","cal50_species_pct",
 "params_backbone","params_total",
 "grid_subset_folds","fold_hours_main","total_gpu_hours","stem_stride","bin_main",
 "leak_claimed_genera","leak_survive_genera","leak_removed_genera",
 "fwhm_peaks","fwhm_genera","fwhm_median","fwhm_median_low","fwhm_median_mid","samples_per_fwhm",
 "parser_points","parser_mz_lo","parser_mz_hi",
 "dep_marisma_pct","dep_driams_pct","dep_msumg_pct","instrument_labelled_pct",
 "marisma_score_floor","bruker_species_score","no_threshold_pct",
]
WORDS = {"sites":"ten","countries":"three","deposits":"seven",
         "median_species_isolates":"six","grid_subset_folds":"eight"}

# 설계 상수: 측정값이 아니므로 출처 불필요. 추가할 때 이유를 함께 적는다.
DESIGN = {
 2000: "m/z 하한", 20000: "m/z 상한", 6000: "FWHM 구간 경계 m/z", 10000: "FWHM 구간 경계 m/z", 30: "고정 epoch 수", 256: "배치 크기 / FC 폭",
 19: "alpha=0.05 유한표본 분위수 하한", 201: "조화 릴리스 베이스라인 보정 window(공개 파라미터)", 206: "원시 소스 합계 GB", 99: "alpha=0.01 하한", 20: "캘리브레이션 분율 백분율",
 64: "채널 폭", 128: "채널 폭", 32: "채널 폭",
 85: "ACA highlights 문자 상한(저널 규정)",
}

# 설계 상수 중 백분율 토큰: 사전확약된 목표 오지정률(§2.6). 측정값 아님.
DESIGN_PCT = {
 "1\\,\\%": "사전확약 목표 오지정률(§2.6)",
 "2\\,\\%": "사전확약 목표 오지정률(§2.6)",
 "5\\,\\%": "사전확약 목표 오지정률(§2.6)",
 "95\\,\\%": "기준 구간의 신뢰수준(§2.9, 설계값)",
}

fail = []

# ---- 정방향
for k in REQUIRED:
    if k not in N: fail.append(("정방향", k, "numbers.json에 없음")); continue
    tex = N[k]["tex"]
    if tex in body: continue
    w = WORDS.get(k)
    if w and re.search(rf"\b{w}\b", body): continue
    fail.append(("정방향", k, f"본문에 없음: {tex!r}"))

# ---- 역방향
def _norm(s): return s.replace("\\,", "")
known_tex = {v["tex"] for k,v in N.items() if isinstance(v,dict) and "tex" in v}
known_tex |= {_norm(x) for x in known_tex}
known_val = {v["value"] for v in N.values() if isinstance(v,dict) and "value" in v}
thou = set(re.findall(r'\d+\{,\}\d+', body))
# highlights 는 \, 없이 \% 를 쓴다. 둘 다 받고 비교 전에 \, 를 지워 정규화한다.
# (이 구멍 때문에 highlights 의 구 수치 13.4\% 가 검증을 통과했다 — 2026-12-06)
pct  = set(re.findall(r'\d+(?:\.\d+)?(?:\\,)?\\%', body))
sci  = set(re.findall(r'\d\.\d+\s*\\times\s*10\^\{-?\d+\}', body))
for tok in sorted(thou | pct | sci):
    if _norm(tok) not in known_tex and tok not in DESIGN_PCT \
            and _norm(tok) not in {_norm(x) for x in DESIGN_PCT}:
        fail.append(("역방향", tok, "numbers.json에 출처 없음"))
stripped = body
for t in thou | pct | sci: stripped = stripped.replace(t, ' ')
for n in sorted({int(x) for x in re.findall(r'(?<![\d.])(\d+)(?![\d.])', stripped) if int(x) >= 20}):
    if n in known_val or n in DESIGN: continue
    fail.append(("역방향", str(n), "맨정수: 출처도 설계상수 등록도 없음"))

print(f"정방향 {len(REQUIRED)} 키 | 역방향 토큰 {len(thou|pct|sci)} + 맨정수 | 불일치 {len(fail)}")
for d,k,msg in fail: print(f"  FAIL [{d}] {k:<24} {msg}")
if PROV: print(f"\n출처: {PROV['corpus']['zenodo_record']} / {PROV['corpus']['file']} "
               f"sha256 {PROV['corpus']['sha256'][:16]}... rows {PROV['corpus']['rows']:,}")
print("\nPASS" if not fail else "\nFAIL")
sys.exit(1 if fail else 0)
