"""conformal 층 검증 (§2.5). **정답이 있는 검사다** — 배선 검사가 아니다.

교환가능한 합성 점수에서 분할 conformal 의 커버리지는 정리로 정해진다:
연속 점수일 때 정확히 ceil((n+1)(1-alpha)) / (n+1).
구현이 틀리면 (특히 k 의 off-by-one) 이 값에서 벗어난다.
"""
import math, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import conformal as K

rng = np.random.default_rng(20261206)
fails = []


def check(name, ok, detail):
    print(f"  {'OK  ' if ok else 'FAIL'} {name:46s} {detail}")
    if not ok:
        fails.append(name)


# --- 1. 유한표본 분위수의 정확한 커버리지 --------------------------------
print("1. 유한표본 커버리지가 이론값과 일치하는가")
for alpha in (0.01, 0.05, 0.10):
    for n in (K.floor_n(alpha), 200, 2000):
        k = math.ceil((n + 1) * (1 - alpha))
        theo = k / (n + 1)
        reps, hit = 4000, 0
        for _ in range(reps):
            cal = rng.normal(size=n)
            q = K.finite_quantile(cal, alpha)
            hit += (rng.normal() <= q)
        emp = hit / reps
        se = math.sqrt(theo * (1 - theo) / reps)
        check(f"alpha={alpha} n={n}", abs(emp - theo) < 4 * se,
              f"경험 {emp:.4f} vs 이론 {theo:.4f} (4SE={4*se:.4f})")

# --- 2. 바닥 규칙 ---------------------------------------------------------
print("\n2. 바닥 규칙: n < ceil(1/alpha)-1 이면 분위수가 없어야 한다")
for alpha in (0.01, 0.05, 0.10):
    f = K.floor_n(alpha)
    check(f"alpha={alpha} n={f-1} 거부", K.finite_quantile(rng.normal(size=f-1), alpha) is None,
          f"바닥 {f}")
    check(f"alpha={alpha} n={f} 성립", K.finite_quantile(rng.normal(size=f), alpha) is not None,
          f"바닥 {f}")

# --- 3. 계층 배정이 풍부도를 따르는가 -------------------------------------
print("\n3. 계층 배정 (종 -> 속 -> 한계)")
alpha = 0.05; floor = K.floor_n(alpha)
C, G = 30, 6
genus_of = np.repeat(np.arange(G), C // G)
# 클래스별 캘리브레이션 수: 일부는 바닥 위, 일부는 아래, 한 속은 통째로 희소
n_per = np.array([60]*5 + [floor]*5 + [3]*10 + [1]*10)
y_cal = np.concatenate([np.full(n_per[c], c) for c in range(C)])
s_cal = rng.normal(size=len(y_cal))
cal = K.calibrate(s_cal, y_cal, genus_of, alpha, C)
exp_sp = int((n_per >= floor).sum())
got_sp = sum(1 for t in cal["tier"] if t == K.TIER_SPECIES)
check("종 계층 수가 바닥 충족 클래스 수와 같다", exp_sp == got_sp, f"{got_sp} == {exp_sp}")
gen_tot = {g: int(n_per[genus_of == g].sum()) for g in range(G)}
exp_gen = sum(1 for c in range(C)
              if n_per[c] < floor and gen_tot[genus_of[c]] >= floor)
got_gen = sum(1 for t in cal["tier"] if t == K.TIER_GENUS)
check("속 계층 수가 속 합계 기준과 같다", exp_gen == got_gen, f"{got_gen} == {exp_gen}")
check("계층 합이 전체 클래스", got_sp + got_gen +
      sum(1 for t in cal["tier"] if t == K.TIER_MARGINAL) == C, f"{C} 클래스")

# --- 4. 종 계층 클래스의 조건부 커버리지 ----------------------------------
print("\n4. 종 계층 클래스에서 조건부 커버리지가 명목을 지키는가")
alpha = 0.05
C = 8
genus_of = np.arange(C)
n_cal_each = 400
y_cal = np.repeat(np.arange(C), n_cal_each)
s_cal = rng.normal(size=len(y_cal))
cal = K.calibrate(s_cal, y_cal, genus_of, alpha, C)
check("전원 종 계층", all(t == K.TIER_SPECIES for t in cal["tier"]), f"n={n_cal_each}")
n_test = 40000
y_te = rng.integers(0, C, n_test)
S = rng.normal(size=(n_test, C))          # 모든 라벨에 대한 점수, 참라벨도 같은 분포
sets = K.prediction_sets(S, cal)
cov = K.coverage(sets, y_te)
k = math.ceil((n_cal_each + 1) * (1 - alpha)); theo = k / (n_cal_each + 1)
se = math.sqrt(theo * (1 - theo) / n_test)
check("조건부 커버리지 = 이론값", abs(cov - theo) < 4 * se,
      f"{cov:.4f} vs {theo:.4f} (4SE={4*se:.4f})")
# 보증은 **캘리브레이션 추출에 대한 주변 진술**이다. 집합 하나를 고정하면 실현
# 커버리지는 그 값 주위로 흔들린다(n=400 에서 SD ~ sqrt(a(1-a)/n) ~ 0.011).
# 단일 추출에 >= 1-alpha 를 요구하면 멀쩡한 구현이 떨어진다 — 실제로 떨어뜨려 봤다.
# 올바른 검사는 추출에 대한 평균이다.
draws, covs = 300, []
for _ in range(draws):
    sc = rng.normal(size=len(y_cal))
    c2 = K.calibrate(sc, y_cal, genus_of, alpha, C)
    yq = rng.integers(0, C, 2000)
    covs.append(K.coverage(K.prediction_sets(rng.normal(size=(2000, C)), c2), yq))
mean_cov = float(np.mean(covs))
check("캘리브레이션 추출 평균 커버리지 >= 1-alpha", mean_cov >= 1 - alpha,
      f"{mean_cov:.4f} >= {1-alpha} ({draws} 추출, 추출별 SD {np.std(covs):.4f})")
check("단일 추출이 명목 아래로 내려갈 수 있다 (정상)", min(covs) < 1 - alpha,
      f"최소 {min(covs):.4f} — 위반이 아니라 유한표본 변동")
bt = K.coverage_by_tier(sets, y_te, cal)
check("계층별 보고가 종 계층만 채운다",
      bt[K.TIER_SPECIES]["n"] == n_test and bt[K.TIER_GENUS]["n"] == 0,
      f"종 {bt[K.TIER_SPECIES]['n']} / 속 {bt[K.TIER_GENUS]['n']}")

# --- 5. 라이브러리 밖은 기각되어야 한다 -----------------------------------
print("\n5. 라이브러리 밖 표본의 기각")
S_out = rng.normal(loc=6.0, size=(8000, C))   # 모든 라벨에 대해 부합도 나쁨
sets_out = K.prediction_sets(S_out, cal)
rej = K.rejection_rate(sets_out)
check("미지 표본 기각율이 높다", rej > 0.99, f"{rej:.4f}")
rej_in = K.rejection_rate(sets)
check("라이브러리 내 기각율이 낮다", rej_in < 0.05, f"{rej_in:.4f}")
b = K.beta_hat([0.98, 0.95, 0.99, 0.40])
check("beta_hat = 1 - 평균 기각율", abs(b["beta_hat"] - (1 - 0.83)) < 1e-9,
      f"{b['beta_hat']:.4f}, 산포 {b['min']}–{b['max']}")

print()
if fails:
    print("실패:", ", ".join(fails))
sys.exit(1 if fails else 0)
