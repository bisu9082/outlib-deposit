"""outlib · 기각 점수 6종 (§2.8)

상수는 results/precommit_constants.md 에서 읽는다 — 코드에 숫자를 타이핑하지
않는다. 사전확약 파일이 단일 출처이고, 둘이 갈라지면 확약이 아니다.

주 점수는 MSP. 나머지 다섯은 2차 비교이며 순위로 보고하지 않는다(§2.8).
모든 점수는 **큰 값 = 더 미지(기각 쪽)** 으로 방향을 맞춘다. conformal 층이
순서만 쓰므로(§2.5) 방향 통일이 전부다.
"""
import json, pathlib, re
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
PRECOMMIT = ROOT / "results" / "precommit_constants.md"

PRIMARY = "msp"
SECONDARY = ["energy", "odin", "mahalanobis", "knn", "mcdropout"]
ALL = [PRIMARY] + SECONDARY


def constants():
    """사전확약 파일의 **기계 판독 블록**만 읽는다. 표를 정규식으로 긁으면
    Free energy 의 `온도 $T$` 가 ODIN 것으로 잡힌다(실제 발생). 블록이 없으면
    멈춘다 — 기본값으로 때우면 확약 없이 측정한 것이 된다."""
    t = PRECOMMIT.read_text(encoding="utf-8")
    m = re.search(r"## 기계 판독 블록.*?```json\n(.*?)\n```", t, re.S)
    if not m:
        raise RuntimeError("precommit_constants.md 에 기계 판독 블록이 없다")
    b = json.loads(m.group(1))
    if b["primary_score"] != PRIMARY or b["secondary_scores"] != SECONDARY:
        raise RuntimeError("점수 목록이 사전확약과 다르다: "
                           f"{b['primary_score']} / {b['secondary_scores']}")
    return b


# ---- logit 기반 -------------------------------------------------------------
def msp(logits):
    """주 점수. 자유 상수 없음. 최대 softmax 확률의 음수."""
    z = logits - logits.max(axis=1, keepdims=True)
    p = np.exp(z); p /= p.sum(axis=1, keepdims=True)
    return -p.max(axis=1)


def energy(logits, T=1.0):
    """자유 에너지. -T logsumexp(z/T). 큰 값 = 미지."""
    z = logits / T
    m = z.max(axis=1, keepdims=True)
    return -(T * (m[:, 0] + np.log(np.exp(z - m).sum(axis=1))))


# ---- 특징 기반 -------------------------------------------------------------
def fit_mahalanobis(feat_train, y_train, n_classes):
    """class-conditional 평균 + 단일 공유 공분산, Ledoit-Wolf 수축.
    학습 파티션에서만 추정한다(§2.8)."""
    d = feat_train.shape[1]
    mu = np.zeros((n_classes, d), dtype=np.float64)
    cent = np.empty_like(feat_train, dtype=np.float64)
    for c in range(n_classes):
        m = y_train == c
        if m.sum() == 0:
            continue
        mu[c] = feat_train[m].mean(axis=0)
        cent[m] = feat_train[m] - mu[c]
    S = cent.T @ cent / max(len(cent) - 1, 1)
    # Ledoit-Wolf 수축: 목표는 등방 (tr(S)/d) I
    mu_t = np.trace(S) / d
    num = ((cent ** 2) @ np.ones(d))  # 보조
    delta = ((S - mu_t * np.eye(d)) ** 2).sum()
    beta = min(1.0, max(0.0, (num.var() / max(len(cent), 1)) / max(delta, 1e-12)))
    S = (1 - beta) * S + beta * mu_t * np.eye(d)
    P = np.linalg.pinv(S + 1e-6 * np.eye(d))
    return {"mu": mu, "prec": P, "shrinkage": float(beta)}


def mahalanobis(feat, model, _block=4096):
    """가장 가까운 클래스 중심까지의 마할라노비스 거리. 큰 값 = 미지.

    정의는 그대로다: min_c (x-mu_c)^T P (x-mu_c). **계산 방법만 바꿨다.**
    클래스마다 einsum 을 도는 방식은 클래스가 1,311개인 fold 에서 1.6e13 FLOP 을
    BLAS 없이 돌아 수 시간이 걸린다 (RKI 검증은 38 클래스라 드러나지 않았다,
    2026-12-10). P 는 대칭 양정이므로 P = L L^T 로 분해하면

        (x-mu)^T P (x-mu) = || L^T x - L^T mu ||^2

    이 되어 한 번의 GEMM 으로 전체 거리행렬이 나온다. 사전확약(§2.8)의
    단일 공유 공분산·Ledoit-Wolf 수축은 건드리지 않는다 — 같은 값을 빠르게
    구하는 것뿐이다."""
    mu, P = model["mu"], model["prec"]
    live = np.flatnonzero(np.any(mu, axis=1))
    if live.size == 0:
        return np.full(len(feat), np.inf)
    try:
        L = np.linalg.cholesky(P)
    except np.linalg.LinAlgError:          # 수치적으로 양정이 아니면 고유분해로
        w, V = np.linalg.eigh(P)
        L = V * np.sqrt(np.clip(w, 0, None))
    M = mu[live] @ L                        # (C, d)
    mn = (M * M).sum(axis=1)                # ||L^T mu_c||^2
    out = np.empty(len(feat))
    for i in range(0, len(feat), _block):
        Z = feat[i:i + _block] @ L
        d2 = (Z * Z).sum(axis=1)[:, None] - 2.0 * (Z @ M.T) + mn[None, :]
        out[i:i + _block] = d2.min(axis=1)
    return np.sqrt(np.clip(out, 0, None))


def knn(feat, feat_train, k):
    """L2 정규화 특징 상의 코사인 거리, k번째 이웃까지. 큰 값 = 미지.
    참조집합은 학습 파티션 전체(§2.8)."""
    A = feat / (np.linalg.norm(feat, axis=1, keepdims=True) + 1e-12)
    B = feat_train / (np.linalg.norm(feat_train, axis=1, keepdims=True) + 1e-12)
    out = np.empty(len(A))
    # 유사도 조각을 약 200 MB 로 잡는다. 전에는 2e6 원소라 참조집합이 272,248 일 때
    # 한 번에 7행씩 — GEMM 호출만 12,926번이고 BLAS 가 제 속도를 못 낸다.
    step = max(1, 50_000_000 // max(len(B), 1))
    for i in range(0, len(A), step):
        sim = A[i:i + step] @ B.T
        kk = min(k, sim.shape[1])
        part = np.partition(-sim, kk - 1, axis=1)[:, kk - 1]
        out[i:i + step] = 1.0 + part          # 1 - (k번째 최대 유사도)
    return out


def mc_dropout_entropy(prob_passes):
    """패스별 softmax 의 평균, 그 엔트로피. 큰 값 = 미지.
    prob_passes: (T, n, C)"""
    p = prob_passes.mean(axis=0)
    p = np.clip(p, 1e-12, 1.0)
    return -(p * np.log(p)).sum(axis=1)


def odin_note():
    """ODIN 은 입력 섭동이 필요해 모델 전방·역전파가 있어야 한다.
    여기서는 순수 함수로 분리할 수 없으므로 train 쪽에서 호출한다."""
    return ("odin 은 scores.py 가 아니라 학습/추론 루프에서 계산한다 "
            "(입력 기울기 필요). 상수는 constants() 가 공급한다.")
