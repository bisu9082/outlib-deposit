# outlib · 수행건 ③-b 확장판 — 라이브러리 밖 분류군 계수 + 동의어·과 수준 감사

데이터: 통합 코퍼스 `10.5281/zenodo.22993441` (`spectra_metadata.parquet`, 587,693행)
재현: `code/step3b_main.py`, `code/synonym_audit.py`, `code/family_audit.py`, `code/repair_option.py`

## 1. 라벨 가용성

| 출처 | 스펙트럼 | 라벨 보유 |
|---|---|---|
| DRIAMS | 249,476 | 135,563 (54.3%) |
| MARISMa | 241,891 | 241,890 (100.0%) |
| MS-UMG | 72,437 | 72,364 (99.9%) |
| RKI | 11,055 | 11,055 (100.0%) |

DRIAMS 라벨 보유 135,563 스펙트럼 / 838종 / 248속.
RKI 11,055 / 232종 / 78속.

## 2. 1차 계수 (속 이름만 대조)

| 기준 | 라이브러리 밖 속 | 스펙트럼 |
|---|---|---|
| DRIAMS 단독 | 27 | 952 |
| DRIAMS+MARISMa+MS-UMG | 19 | 785 |

겉보기로는 게이트(속 15 · 스펙트럼 500)를 통과한다. **그러나 통과가 아니다.**

## 3. 동의어 감사 (NCBI Taxonomy)

라이브러리 밖 52종을 NCBI Taxonomy로 조회해 과거 학명을 확인한 결과,
**22종(42%)이 DRIAMS에 존재하는 속의 과거 이름을 갖고 있었다.**

대표 사례: Paraburkholderia 6종 → Burkholderia · Sutcliffiella cohnii → Bacillus ·
Lederbergia lenta → Bacillus · Evansella clarkii → Bacillus · Shigella flexneri → Escherichia ·
Ralstonia pickettii → Burkholderia · Weizmannia coagulans → Bacillus

감사에 위양성(Shigella dysenteriae의 역사적 Bacillus 표기)과 위음성(Heyndrickxia·Niallia·
Lysinibacillus는 Bacillus 분리군이나 동의어 조회로 잡히지 않음)이 섞여 있어
**계급을 올려 과 수준으로 재판정했다.**

## 4. 과 수준 재판정 — 결정적 결과

| 구분 | 속 | 스펙트럼 | 분리주 |
|---|---|---|---|
| **[A] 과까지 DRIAMS에 없음 (진짜 미지)** | **6** | **481** | **33** |
| [B] 속만 없고 과는 있음 (근연 누출 위험) | 21 | 471 | 59 |

[A]: Francisella(351) · Bartonella(84) · Paracoccus(18) · Ureibacillus(12) ·
Allofrancisella(12) · Roseomonas(4)

[B]의 정체: **Bacillaceae 13속 · Burkholderiaceae 3속 · Enterobacteriaceae 1속.**
2020년 전후 Bacillus·Burkholderia 재분류로 생긴 속들이다.
Bacillus 4,348 스펙트럼으로 학습하고 Heyndrickxia를 떼어내는 것은 미지 검정이 아니다.

### 게이트 판정

| 기준 | 속 | 스펙트럼 | 판정 |
|---|---|---|---|
| [A]만 | 6 | 481 | ⛔ **미달** (속 15 미달, 스펙트럼 500 미달) |
| [A]+[B] | 27 | 952 | 명목 통과, 그러나 [B]가 누출 |

**결정적 수치: [A]의 분리주가 33개다.** 코퍼스 규약상 분리주 단위 그룹화가 필수인데
(32,977 분리주가 복수 스펙트럼 보유, 최대 758), 기각 보증 (ii)의 추정 모집단이
분리주 33개, 속당 1~21개다. LOGO로 $\beta$의 fold 간 산포를 추정할 수 없다.

→ **SmartPause 조건 1 (핵심 수치 신뢰도 < 80%, n < 30 수준) 발동.**

## 5. 복구안 규모 (판단 자료)

RKI를 OOD 공급원으로 고정한 것이 제약의 원인이다. 코퍼스 전체로 넓히면:

전체 라벨 보유 473,140 스펙트럼 / 1,571종 / **407속** / 146과 / 416,776 분리주

**과-분리 LOGO fold** (떼어내면 그 과가 학습에서 완전히 사라지는 속):

| 분리주 하한 | fold 수 | 스펙트럼 | 분리주 |
|---|---|---|---|
| >= 3 | 50 | 15,861 | 14,257 |
| >= 5 | **42** | **15,818** | **14,230** |
| >= 10 | 32 | 15,652 | 14,166 |
| >= 20 | 26 | 15,557 | 14,093 |

상위 fold: Corynebacterium(8,827 분리주) · Campylobacter(2,570) · Pichia(863) ·
Gemella(337) · Aeromonas(252) · Parabacteroides(206) · Brevibacterium(176) · Listeria(74) ·
Legionella(32) · Helicobacter(79) 등

→ 게이트 대비 **속 2.8배, 분리주 28배.** 설계가 성립한다.

이 경우 정답층의 역할이 바뀐다. RKI는 OOD 공급원이 아니라 **라벨 신뢰도가 확인된
참조 컬렉션 사이트**로 남고, 개방집합 분할은 코퍼스 전체의 과-분리 holdout으로 구성한다.
§3 경계 규칙상 고위험 분류군 집계 보고 규칙은 그대로 유지된다.

## 6. 부수 확인

- RKI 라이선스 충돌 재확인: 통합 코퍼스는 RKI 구획을 `RKI_CC-BY-NC.zip`으로 분리하고
  비상업 조건을 적용한다. Zenodo RKI 레코드 메타데이터는 `cc-by-4.0`. **저자 문의 필요.**
- DRIAMS 라벨 보유율 54.3%는 기존에 몰랐던 제약이다. 운용층 n이 그만큼 줄어든다.
