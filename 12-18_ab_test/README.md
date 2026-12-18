# 12/18 작업: 신규 vs 기존 고객 이메일 A/B 테스트

**질문:** 이메일을 신규 고객과 기존 고객 중 누구에게 보내는 것이 구매 전환율을 더 많이 올리는가?

데이터: [`materials/Kevin_Hillstrom_...csv`](../materials) (고객 64,000명, 메일 발송 후 2주 추적). 이미 수집된 무작위 실험 데이터의 **사후 분석**입니다.

- A안: 이메일 발송 (Mens E-Mail + Womens E-Mail)
- B안: 미발송 (No E-Mail)
- 세그먼트: 신규 고객(`newbie=1`) / 기존 고객(`newbie=0`)

## 결론: 둘 다 효과 있음, 신규 고객이 더 커 보이지만 판단 보류

| | 미발송 | 발송 | 메일 효과 (A − B) | 95% 신뢰구간 |
|---|---|---|---|---|
| 신규 고객 | 0.37% | 1.01% | **+0.63%p** (1만 통당 약 63명) | +0.46 ~ +0.81 |
| 기존 고객 | 0.77% | 1.13% | **+0.36%p** (1만 통당 약 36명) | +0.14 ~ +0.58 |
| **효과 차이 (신규 − 기존)** | | | **+0.28%p** | **−0.01 ~ +0.56** (p = 0.054) |

- 사전 기준 "효과 차이의 95% 신뢰구간 하한 > 0"을 넘지 못해 **판단 보류**
- 표본은 충분했음: MDE 0.5%p에 필요한 표본 약 41,400명 < 실제 64,000명. 현재 표본으로 감지 가능한 차이는 0.40%p이고, 관측 차이 0.28%p는 그보다 작았음
- 권고: 예산이 충분하면 두 그룹 모두 발송, 한 그룹만 골라야 하면 신규 고객 우선(잠정). 확정하려면 사전 등록된 후속 실험 필요
- 한계: 구독취소·스팸신고 데이터 없음, A안에 메일 2종 혼합, 고객 ID가 없어 중복 행 6,562개 유지

## 파일

| 파일 | 내용 |
|---|---|
| [`preview.html`](preview.html) | 결과 보고서 (브라우저로 열기, 인쇄/PDF 저장 가능) |
| [`newbie_ab_analysis.py`](newbie_ab_analysis.py) | 분석 코드: 데이터 품질, 세그먼트별 효과·신뢰구간·p 값, 상호작용 검정, 필요 표본 수와 MDE 역산. 표준 라이브러리만 사용 |
| [`newbie_ab_plots.py`](newbie_ab_plots.py) | 그래프 코드 (matplotlib) |
| [`plots/`](plots) | 그래프 4장: 표본 수, 구매 전환율, 효과와 95% 신뢰구간·MDE 기준선, 방문율·1인당 구매금액 |

## 실행

```bash
# 저장소 최상위에서
python 12-18_ab_test/newbie_ab_analysis.py materials/Kevin_Hillstrom_MineThatData_E-MailAnalytics_DataMiningChallenge_2008.03.20.csv

pip install matplotlib
python 12-18_ab_test/newbie_ab_plots.py materials/Kevin_Hillstrom_MineThatData_E-MailAnalytics_DataMiningChallenge_2008.03.20.csv 12-18_ab_test/plots
```

> 세그먼트별 p 값은 코드에서는 합동(pooled) z-검정, `preview.html`의 상세 표에서는 Wald 검정 기준이라 자릿수가 다릅니다(예: 신규 1.8×10⁻⁹ vs 2.2×10⁻¹²). 효과 크기, 신뢰구간, 효과 차이 검정(p = 0.054)은 같습니다.
