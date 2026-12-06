"""저장 용량 추정 — 실행 중 디스크가 터지면 설계를 되돌리게 된다."""
import json
N=json.load(open('results/numbers.json'))
SPEC=N['analysis_spectra']['value']; FOLDS=N['folds_5']['value']
OUT_SPEC=N['fold5_spectra']['value']
SCORES=6; GRID_CELLS=6; GRID_FOLDS=8

# 열 구성: 점수 6종 float32 + 라벨 int32 + 분리주ID int32 + site int8 + instrument int8
BYTES_ROW = SCORES*4 + 4 + 4 + 1 + 1
COMPRESS = 0.45          # parquet + zstd 실측 통상치
cal_frac, test_frac = 0.20, 0.20

per_fold_in  = SPEC*(cal_frac+test_frac)      # 캘리브레이션 + 내부 시험
per_fold_out = OUT_SPEC/FOLDS                 # fold당 held-out 평균
raw_fold = (per_fold_in+per_fold_out)*BYTES_ROW
comp_fold = raw_fold*COMPRESS

main = comp_fold*FOLDS
grid = comp_fold*GRID_FOLDS*(GRID_CELLS-1)
print(f"행당 {BYTES_ROW} B | 압축계수 {COMPRESS}")
print(f"fold당 in {per_fold_in:,.0f} 행 + out {per_fold_out:,.0f} 행 -> 압축 {comp_fold/1e6:.1f} MB")
print(f"주결과 {FOLDS} fold          {main/1e6:8.1f} MB")
print(f"격자 {GRID_CELLS-1}셀 x {GRID_FOLDS} fold   {grid/1e6:8.1f} MB")
print(f"합계                    {(main+grid)/1e9:8.2f} GB")
# 분할 인덱스: 보유 분리주마다 (분리주ID, 분할코드) + fold 메타
ISO=N['analysis_isolates']['value']
idx_row = 4+1                      # int32 id + int8 partition code
cells = FOLDS + GRID_FOLDS*(GRID_CELLS-1)
idx = ISO*idx_row*cells*COMPRESS
print(f"\n분할 인덱스: 분리주 {ISO:,} x {idx_row} B x {cells} 셀 -> 압축 {idx/1e6:.0f} MB")
print(f"공개 패키지 합계          {(main+grid+idx)/1e9:8.2f} GB")
print(f"\n체크포인트: 파라미터 {N['params_total']['value']:,} x 4 B x 30 epoch x fold")
ck = N['params_total']['value']*4*30
print(f"  fold당 {ck/1e6:.0f} MB -> 전체 {ck*(FOLDS+GRID_FOLDS*(GRID_CELLS-1))/1e9:.1f} GB  (최신 1개만 보존 시 {ck/30/1e6:.0f} MB x fold)")
