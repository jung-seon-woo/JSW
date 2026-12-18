"""Hillstrom 이메일 A/B 테스트 분석 (표준 라이브러리만 사용)

실행: python hillstrom_ab/analyze.py
"""
import csv, sys
from math import sqrt
from pathlib import Path
from statistics import NormalDist

sys.stdout.reconfigure(encoding="utf-8")
CSV = Path(__file__).parent.parent / "materials" / "Kevin_Hillstrom_MineThatData_E-MailAnalytics_DataMiningChallenge_2008.03.20.csv"
Z = NormalDist().inv_cdf(0.975)
p_of = lambda z: 2 * (1 - NormalDist().cdf(abs(z)))

rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
cols = list(rows[0])
print(f"행 {len(rows):,} · 열 {len(cols)}")
print("결측(빈 칸):", sum(1 for r in rows for c in cols if r[c].strip() == ""))
print("완전 중복 행:", len(rows) - len({tuple(r.values()) for r in rows}))
for c in ("visit", "conversion"):
    print(f"{c} 값:", sorted({r[c] for r in rows}))
bad = [r for r in rows if r["conversion"] == "1" and r["visit"] == "0"]
print("구매했는데 방문 0:", len(bad), "· 구매 없는데 spend>0:", sum(1 for r in rows if r["conversion"] == "0" and float(r["spend"]) > 0))

G = ["No E-Mail", "Mens E-Mail", "Womens E-Mail"]
g = {k: [r for r in rows if r["segment"] == k] for k in G}

print("\n[1] 배정 확인 (1:1:1 기대)")
n = len(rows); exp = n / 3
chi = sum((len(g[k]) - exp) ** 2 / exp for k in G)
from math import exp as e
print({k: len(g[k]) for k in G}, f"chi2={chi:.2f}, df=2, p={e(-chi/2):.3f}")  # df=2 이면 p = exp(-chi/2)
print("사전 특성 비교 (무작위 배정이면 비슷해야 함)")
for k in G:
    v = g[k]; m = len(v)
    print(f"  {k:14} 최근구매월 {sum(int(r['recency']) for r in v)/m:.2f} · 과거구매액 ${sum(float(r['history']) for r in v)/m:.1f} · 신규 {sum(r['newbie']=='1' for r in v)/m:.1%}")

def prop(k, col):
    v = g[k]; return sum(r[col] == "1" for r in v), len(v)

def diff_prop(col, t, c="No E-Mail"):
    xt, nt = prop(t, col); xc, nc = prop(c, col)
    pt, pc = xt / nt, xc / nc; d = pt - pc
    se = sqrt(pt * (1 - pt) / nt + pc * (1 - pc) / nc)
    pp = (xt + xc) / (nt + nc); z = d / sqrt(pp * (1 - pp) * (1 / nt + 1 / nc))
    return pt, pc, d, d - Z * se, d + Z * se, p_of(z)

def diff_mean(t, c="No E-Mail"):
    a = [float(r["spend"]) for r in g[t]]; b = [float(r["spend"]) for r in g[c]]
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a) / (len(a) - 1); vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
    se = sqrt(va / len(a) + vb / len(b)); d = ma - mb
    return ma, mb, d, d - Z * se, d + Z * se, p_of(d / se)

for col, name in (("visit", "[2] 방문율"), ("conversion", "[3] 구매 전환율")):
    print(f"\n{name}")
    for t in G[1:]:
        pt, pc, d, lo, hi, p = diff_prop(col, t)
        print(f"  {t:14} {pt:.2%} vs 미발송 {pc:.2%} · 차이 {d*100:+.2f}%p [{lo*100:+.2f}, {hi*100:+.2f}] · 상대 {d/pc:+.0%} · p={p:.2g}")
print("\n[4] 1인당 구매액 (구매 안 한 사람은 $0)")
for t in G[1:]:
    ma, mb, d, lo, hi, p = diff_mean(t)
    print(f"  {t:14} ${ma:.3f} vs 미발송 ${mb:.3f} · 차이 ${d:+.3f} [{lo:+.3f}, {hi:+.3f}] · p={p:.2g}")
print("\n[5] 남성용 vs 여성용 직접 비교")
for col in ("visit", "conversion"):
    pt, pc, d, lo, hi, p = diff_prop(col, "Mens E-Mail", "Womens E-Mail")
    print(f"  {col:10} 남성용 {pt:.2%} vs 여성용 {pc:.2%} · 차이 {d*100:+.2f}%p [{lo*100:+.2f}, {hi*100:+.2f}] · p={p:.2g}")
ma, mb, d, lo, hi, p = diff_mean("Mens E-Mail", "Womens E-Mail")
print(f"  spend      ${ma:.3f} vs ${mb:.3f} · 차이 ${d:+.3f} [{lo:+.3f}, {hi:+.3f}] · p={p:.2g}")

print("\n[6] 구매자만의 평균 구매액 (구매자끼리 비교는 무작위 배정이 깨짐: 참고만)")
for k in G:
    s = [float(r["spend"]) for r in g[k] if r["conversion"] == "1"]
    print(f"  {k:14} 구매자 {len(s)}명 · 평균 ${sum(s)/len(s):.1f}")

print("\n[7] 하위 그룹: 과거에 남성/여성 상품을 산 고객별 방문율 차이 (탐색용)")
for t in G[1:]:
    for col_name, label in (("mens", "남성상품 구매이력"), ("womens", "여성상품 구매이력")):
        sub = lambda k: [r for r in g[k] if r[col_name] == "1"]
        a, b = sub(t), sub("No E-Mail")
        pa = sum(r["visit"] == "1" for r in a) / len(a); pb = sum(r["visit"] == "1" for r in b) / len(b)
        print(f"  {t:14} · {label}: {pa:.2%} vs {pb:.2%} ({(pa-pb)*100:+.2f}%p, n={len(a):,}/{len(b):,})")
