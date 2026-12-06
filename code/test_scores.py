"""scores.py 방향 검사 (§2.8).

**모델 거동이 아니라 수식의 방향만** 검사한다. 합성 far-OOD 군집으로
AUROC 을 재면 logit 기반 점수가 '역방향' 으로 보이는데, 그건 버그가 아니라
신경망이 멀리 떨어진 입력에 과확신한다는 이 논문의 전제 그 자체다.
따라서 기대값은 구성상 명백한 쌍으로만 세운다.
"""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import scores as S

b = S.constants(); cs = b["constants"]
fails = []
def want(name, hi, lo, why):
    if not (hi > lo):
        fails.append(f"{name}: {why} — {hi:.4f} > {lo:.4f} 이어야 한다")
    print(f"  {name:28s} {'OK' if hi > lo else 'FAIL'}   불확실 {hi:.4f} vs 확신 {lo:.4f}")

C = 10
unif = np.zeros((1, C))                       # 최대 불확실
peak = np.zeros((1, C)); peak[0, 0] = 20.0    # 거의 one-hot
want("msp(균일) > msp(첨예)", S.msp(unif)[0], S.msp(peak)[0],
     "균일 logit 은 최대 불확실")

small = np.full((1, C), 0.01)                 # logsumexp 작다
large = np.full((1, C), 10.0)
want("energy(작은 logit) > (큰)", S.energy(small, cs["energy"]["T"])[0],
     S.energy(large, cs["energy"]["T"])[0], "자유 에너지는 -logsumexp")

P = np.ones((1, 1, C)) / C                    # 균일 평균 확률
Q = np.zeros((1, 1, C)); Q[0, 0, 0] = 1.0
want("mcdropout(균일) > (첨예)", S.mc_dropout_entropy(P)[0],
     S.mc_dropout_entropy(Q)[0], "평균 softmax 의 엔트로피")

rng = np.random.default_rng(0)
D, N = 32, 400
y = rng.integers(0, 4, N)
mu = rng.normal(0, 4, (4, D))
ftr = mu[y] + rng.normal(0, 1, (N, D))
mdl = S.fit_mahalanobis(ftr, y, 4)
near = mu[0][None, :]
far = (mu[0] + 50)[None, :]
want("maha(먼 점) > (중심)", S.mahalanobis(far, mdl)[0], S.mahalanobis(near, mdl)[0],
     "가장 가까운 중심까지의 거리")
k = cs["knn"]["k"]
want("knn(먼 점) > (중심)", S.knn(far, ftr, k)[0], S.knn(near, ftr, k)[0],
     "k번째 이웃까지의 코사인 거리")

print(f"\n수축계수 beta = {mdl['shrinkage']:.4f} (0=표본공분산, 1=등방)")
print(f"주 점수 = {b['primary_score']} | 2차 = {', '.join(b['secondary_scores'])}")
print("odin 은 입력 기울기가 필요하므로 학습/추론 루프에서 계산한다")
if fails:
    print("\n실패:"); [print("  -", x) for x in fails]
sys.exit(1 if fails else 0)
