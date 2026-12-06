# 사전확약 상수 — outlib

**확약일: 2026-12-06.** 이 파일의 모든 값은 기각 자료(out-of-library material)를
단 한 번도 채점하지 않은 상태에서 고정되었다. 42 fold 전체에 불변으로 적용하며,
결과를 본 뒤 수정하지 않는다. 수정이 필요해지면 수정 사실과 이유를 이 파일 아래에
덧붙이고, 본문에 사후 변경으로 보고한다 — 값을 조용히 갈아끼우지 않는다.

확약 근거: §2.9 보고 규칙. 아래 상수들은 관례적으로 탐지 대상 novelty의 예시에서
튜닝한다. 이 연구는 그 경로를 금지했으므로, 대신 사전에 선언하고 고정한다.

---

## 1. 작동점 — §2.6

| 항목 | 값 | 비고 |
|---|---|---|
| 목표 오지정률 (misassignment rate) | 1 %, 2 %, 5 % | 셋 모두 보고. 하나를 주값으로 삼지 않는다 |
| 정합 대상 | 오지정률 (식별률 아님) | 임계값 1개는 ROC 위 한 점. 두 좌표 독립 지정 불가 |
| 임계값 선택 규칙 | 목표를 **초과하지 않는** 가장 가까운 임계값 | 보수적 방향 |
| 해당 임계값이 없을 때 | 해당 fold는 `unmatched`로 보고 | 더 큰 오류율로 올려 맞추지 않는다 |
| 정합 추정 파티션 | fold 자신의 in-library 테스트 파티션 | 기각 자료 미사용 |

목표값 1/2/5 %는 **설계값**이며 특정 문헌에서 추출한 수치가 아니다. 종 수준 동정
결과를 임상적으로 조치할지 여부가 갈리는 오류율 범위를 괄호 치도록 선택했다.

## 2. 기각 점수 상수 — §2.8

주 점수(primary score): **maximum softmax probability (MSP)**. 사전확약.
헤드라인 주장(초록 · §3.3 · §4.1)은 모두 주 점수로만 진술한다.

| 점수 | 상수 | 값 |
|---|---|---|
| MSP (주) | — | 자유 상수 없음. 온도 1의 softmax 최대값 |
| Free energy | 온도 $T$ | 1 (logit 스케일 그대로) |
| 온도조정 입력섭동 (ODIN) | 온도 $T$ | 1000 |
| | 섭동 크기 $\varepsilon$ | 0.0014 (TIC 정규화 강도 스케일 단위) |
| Mahalanobis 거리 | 평균 | class-conditional (학습 파티션에서만 추정) |
| | 공분산 | 단일 공유 공분산, Ledoit–Wolf 수축 |
| | 특징 | penultimate 층 (폭 256) |
| Deep nearest neighbour | 이웃 수 $k$ | 50 |
| | 거리 | L2 정규화 특징 상의 코사인 거리 |
| | 참조 집합 | 학습 파티션 전체 |
| MC dropout | 패스 수 $T$ | 50 |
| | dropout 비율 | 0.3 (학습과 동일) |
| | 집계 | 패스별 softmax의 평균, 그 엔트로피 |

### 주의 — $k = 50$의 전제
$k$는 참조 집합 크기에 비해 작아야 한다. 가장 작은 적격 group의 학습 파티션이
$k$에 근접하면 이웃 거리가 집합 크기에 지배된다. fold별 학습 파티션 isolate 수를
측정한 뒤 $k = 50$이 어느 fold에서 전체의 1 %를 넘으면, **$k$를 바꾸지 않고**
그 fold를 2차 비교에서 제외하고 제외 사실을 보고한다. 상수를 데이터에 맞추면
사전확약이 아니다.

## 2b. 커버리지 기준 구간 — §2.9

보증이 성립할 때 달성 커버리지가 놓일 95 % 구간을 **분할 크기만으로** 미리 계산한다
(`n_cal`, `n_test`; 모델 불필요). 달성 수준이 **그 구간 밖일 때만** shortfall 로
부른다. alpha = 0.05 에서 올바르게 교정된 클래스가 명목 아래로 내려갈 확률은
0.38~0.47 이고, 바닥 n_cal = 19 에서 구간은 0.821~0.999 다.

## 2c. 기각 기준 구간 — §2.5 / §2.9

fold 기각율은 $n_g$ 이항이다. $n_g$ = 5 면 분해능 0.2 이고 참 기각율 0.9 에서
95 % 구간이 0.60~1.00 이다. 41 fold 중 11 개가 분해능 0.1 이상.
eq:beta 가 fold 균등 평균이므로 $\hat\beta$ 의 분할 기인 표준편차는
**fold 균등 0.0117 vs isolate 가중 0.0026** (4.5 배). 둘 다 보고한다.

## 2d. 실행 유효성 관문 — §2.9

**사전확약 2026-12-06.** 측정 전에 박는다. 측정 후에 쓰면 사후 제외 규칙이 된다.

**왜 필요한가 — 극한 사례.** 적합도 점수가 상수이면 유한표본 분위수가 그 상수와
같아져 모든 예측집합이 동일해지고, 커버리지는 1 로, $\hat\beta$ 는 0 으로
**구성상** 간다. 두 보장이 동시에 성립·실패하면서 모델에 대해 아무것도 말하지
않는 상태다. 이 극한은 코드 경로가 죽었을 때 실제로 나타난다.

**판정 대상:** fold별·점수별, **in-library 보정 분할**에서 계산한 점수값.

**퇴화 판정:** 서로 다른 값이 2개 미만이거나 $\max - \min \le 10^{-6}$.
이 기준은 **수치적 동일성**만 잡는다 — 죽은 코드 경로, 상수를 내보내는 점수.
약한 모델을 잡으려는 것이 아니다.

**조치**
- **주 점수(MSP)가 퇴화한 fold** -> 그 fold 를 `invalid` 로 표시한다. 집계
  커버리지·$\hat\beta$·threshold-free 요약에서 빼되, **조용히 빼지 않는다** —
  무효 fold 목록과 사유를 표로 보고한다.
- **보조 점수만 퇴화** -> 그 점수의 해당 fold 칸만 퇴화로 표시하고 fold 는 유효.

**관문과 별개로 반드시 보고하는 것:** fold별·점수별 보정 분할 점수의 산포
(서로 다른 값의 수, $\max-\min$). 산포가 작다는 것은 **결과**다. 그것으로
fold 를 빼지 않는다.

**이 관문으로 뺄 수 없는 것:** 커버리지가 낮다, 면적이 낮다, 기각율이 기대
구간 밖이다, 산포가 작다 — 성능이 나쁘다는 이유로는 어떤 fold 도 빼지 않는다.
판정은 수치적 동일성만 본다.

## 3. "동일한 계산 예산"의 정의 — §2.8

학습을 가리킨다. fold당 모델 1개가 여섯 점수 전부를 공급하므로 추가 적합은 없다.
**추론 비용은 동일하지 않다**: MC dropout은 전방 통과 50회, 나머지 다섯은 1회
(ODIN은 역전파 1회 추가). 패스 수를 결과와 함께 보고한다.

## 4. 한계 — 상수 선택의 민감도

관례적 선택 경로(기각 자료에서의 튜닝)를 닫았으므로, 2차 비교 다섯 점수의 성능은
위 상수에 의존한다. 이 의존성은 제거할 수 없고 §4.2에 한계로 선언한다. 주 점수는
자유 상수가 없으므로 이 한계의 영향을 받지 않는다 — 헤드라인 주장을 주 점수에
한정한 두 번째 이유다.

---

## 변경 기록

### 2026-12-06 — threshold-free 요약의 fold 포함 기준: 하한 폐기
**변경 전(초안에만 존재, 확약 전):** held-out isolate 20개 미만 fold는 요약에서 제외.
**변경 후:** 제외하지 않는다. fold별 면적을 held-out isolate 수와 함께 보고한다.

근거 — `results/fold_size_distribution.json` (2026-12-06 측정):
  42 fold 크기 min 5 / q1 11 / median 26 / q3 78 / max 8,479
  20 하한은 **16 fold(38 %)** 를 날린다. isolate로는 1.1 %만 잃지만, 그 논증은
  무효다 — Corynebacterium 한 fold가 전체 held-out isolate의 **61.5 %** 이므로
  isolate 가중 요약은 42 미지 family가 아니라 그 한 family를 기술한다.
  요약의 단위는 fold(비가중)이며, 작은 group의 면적은 **거칠지 편향되지 않는다**
  (5 isolate면 몇 개의 이산값만 취함). 제거는 오히려 §4.2 한계 2가 자백한
  풍부-표집 family 쪽 편향을 요약에 다시 주입한다.

기록 사유: 20이라는 값을 측정 없이 썼다. 기각 자료 채점 전이고 fold 크기는 설계
정보이므로 변경은 사전확약 위반이 아니다. 다만 조용히 갈지 않고 남긴다.

---


### 2026-12-06 — 실행 유효성 관문 추가 (§2d)
**사유:** 극한 사례(상수 점수 -> 커버리지 1 · $\hat\beta$ 0)는 코드 경로가 죽으면
실제로 발생한다. 측정 **전에** 판정 기준을 박아 둔다. 수치적 동일성만 보고
성능은 보지 않는다.

**같은 날 정정.** 이 항목을 처음 쓸 때 "RKI fold 8 에서 logit 기반 네 점수가
상수로 나왔다"고 적었다. **틀렸다.** 관문을 구현해 그 실행을 다시 돌려 보니
msp 는 서로 다른 값 417개, $\max-\min = 3.3\times10^{-4}$ 였다. 앞선 기술은
요약 출력의 **반올림**을 상수로 읽은 것이다. 실제로 퇴화 판정을 받은 것은
**ODIN 하나**($\max-\min = 3.1\times10^{-7}$, 서로 다른 값 100개) — 거의 학습되지
않은 망에서 입력 섭동 $\varepsilon = 0.0014$ 가 로짓을 사실상 바꾸지 못했다.
관문이 자기를 도입한 근거 문장을 반증했다. 근거를 극한 사례로 다시 쓰고,
산포는 관문이 아니라 보고 항목으로 돌렸다.

## 기계 판독 블록 (단일 출처)

위 표는 사람이 읽는 사본이다. **코드는 아래 블록만 읽는다** — 표를 정규식으로
긁다가 Free energy 의 `온도 $T$` 가 ODIN 의 것으로 잡혀 1000 이 1 이 되는 사고가
실제로 났다. check_all [10] 이 두 사본의 일치를 검사한다.

```json
{
 "committed": "2026-12-06",
 "primary_score": "msp",
 "secondary_scores": [
  "energy",
  "odin",
  "mahalanobis",
  "knn",
  "mcdropout"
 ],
 "target_misassignment_pct": [
  1,
  2,
  5
 ],
 "match_rule": "largest threshold whose realised in-library misassignment <= target; else unmatched",
 "constants": {
  "msp": {},
  "energy": {
   "T": 1
  },
  "odin": {
   "T": 1000,
   "eps": 0.0014,
   "eps_unit": "TIC-normalised intensity scale"
  },
  "mahalanobis": {
   "mean": "class_conditional",
   "covariance": "single_shared",
   "shrinkage": "ledoit_wolf",
   "features": "penultimate_256"
  },
  "knn": {
   "k": 50,
   "distance": "cosine_on_l2norm",
   "reference": "train_partition"
  },
  "mcdropout": {
   "passes": 50,
   "p": 0.3,
   "aggregate": "mean_softmax_entropy"
  }
 },
 "knn_guard": {
  "max_frac_of_train_isolates": 0.01,
  "action": "exclude that fold from the secondary comparison and report it; never change k"
 },
 "coverage_reference_band": {
  "why": "보증이 성립해도 달성 커버리지는 명목 아래로 자주 내려간다 (alpha=0.05 에서 확률 0.38~0.47). 기준 구간 없이 '부족'으로 보고하면 체계적 오독",
  "distribution": "cal 조건부 커버리지 ~ Beta(k, n_cal+1-k), k=ceil((n_cal+1)(1-alpha)); 시험 표본이 이항 잡음 추가",
  "level": 0.95,
  "computed_from": "분할 인덱스의 n_cal, n_test 만 — 모델 적합 전에 정해진다",
  "rule": "달성 수준이 이 구간 밖일 때만 shortfall 로 부른다. 구간은 모든 달성 수준과 함께 보고한다",
  "floor_example_alpha05": {
   "n_cal": 19,
   "band": [
    0.821,
    0.999
   ]
  }
 },
 "rejection_reference_band": {
  "why": "fold 기각율은 이항이고 n_g 가 5~8,476 로 치우쳐 있다. eq:beta 가 fold 균등 평균이므로 작은 fold 가 큰 fold 와 같은 가중을 받는다",
  "resolution_min_fold": 0.2,
  "folds_resolution_ge_0p1": 11,
  "band_n5_at_p09": [
   0.6,
   1.0
  ],
  "beta_sd_from_partition_p09": {
   "fold_equal": 0.0117,
   "isolate_weighted": 0.0026
  },
  "rule": "기각 실패와 '판정하기엔 너무 작은 fold' 를 구분한다. 두 집계를 모두 보고하고 기대 구간을 함께 낸다",
  "computed_from": "분할 인덱스의 n_g 만 — 모델 적합 전에 정해진다"
 },
 "run_validity": {
  "evaluated_on": "in_library_calibration_partition",
  "per": "fold_and_score",
  "degenerate_if": {
   "min_distinct_values": 2,
   "min_range": 1e-06
  },
  "primary_degenerate_action": "mark_fold_invalid_and_report_in_table",
  "secondary_degenerate_action": "mark_cell_degenerate_fold_stays_valid",
  "never_excludes_for": [
   "low_coverage",
   "low_auroc",
   "rejection_outside_band"
  ]
 }
}
```
