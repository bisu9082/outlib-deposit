"""outlib · conformal 층 (§2.5)

두 보증을 코드로 옮긴다.
  eq:cov  Pr(Y in C(X) | Y in L) >= 1-alpha   — 분할 conformal, 계층 조건화
  eq:rej  Pr(C(X) = 공집합 | Y notin L) >= 1-beta — fold 간 추정

적합도 점수는 s(x,y) = -(클래스 y 의 점수) 로 받는다. 본문은 점수가 순서만
유도한다고 쓰므로(§2.8), 여기서는 **작을수록 그 라벨에 부합** 하는 방향으로
통일해서 받는다. 호출자가 방향을 맞춘다.

유한표본 분위수: n 개 캘리브레이션 점수 중 k = ceil((n+1)(1-alpha)) 번째로 작은 값.
k <= n 이어야 하므로 n >= ceil(1/alpha) - 1 — 이것이 §2.5 의 바닥이다.
"""
import math
import numpy as np

TIER_SPECIES, TIER_GENUS, TIER_MARGINAL = "species", "genus", "marginal"


def floor_n(alpha):
    """계층 분위수가 성립하는 최소 캘리브레이션 점 수."""
    return math.ceil(1 / alpha) - 1


def finite_quantile(scores, alpha):
    """ceil((n+1)(1-alpha)) 번째로 작은 값. 성립하지 않으면 None."""
    n = len(scores)
    if n < floor_n(alpha):
        return None
    k = math.ceil((n + 1) * (1 - alpha))
    if k > n:
        return None
    return float(np.sort(np.asarray(scores, dtype=float))[k - 1])


def calibrate(cal_scores, y_cal, genus_of_class, alpha, n_classes):
    """계층 분위수. 종 -> 속 풀링 -> 한계 풀링 (§2.5).

    cal_scores: (n_cal,) 각 캘리브레이션 점의 **참라벨에 대한** 적합도 점수
    y_cal:      (n_cal,) 참라벨 (정수)
    genus_of_class: 길이 n_classes, 클래스 -> 속 id
    반환: q[c] 와 tier[c]
    """
    cal_scores = np.asarray(cal_scores, dtype=float)
    y_cal = np.asarray(y_cal)
    by_class = {c: cal_scores[y_cal == c] for c in range(n_classes)}
    by_genus = {}
    for c in range(n_classes):
        by_genus.setdefault(genus_of_class[c], []).append(by_class[c])
    by_genus = {g: (np.concatenate(v) if v else np.empty(0))
                for g, v in by_genus.items()}
    marg = finite_quantile(cal_scores, alpha)
    if marg is None:
        raise ValueError(f"한계 분위수조차 성립하지 않는다: n={len(cal_scores)}, "
                         f"필요 {floor_n(alpha)}")
    q = np.empty(n_classes); tier = [None] * n_classes
    for c in range(n_classes):
        qs = finite_quantile(by_class[c], alpha)
        if qs is not None:
            q[c], tier[c] = qs, TIER_SPECIES; continue
        qg = finite_quantile(by_genus[genus_of_class[c]], alpha)
        if qg is not None:
            q[c], tier[c] = qg, TIER_GENUS; continue
        q[c], tier[c] = marg, TIER_MARGINAL
    return {"q": q, "tier": tier, "marginal_q": marg, "alpha": alpha,
            "n_cal": int(len(cal_scores)),
            "floor": floor_n(alpha)}


def prediction_sets(score_matrix, cal):
    """C(X) = { y : s(x,y) <= q[y] }. 반환 (n, C) 불리언."""
    return np.asarray(score_matrix, dtype=float) <= cal["q"][None, :]


def coverage(sets, y_true):
    """eq:cov 의 경험 추정. 참라벨이 집합에 있는 비율."""
    y_true = np.asarray(y_true)
    return float(sets[np.arange(len(y_true)), y_true].mean())


def coverage_by_tier(sets, y_true, cal):
    """계층별 커버리지. 분위수를 빌린 종은 종 조건부로 보고하지 않는다(§2.5)."""
    y_true = np.asarray(y_true)
    hit = sets[np.arange(len(y_true)), y_true]
    out = {}
    for t in (TIER_SPECIES, TIER_GENUS, TIER_MARGINAL):
        m = np.array([cal["tier"][c] == t for c in y_true])
        out[t] = {"n": int(m.sum()),
                  "coverage": float(hit[m].mean()) if m.any() else None}
    return out


def rejection_rate(sets):
    """eq:rej 의 fold 내 성분. 공집합 비율."""
    return float((~sets.any(axis=1)).mean())


def beta_hat(per_fold_rates):
    """eq:beta. fold 균등 평균의 여집합. 산포도 함께 반환(본문 요구)."""
    r = np.asarray(per_fold_rates, dtype=float)
    return {"beta_hat": float(1 - r.mean()), "mean_rejection": float(r.mean()),
            "min": float(r.min()), "median": float(np.median(r)),
            "max": float(r.max()), "n_folds": int(len(r))}


def reference_band(n_cal, n_test, alpha, level=0.95, reps=20000, seed=0):
    """보증이 성립할 때 **달성 커버리지가 놓일 구간**.

    분할 크기만으로 정해지므로 모델을 적합하기 전에 계산할 수 있다. 이게 없으면
    명목 아래로 내려간 fold 를 실패로 오독한다 — 보증이 완벽해도 그런 fold 는
    절반가량 나온다.

    교환가능·연속 점수에서 캘리브레이션 조건부 커버리지는
    Beta(k, n_cal+1-k), k = ceil((n_cal+1)(1-alpha)) 를 따르고,
    유한한 시험 표본이 이항 잡음을 더한다.
    """
    k = math.ceil((n_cal + 1) * (1 - alpha))
    if k > n_cal:
        return None
    rng = np.random.default_rng(seed)
    c = rng.beta(k, n_cal + 1 - k, size=reps)
    emp = rng.binomial(n_test, c) / n_test
    lo, hi = (1 - level) / 2, 1 - (1 - level) / 2
    return {"alpha": alpha, "n_cal": int(n_cal), "n_test": int(n_test),
            "expected": float(k / (n_cal + 1)),
            "lo": float(np.quantile(emp, lo)), "hi": float(np.quantile(emp, hi)),
            "p_below_nominal": float((emp < 1 - alpha).mean()), "level": level}


def rejection_band(n_g, p_true, level=0.95, reps=40000, seed=0):
    """fold 하나의 기각율이 놓일 구간. 이항 — n_g 만으로 정해진다.

    n_g 가 작은 fold 는 기각율이 1/n_g 격자 위에만 놓인다. eq:beta 가 fold
    균등 평균이므로 그런 fold 가 n_g=8476 짜리와 같은 가중을 받는다.
    """
    rng = np.random.default_rng(seed)
    r = rng.binomial(n_g, p_true, size=reps) / n_g
    lo, hi = (1 - level) / 2, 1 - (1 - level) / 2
    return {"n_g": int(n_g), "p_true": float(p_true),
            "resolution": 1.0 / n_g,
            "lo": float(np.quantile(r, lo)), "hi": float(np.quantile(r, hi)),
            "level": level}


def beta_precision(n_list, p_true):
    """분할이 정하는 beta_hat 의 정밀도 천장. 방법과 무관하다.

    beta_hat = 1 - mean_g(r_g) 이고 r_g 는 이항이므로
    Var(beta_hat) = (1/|G|^2) * sum_g p(1-p)/n_g.
    """
    n = np.asarray(n_list, dtype=float)
    G = len(n)
    var = p_true * (1 - p_true) * np.sum(1.0 / n) / G ** 2
    # isolate 가중과 비교 — 같은 자료에서 다른 정밀도가 나온다
    w = n / n.sum()
    var_w = p_true * (1 - p_true) * np.sum(w ** 2 / n)
    return {"p_true": float(p_true), "n_folds": G,
            "sd_fold_equal": float(math.sqrt(var)),
            "sd_isolate_weighted": float(math.sqrt(var_w)),
            "sum_inv_n": float(np.sum(1.0 / n))}
