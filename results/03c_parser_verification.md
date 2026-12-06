# outlib · fid 파서 검증 (P3 요구사항) — 통과

재현: `code/bruker_fid.py`, `code/zip_probe.py` · 그림 `figure/fig_parser_check.png`

## 결과

| 항목 | 값 |
|---|---|
| 원격 아카이브 | Zenodo `10.5281/zenodo.14562231` / `zenodo db 230306.zip` |
| 총 크기 | 996,945,959 바이트 (951 MB), HTTP Range 206 지원 |
| 아카이브 구조 | ZIP64, 엔트리 143,187개 |
| `fid` 파일 | 11,055개 (= 공시 스펙트럼 수와 일치) |
| `acqu`/`acqus` | 22,110개 |
| 디렉토리 계층 | 속 / 종 / 균주 / Messung N / 스팟 / 1 / 1SLin / fid |
| 검증 스펙트럼 | Achromobacter xylosoxidans Ax 247 06, 스팟 0_E19 |
| acqu 파라미터 | ML1=2302011.46, ML2=192.84, ML3=-0.0136, TD=33000, DELAY=28000, DW=2.0, BYTORDA=0 |
| 디코딩 결과 | 33,000 포인트, m/z 1783.1-20376.2, 최대 피크 6746.3 Da |

선형모드 단백질 영역(2-20 kDa)에 정확히 들어오고, 2-12 kDa에 리보솜 단백질 피크가
밀집한 전형적 세균 지문 형태다. 육안 확인 완료.

## 설계에 미치는 영향 (중요)

**950 MB 전량 다운로드가 불필요하다.** 아카이브가 Range 요청을 지원하고 ZIP64 중앙
디렉토리를 먼저 받으면(26.6 MB) 143,187개 엔트리의 오프셋을 전부 얻는다. 이후 필요한
스펙트럼만 개별 Range로 꺼낸다.

- 중앙 디렉토리 1회 수신 후 임의 스펙트럼 접근 가능
- 속 홀드아웃 fold에 필요한 분류군만 선택적 수신
- 전처리 민감도(2.7)는 원시 `fid` 기준으로 수행 가능 → **P3 요구 충족**
- `.pkf`는 계획대로 상속 전처리 대조군으로만 사용

## 보정식

선형모드 비행시간을 m/z로 변환하는 식은 readBrukerFlexData 계열 구현을 따랐다.

$t_i = \mathrm{DELAY} + i \cdot \mathrm{DW}$, $A=\mathrm{ML3}$, $B=\sqrt{10^{12}/\mathrm{ML1}}$, $C=\mathrm{ML2}-t_i$

$A=0$이면 $m/z = (C/B)^2$, 아니면 $m/z = \left(\dfrac{-B+\sqrt{B^2-4AC}}{2A}\right)^2$

Methods 2.7에 이 식과 구현 출처를 명시한다.
