# outlib · 타깃 저널 사전조사 (APC 하드 게이트 실측)

⚠️ Step 2 정식 진입은 아니다. GATE 1 미통과 + SmartPause 미해소 상태의 **사전 조사**다.
`journal_profile.json`·`editor_board.json`(E1/E2/E3) 생성은 SmartPause 해소 후 Step 2에서.

조사일 2026-12-05 · 기준: 저자가 내는 돈이 0원인 경로가 존재하는가 + SCIE 등재

## 탈락 (저자 부담 발생)

| 저널 | 사유 |
|---|---|
| **Journal of Clinical Microbiology** (ASM) | S2O로 **APC는 $0**이나 **페이지 charge가 남는다**: 2026년 구독기관 회원 $125/쪽 ~ 비구독 비회원 $221/쪽. 12쪽이면 $1,500~2,650. **게재료이므로 Ku 규칙상 제외** |
| Briefings in Bioinformatics (OUP) | 2024년 Vol.25부터 **완전 OA 전환**. OA charge 필수 |
| Bioinformatics (OUP) | 완전 OA 전환. 표준 APC 약 USD 4,376 |
| Microbiology Spectrum / mBio / mSphere / mSystems (ASM) | Gold OA. APC $2,775~4,500 |

**JCM 탈락이 이번 조사의 핵심 발견이다.** 주제 적합도로는 1순위였으나 자체 규칙에서 걸린다.

## 통과 (구독 경로 무료)

| 저널 | 출판사 | 구독 경로 | 비고 |
|---|---|---|---|
| **Analytica Chimica Acta** | Elsevier | 무료 (OA 선택 시 $4,480~4,620) | 스코프에 chemometrics 명시. 단 "application oriented 제출은 지양" 문구 있음 |
| **Clinical Microbiology and Infection** | Elsevier (ESCMID) | 무료 (OA $4,160) | IF 8.5~10.9. 임상미생물 정면 |
| **Talanta** | Elsevier | 무료 (OA $4,560) | 분석법 일반, 보수적 선택 |
| **Eur J Clin Microbiol Infect Dis** | Springer | 무료 (hybrid 구독 모델 명시) | 임상 대안 |
| Chemometrics and Intelligent Lab Systems | Elsevier | 무료 | **qsar2·predictnov이 이미 체류 중 — 포화** |

## 권고 순위 (복구안 [A] 채택 전제)

**1순위 — Analytica Chimica Acta**
복구안 이후 이 논문의 중핵은 **라이브러리 기반 동정의 평가 타당성과 운용점 보고**다.
chemometrics가 스코프에 명시돼 있고 질량스펙트럼 동정은 ACA의 본령이다. Ku의 주 영역이기도 하다.
⚠️ 리스크: "특정 응용에 치우친 제출은 지양" 문구. **일반 원리로 서술해야 한다** —
"MALDI-TOF 세균 동정에서"가 아니라 "참조 라이브러리 기반 동정 일반에서"로 쓰고
미생물은 사례로 둔다.

**2순위 — Clinical Microbiology and Infection**
바이오 확장 효과가 가장 크고 RQ3(운용 임계)이 정면으로 걸린다.
⚠️ 리스크: conformal·LOGO 비중이 커서 임상지 스코프를 벗어날 수 있다. **데스크 리젝 위험 상위.**

**3순위 — Talanta** · 안전망. ACA 리젝 시 즉시 이동 가능하고 형식 호환.
**4순위 — EJCMID** · 임상 경로 안전망.

## 순위가 바뀌는 조건

- SmartPause가 **[B](RKI 고정 + 정답층 증축)**로 결론나면 → 참조 컬렉션·고위험 분류군 서사가 살아나
  임상·생물방어 쪽 가중치가 올라간다. CMI를 1순위로 재검토
- 복구안 [A]에서 **운용점(RQ3) 결과가 임상적으로 강하게 나오면** → CMI 1순위 재검토
- ACA가 "응용 치우침"으로 데스크 리젝하면 → Talanta로 즉시 이동 (재포맷 최소)

## 다음 단계 (SmartPause 해소 후)

1. 타깃 확정 → `pipeline_state.json`의 `target_journal`·`target_issn` 기입
2. 해당 저널 최근 게재물 분석 → `journal_profile.json` ([JP])
3. `editor_board.json` E1/E2/E3 생성 (전문가 패널 `expert_panel.json`과 별개로 공존)

---

## 부록. ACA가 계산 전용 논문을 내는가 — 실측 (2026-12-05, Ku 질의)

**결론: 낸다. 평가방법론 논문을 직접 낸다.**

| 근거 | 성격 |
|---|---|
| *The importance of choosing a proper validation strategy in predictive models. Part 2: Recipes for (avoiding) overfitting - A tutorial*, ACA **1384**, 344838 (2026) | **결정적 선례.** 검증 전략·과적합 회피 튜토리얼. Part 2가 있다는 건 편집진이 이 장르를 연재로 받고 있다는 뜻 |
| *A comparative analysis of deep learning and chemometric approaches for spectral data modeling*, ACA **1347**, 343766 (2025) | PLS·iPLS·LASSO·CNN 51개 모델 비교. 전처리×모델 조합의 비판적 비교가 그 자체로 기여 |
| *Human-in-the-loop AI in analytical chemistry*, ACA **1429**, 346333 (2027) | "No new data were generated or analysed" 명시 |
| CAC2022 chemometrics 특집호 (편집: Marini, Tauler, Ruckebusch, Buydens) | chemometrics 상설 통로 존재. Buydens는 ACA 공동 EIC |

**남는 리스크와 관리**
- ACA의 계산 논문 다수는 저자·협력자가 **직접 측정한 분광 데이터**에 붙어 있다.
  공개 데이터 재분석 전용은 상대적으로 드물다.
- → 관리법: 공개 데이터 재분석임을 숨기지 말고 **그것이 설계의 필요조건**임을 명시한다.
  라벨 순환성을 깨려면 독립 출처의 정답층이 필요하고, 그건 단일 실험실 데이터로는 불가능하다.
  즉 "공개 데이터를 썼다"가 아니라 "이 질문은 다기관 공개 코퍼스에서만 답할 수 있다"로 쓴다.
- → 위 검증전략 튜토리얼을 Introduction에서 인용해 **장르 선례를 스스로 제시**한다.

**판정 유지: ACA 1순위.** 근거가 스코프 문구에서 게재 실적으로 바뀌었다.
