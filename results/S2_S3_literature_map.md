# outlib · Step 1 [S2]+[S3] 섹션별 문헌 수집과 매핑

파이프라인 v7.5 · AutoSurvey2 [S2] 섹션별 독립 retrieval → [S3] 섹션 매핑
작성 2026-12-05 · 4축 수집 완료

⚠️ **DOI 검증 미실시.** 절대 규칙 1·2에 따라 본문 인용 전 전건 CrossRef 리졸브 필요.
아래 `DOI?` 열이 그 작업 목록이다.

---

## A. Introduction 축 — 배경·동기·Gap

**확정 Gap 문장 (패널 합의):**
> 기존 문헌은 **기권률(no ID)**을 보고하고, 기존 방법론은 **라벨공간 안의 기각**을 보증한다.
> 둘 다 **라이브러리 밖 생물에 대한 자신 있는 오동정**을 다루지 않는다.

| 문헌 | DOI? | 인용 역할 | 핵심 수치 |
|---|---|---|---|
| Marseille 임상검사실 6년 집계 (EID 2018) | 미검증 | **배경·규모** | 351,937건 중 8.1% 미동정·오동정, 연간 17.7%(2012)→3.6%(2018) |
| 대만 NTM 감시 (2026) | 미검증 | **핵심 동기** | 미동정 14.5%→4.5~4.8% 정체, WGS 61건 중 **55건(90.2%) 기지 종 배정 불가** |
| 혐기성 균혈증 MALDI 한계 (Microbiol Spectr) | `10.1128/spectrum.01014-25` | 라이브러리 누락 | 종 수준 59%, 속 수준 8.2% |
| MALDI-TOF 임상 리뷰 (CMR 2013) | `10.1128/cmr.00072-12` | DB 불완전성 | 저정확도 설명으로 DB 불완전성·배양조건 제시 |
| 임상진단 응용 리뷰 (FEMS Rev) | 미검증 | 오동정 원인 | 비리단스 연쇄구균 오동정 원인이 불완전 참조 라이브러리 |

**주의 (P1 지적, 반드시 반영):** 위 수치는 전부 **기권률**이다. 자신 있는 오동정률이 아니다.
Introduction은 둘을 분리 서술하고, 후자가 측정된 적 없음을 공백으로 세운다.
섞어 쓰면 "이미 4.5%로 관리된다"는 반론에 무너진다.

---

## B. Methods 축 — 기법 비교

| 문헌 | DOI? | 인용 역할 | 우리와의 차이 |
|---|---|---|---|
| Multi-class Classification with Reject Option and Performance Guarantees (PMLR v230) | 미검증 | **직접 선행** | 주어진 기각률에서 정확도·재현율 보증. **라벨공간 안** |
| Classification with reject option: distribution-free guarantees via CP | 미검증 | 직접 선행 | 이진 분류 기각, CP 기반 |
| Selective Conformal Risk Control (arXiv 2512.12844) | arXiv | 선행 | 선택적 분류 + conformal 통합 |
| MALDI-TOF 내성예측 conformal (Springer) | `10.1007/978-3-031-90252-9_5` | **모달리티 선행** | 같은 데이터, **내성예측 과업** |
| 지식그래프 conformal 확장 (SAGE 2026) | `10.1177/15578666251396558` | 모달리티 선행 | 약제별→전체 약제 커버리지 확장 |

**신규성 경계 문장 (P2 요구, 2.5·Introduction에 명시):**
> 선행 기각 옵션 연구는 참값이 라벨집합 $\mathcal{L}$ 안에 있다고 전제하고 기각률을 조절한다.
> 본 연구는 **참값이 $\mathcal{L}$ 밖인 경우**를 다루며, 그때 주변 커버리지가 정의되지 않는다는 점에서 출발한다.

---

## C. Results 축 — 벤치마크·비교 대상

| 문헌 | DOI? | 인용 역할 |
|---|---|---|
| CSBJ 2021 MALDI-TOF ML 대규모 벤치마킹 | `10.1016/j.csbj.2021.11.004` | **1차 비교 대상.** AUROC 0.9997의 조건부 성격을 해부 |
| Taxonova (PLOS Comput Biol 2026) | `10.1371/journal.pcbi.1014912` | 계통 abstention 선례 |
| DNA 바코드 OOD 성능·한계 (Ecol Evol 2026) | `10.1002/ece3.73112` | 동정 정확도와 기각 정확도의 분리 |
| RDP 신규성 예측 (PLOS ONE 2012) | `10.1371/journal.pone.0032491` | 선구 연구 |
| Biotyper 해석기준 NTM (JCM) | `10.1128/jcm.01103-20` | **운용 임계 기준값 (범위 대조)** |
| MALDI-TOF 임계 최적화 (JCM 2012) | `10.1128/jcm.00626-12` | 운용 임계 기준값 |
| Biotyper vs MicroIDSys 비교 | 미검증 | major/minor error 정의와 비율 |

---

## D. Discussion 축 — 한계·향후·평가설계 비판

| 문헌 | DOI? | 인용 역할 | 왜 중요한가 |
|---|---|---|---|
| Open-Set Recognition: a Good Closed-Set Classifier is All You Need? | arXiv 2110.06207 | **분할 난이도 논거** | 개방집합 클래스의 의미를 고려한 **어려운 분할이 OSR 성능을 크게 떨어뜨린다**. 속 홀드아웃 정당화 |
| Operational Open-Set Recognition and PostMax Refinement (ECCV 2024) | 미검증 | **평가지표 비판** | 기존 OSR 지표가 현실적 평가를 주지 못한다는 지적, 네 조건이 기존 지표 전부를 배제 |
| 개방집합 평가 프로토콜 비판 (WACV 2023, arXiv 2210.06789) | arXiv | 평가설계 비판 | 프로토콜이 제각각이라 비교 불가, 지표가 실사용을 반영 못함, known·negative·unknown 구분 부재 |
| Beyond AUROC & co. (arXiv 2306.14658) | arXiv | **운용점 보고 논거** | 배포에는 단일 임계 선택이 필요한데 threshold-free 지표가 그것을 우회한다. 고정임계 지표 병기 권고 |
| DataSAIL (2025) | 미검증 | 누출 차단 방법론 | 생물 데이터 OOD 평가용 누출 저감 분할 |
| SpanSeq (arXiv 2402.14482) | arXiv | 누출 차단 | 서열 유사도 기반 분할 |
| 단백질 상호작용 벤치마크 누출 (arXiv 2404.10457) | arXiv | **누출 경고** | 엄격한 서열유사도 임계조차 누출을 막지 못해 과대낙관 지표가 나온다 |

**Discussion 4.2 권고의 뼈대가 여기서 나온다:**
1. 정답층 분리 (라벨 순환성 차단)
2. 계통 기준 홀드아웃 (무작위·유사도 분할 불충분)
3. AUROC 단독 보고 금지, **고정 운용점 지표 병기**

---

## E. 자기인용 배치 (절대 규칙 2 적용)

| 코드 | 상태 | 배치 섹션 |
|---|---|---|
| J46 (JHM 516:143199) | 게재 ✅ | Intro(개방집합·OOD 경보 선행), Methods 2.4 |
| J31 (Molecules 31(11):1884) | 게재 ✅ | Methods 2.7(드리프트 평가), Results 3.4, Discussion 4.1 |
| J28 (JHM 501:140703) | 게재 ✅ | Methods 2.3(센서어레이 분류 파이프라인) |
| radmap (JER) | **게재확정 ✅** | Methods 2.2(공간블록 CV 교훈), Discussion 4.2 |
| ticpool | 리젝·미게재 ❌ | **인용 금지.** 기계만 이식 |
| predictnov | 심사중 ❌ | **인용 금지** |
| gnnreadout | 심사중 ❌ | **인용 금지** |
| firenose2 | 심사중 ❌ | **인용 금지** |

---

## F. 현황과 남은 작업

- 수집 후보: **약 35건**. 목표 60건 이상 → **25건 이상 부족**
- 부족 영역: 임상 MALDI 운용 사례(Intro·Results), conformal 이론(Methods), 사이트 전이(Results 3.4)
- **DOI 검증 전건 미실시** — 본문 작성 전 필수
- `[S4] publication-ready 문헌 목록 + 인용 초안`은 DOI 검증 후
