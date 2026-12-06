"""통합 검사 — 분할 -> 학습 -> 점수 -> conformal -> 산출물이 끝까지 이어지는가.

합성 공급자를 쓰므로 **결과가 아니다.** 다만 커버리지는 분포 무관이라 모델이
나빠도 명목을 지켜야 한다 — 이 성질이 배선 오류를 드러낸다. 실제로 드러냈다:
캘리브레이션에 msp(=-max p)를 쓰고 예측집합에 -p_y 를 쓴 불일치로 커버리지가
0.95 대신 0.135 가 나왔다 (2026-12-06).
"""
import json, math, pathlib, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
fails = []

with tempfile.TemporaryDirectory() as td:
    r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/run_fold.py"),
                        "--synthetic", "--fold", "0", "--epochs", "3",
                        "--max-isolates", "900", "--out", td],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout + r.stderr); sys.exit("run_fold.py 실패")
    out = pathlib.Path(td) / "fold_00"
    need = ["scores_in.parquet", "scores_out.parquet", "cal_quantiles.json",
            "thresholds.json", "fold_meta.json"]
    for f in need:
        ok = (out / f).exists() and (out / f).stat().st_size > 0
        print(f"  {'OK  ' if ok else 'FAIL'} 산출물 {f}")
        if not ok: fails.append(f)
    meta = json.loads((out / "fold_meta.json").read_text())
    n = 900
    for a, v in meta["coverage"].items():
        nom = 1 - float(a)
        se = math.sqrt(nom * (1 - nom) / n)
        ok = abs(v["coverage"] - nom) < 5 * se + 0.01
        print(f"  {'OK  ' if ok else 'FAIL'} alpha={a} 커버리지 {v['coverage']:.3f} "
              f"vs 명목 {nom:.2f} (허용 ±{5*se+0.01:.3f})")
        if not ok: fails.append(f"coverage a={a}")
        if "margin_out" not in v: fails.append("margin_out 누락")
    import pyarrow.parquet as pq
    cols = set(pq.read_schema(out / "scores_in.parquet").names)
    want = {"msp", "energy", "odin", "mahalanobis", "knn", "mcdropout", "y", "isolate"}
    ok = want <= cols
    print(f"  {'OK  ' if ok else 'FAIL'} scores_in 열 {sorted(cols)}")
    if not ok: fails.append("scores 열")

print()
if fails:
    print("실패:", ", ".join(map(str, fails)))
sys.exit(1 if fails else 0)
