# 격자에서 stem stride를 4로 고정했을 때 비닝별 예산 (비닝-stride 혼입 제거)
import json, sys
sys.path.insert(0,'/home/claude/biopanel/scripts')
from _cnn import bench
N=473140; FOLDS=42; ACCEL=20; EPOCHS=30
rows={}
for n_bins,da in [(18000,'1 Da'),(9000,'2 Da'),(6000,'3 Da')]:
    par,s=bench(n_bins,400,4)
    fold_h = s*N*EPOCHS/3600/ACCEL
    rows[da]=dict(n_bins=n_bins,params=par,s_per_sample=round(s,5),fold_h=round(fold_h,2))
    print(f"{da:>6} / stride 4 : {par:,} params | {s:.5f} s/sample | fold(30ep) {fold_h:.2f} h | 42 fold {fold_h*FOLDS:.0f} h")

a,b = rows['3 Da']['fold_h'], rows['1 Da']['fold_h']
full = (a+b)*2*FOLDS
red  = a*FOLDS + (a + b + b)*8
print(f"\n전체격자  (1 Da+3 Da) x 정규화 2 x 42 fold          = {full:.0f} h = {full/24:.1f} 일 (가속 20x)")
print(f"축소격자  주결과 3 Da 42 fold + 나머지 3 셀 8 fold   = {red:.0f} h = {red/24:.1f} 일")
print(f"1 Da 비용배수 (stride 4 고정) = {b/a:.1f}x")
rows['budget']=dict(full_h=round(full,1),reduced_h=round(red,1),accel=ACCEL,epochs=EPOCHS,N=N,folds=FOLDS)
json.dump(rows,open('results/model_budget3.json','w'),indent=1)
