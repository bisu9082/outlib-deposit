"""보증 성립 시 달성 커버리지의 기준 구간 (§2.9). 분할 크기만으로 정해진다.

모델 적합 전에 계산 가능하므로 사전확약에 들어간다. 본문이 인용하는 수치
(명목 아래 확률의 범위, 바닥에서의 구간)의 출처가 이 파일이다.
"""
import json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import conformal as K

ALPHA = 0.05
# 종 계층 클래스가 실제로 갖는 캘리브레이션 크기 범위를 훑는다.
# 바닥 19 부터, 실존 분할에서 가장 풍부한 종까지.
SIZES = [19, 25, 50, 100, 200, 400, 1000, 2000, 5000]
N_TEST = 2000


def main():
    out = {"_note": "보증이 성립할 때 달성 커버리지가 놓일 95 % 구간. "
                    "모델 불필요 — n_cal, n_test 만으로 정해진다.",
           "alpha": ALPHA, "level": 0.95, "n_test_assumed": N_TEST, "bands": {}}
    pbs = []
    for n in SIZES:
        b = K.reference_band(n, N_TEST, ALPHA, reps=40000, seed=20261206)
        out["bands"][str(n)] = b
        pbs.append(b["p_below_nominal"])
    floor = out["bands"][str(K.floor_n(ALPHA))]
    out["summary"] = {
        "floor_n_cal": K.floor_n(ALPHA),
        "floor_band_lo": round(floor["lo"], 3),
        "floor_band_hi": round(floor["hi"], 3),
        "p_below_min": round(min(pbs), 2),
        "p_below_max": round(max(pbs), 2),
    }
    # --- 기각 쪽 (eq:rej / eq:beta) -------------------------------------
    idx = json.loads(pathlib.Path("runs/partitions/floor5/index.json").read_text())
    ng = [f["held_out_isolates"] for f in idx["folds"]]
    out["rejection"] = {
        "_note": "fold 기각율은 이항이고 n_g 만으로 구간이 정해진다. "
                 "eq:beta 가 fold 균등 평균이므로 작은 fold 가 큰 fold 와 같은 가중을 받는다.",
        "n_g_min": int(min(ng)), "n_g_median": int(np.median(ng)),
        "n_g_max": int(max(ng)), "n_folds": len(ng),
        "folds_resolution_ge_0p1": int(sum(1 for x in ng if x <= 10)),
        "bands": {str(g): K.rejection_band(g, 0.9, seed=20261206)
                  for g in (5, 10, 20, 50, 200, max(ng))},
        "beta_precision": {str(p): K.beta_precision(ng, p) for p in (0.5, 0.7, 0.9)},
    }
    r = out["rejection"]
    out["summary"]["reject_res_min_fold"] = round(1.0 / min(ng), 2)
    out["summary"]["reject_folds_coarse"] = r["folds_resolution_ge_0p1"]
    out["summary"]["beta_sd_fold_equal_p09"] = round(
        r["beta_precision"]["0.9"]["sd_fold_equal"], 4)
    out["summary"]["beta_sd_isoweight_p09"] = round(
        r["beta_precision"]["0.9"]["sd_isolate_weighted"], 4)

    pathlib.Path("results/coverage_band.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    s = out["summary"]
    print(f"alpha={ALPHA} | 바닥 n_cal={s['floor_n_cal']} 구간 "
          f"[{s['floor_band_lo']}, {s['floor_band_hi']}]")
    print(f"명목 아래 확률 {s['p_below_min']}–{s['p_below_max']} "
          f"(n_cal {min(SIZES)}–{max(SIZES)})")
    for n in SIZES:
        b = out["bands"][str(n)]
        print(f"   n_cal={n:5d}  기대 {b['expected']:.4f}  "
              f"[{b['lo']:.4f}, {b['hi']:.4f}]  P(<nominal) {b['p_below_nominal']:.2f}")
    r = out["rejection"]
    print(f"\n기각 쪽: n_g {r['n_g_min']}–{r['n_g_max']} (중위 {r['n_g_median']}), "
          f"분해능 0.1 이상인 fold {r['folds_resolution_ge_0p1']}/{r['n_folds']}")
    for g, b in r["bands"].items():
        print(f"   n_g={int(g):6d}  분해능 {b['resolution']:.3f}  "
              f"p=0.9 에서 95% [{b['lo']:.3f}, {b['hi']:.3f}]")
    for p, q in r["beta_precision"].items():
        print(f"   p={p}: beta_hat SD  fold 균등 {q['sd_fold_equal']:.4f}  |  "
              f"isolate 가중 {q['sd_isolate_weighted']:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
