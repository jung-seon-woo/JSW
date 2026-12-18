"""
신규 고객 vs 기존 고객: 이메일 발송 효과(Uplift) 비교 A/B 분석
- 데이터: Kevin.csv (이미 수집된 실험 데이터의 사후 분석)
- A안: 이메일 발송 (Mens E-Mail + Womens E-Mail) / B안: 미발송 (No E-Mail)
- 세그먼트: 신규 고객(newbie=1) / 기존 고객(newbie=0)
- Python 기본 라이브러리만 사용 (pandas, scipy 설치 불필요)

실행 (저장소 최상위에서): python 12-18_ab_test/newbie_ab_analysis.py materials/Kevin_Hillstrom_MineThatData_E-MailAnalytics_DataMiningChallenge_2008.03.20.csv [결과 JSON 폴더]
"""
import csv
import json
import math
import os
import sys
from collections import Counter
from statistics import NormalDist, mean, variance

ALPHA = 0.05          # 유의수준 (양측)
POWER = 0.80          # 검정력
MDE_DID = 0.005       # MDE: 두 세그먼트 효과 차이 0.5%p
Z_A = NormalDist().inv_cdf(1 - ALPHA / 2)   # 1.96
Z_B = NormalDist().inv_cdf(POWER)           # 0.84


def p_two_sided(z):
    """z 통계량 → 양측 p-value"""
    return 2 * (1 - NormalDist().cdf(abs(z)))


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- 1~2. 데이터 품질
def data_quality(rows):
    cols = list(rows[0].keys())
    out = {"n_rows": len(rows), "n_cols": len(cols), "columns": []}
    out["duplicate_rows"] = len(rows) - len({tuple(r.values()) for r in rows})
    for c in cols:
        vals = [r[c] for r in rows]
        missing = sum(1 for v in vals if v.strip() == "" or v.strip().lower() in ("na", "nan", "null", "none"))
        try:
            nums = sorted(float(v) for v in vals)
            q1, q3 = nums[int(len(nums) * 0.25)], nums[int(len(nums) * 0.75)]
            iqr = q3 - q1
            outliers = sum(1 for v in nums if v < q1 - 1.5 * iqr or v > q3 + 1.5 * iqr)
            kind = "int" if all(v == int(v) for v in nums) else "float"
            out["columns"].append({"col": c, "type": kind, "missing": missing, "unique": len(set(vals)),
                                   "min": nums[0], "max": nums[-1], "iqr_outliers": outliers})
        except ValueError:
            out["columns"].append({"col": c, "type": "str", "missing": missing, "unique": len(set(vals)),
                                   "top": Counter(vals).most_common(3)})
    return out


# ---------------------------------------------------------------- 3. 4개 칸(세그먼트 × A/B)
def cells(rows):
    seg_name = {"1": "new", "0": "old"}
    out = {}
    for r in rows:
        seg = seg_name[r["newbie"]]
        arm = "B" if r["segment"] == "No E-Mail" else "A"
        out.setdefault((seg, arm), []).append(r)
    return out


def summarize(g):
    n = len(g)
    buyers = [float(r["spend"]) for r in g if r["conversion"] == "1"]
    return {
        "n": n,
        "buyers": len(buyers),
        "visits": sum(int(r["visit"]) for r in g),
        "conv": len(buyers) / n,
        "visit": sum(int(r["visit"]) for r in g) / n,
        "spend_mean": mean(float(r["spend"]) for r in g),
        "spend_var": variance([float(r["spend"]) for r in g]),
        "aov": mean(buyers) if buyers else None,
    }


# ---------------------------------------------------------------- 6. 비율 차이 검정
def prop_test(xa, na, xb, nb):
    """두 비율 차이(A−B): Wald 95% CI, 합동 z-검정 p-value"""
    pa, pb = xa / na, xb / nb
    diff = pa - pb
    se = math.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb)            # CI용 표준오차
    pp = (xa + xb) / (na + nb)
    se0 = math.sqrt(pp * (1 - pp) * (1 / na + 1 / nb))                 # 귀무가설(차이 0)하 표준오차
    return {"a": pa, "b": pb, "diff": diff, "lo": diff - Z_A * se, "hi": diff + Z_A * se,
            "rel": diff / pb, "z": diff / se0, "p": p_two_sided(diff / se0), "se": se}


def mean_test(ma, va, na, mb, vb, nb):
    """평균 차이(A−B): Welch 표준오차, 정규근사"""
    diff = ma - mb
    se = math.sqrt(va / na + vb / nb)
    return {"a": ma, "b": mb, "diff": diff, "lo": diff - Z_A * se, "hi": diff + Z_A * se,
            "rel": diff / mb, "z": diff / se, "p": p_two_sided(diff / se), "se": se}


# ---------------------------------------------------------------- 7~8. 상호작용(효과 차이) 검정
def interaction(e_new, e_old):
    """(신규 효과) − (기존 효과). 두 세그먼트는 독립이므로 분산을 더한다."""
    did = e_new["diff"] - e_old["diff"]
    se = math.sqrt(e_new["se"] ** 2 + e_old["se"] ** 2)
    return {"did": did, "lo": did - Z_A * se, "hi": did + Z_A * se, "z": did / se, "p": p_two_sided(did / se), "se": se}


def interaction_odds(c):
    """참고: 로지스틱 회귀(전환 ~ 발송 × 신규)의 상호작용 계수와 같은 값.
    포화 모형이라 4개 칸 수로 바로 계산된다: log(신규 OR) − log(기존 OR)."""
    def log_or(seg):
        xa, na = c[(seg, "A")]["buyers"], c[(seg, "A")]["n"]
        xb, nb = c[(seg, "B")]["buyers"], c[(seg, "B")]["n"]
        lor = math.log(xa / (na - xa)) - math.log(xb / (nb - xb))
        var = 1 / xa + 1 / (na - xa) + 1 / xb + 1 / (nb - xb)
        return lor, var
    ln, vn = log_or("new")
    lo_, vo = log_or("old")
    beta, se = ln - lo_, math.sqrt(vn + vo)
    return {"or_new": math.exp(ln), "or_old": math.exp(lo_), "ratio": math.exp(beta),
            "lo": math.exp(beta - Z_A * se), "hi": math.exp(beta + Z_A * se), "p": p_two_sided(beta / se)}


# ---------------------------------------------------------------- 3-3~3-5. 표본 수와 역산 MDE
def did_variance_unit(rates, shares):
    """전체 표본 N일 때 Var(효과 차이) = Σ p(1−p) / (N × 칸 비율). N=1 기준 값을 반환."""
    return sum(p * (1 - p) / s for p, s in zip(rates, shares))


def required_total(rates, shares, mde):
    return math.ceil((Z_A + Z_B) ** 2 * did_variance_unit(rates, shares) / mde ** 2)


def detectable_mde(rates, shares, n_total):
    return (Z_A + Z_B) * math.sqrt(did_variance_unit(rates, shares) / n_total)


def power_at(rates, shares, n_total, delta):
    se = math.sqrt(did_variance_unit(rates, shares) / n_total)
    return NormalDist().cdf(abs(delta) / se - Z_A)


def main(path, outdir=None):
    rows = load(path)
    q = data_quality(rows)
    g = cells(rows)
    c = {k: summarize(v) for k, v in g.items()}
    N = len(rows)
    order = [("new", "A"), ("new", "B"), ("old", "A"), ("old", "B")]
    shares = [c[k]["n"] / N for k in order]

    # 세그먼트별 효과
    eff = {}
    for seg in ("new", "old"):
        a, b = c[(seg, "A")], c[(seg, "B")]
        eff[(seg, "conversion")] = prop_test(a["buyers"], a["n"], b["buyers"], b["n"])
        eff[(seg, "visit")] = prop_test(a["visits"], a["n"], b["visits"], b["n"])
        eff[(seg, "spend")] = mean_test(a["spend_mean"], a["spend_var"], a["n"], b["spend_mean"], b["spend_var"], b["n"])
    inter = {m: interaction(eff[("new", m)], eff[("old", m)]) for m in ("conversion", "visit", "spend")}
    inter_or = interaction_odds(c)

    # 배정 비율 점검(SRM): 세그먼트 안에서 A:B = 2:1 기대
    srm = {}
    for seg in ("new", "old"):
        na, nb = c[(seg, "A")]["n"], c[(seg, "B")]["n"]
        ea, eb = (na + nb) * 2 / 3, (na + nb) / 3
        chi = (na - ea) ** 2 / ea + (nb - eb) ** 2 / eb
        srm[seg] = {"chi2": chi, "p": p_two_sided(math.sqrt(chi))}

    # 표본 수: 가정 1 = 관측 전환율을 그대로 넣은 값(사후 분석이라 가능), 가정 2 = H1 시나리오
    obs_rates = [c[k]["conv"] for k in order]
    b_new, b_old = c[("new", "B")]["conv"], c[("old", "B")]["conv"]
    old_eff = eff[("old", "conversion")]["diff"]
    h1_rates = [b_new + old_eff + MDE_DID, b_new, b_old + old_eff, b_old]
    equal = [0.25] * 4
    sizes = []
    obs_did = abs(inter["conversion"]["did"])
    for key, label, rates, sh, mde in [
        ("obs_actual", "가정 1: 관측 전환율, 실제 배정 비율(2:1)", obs_rates, shares, MDE_DID),
        ("h1_actual", "가정 2: 기존 효과 관측값 + 신규 효과는 0.5%p 더 큼, 실제 배정 비율", h1_rates, shares, MDE_DID),
        ("obs_equal", "참고: 관측 전환율, 4칸 균등 배정(1:1)", obs_rates, equal, MDE_DID),
        ("followup", "후속 실험: 관측된 효과 차이를 MDE로 둘 때, 실제 배정 비율", obs_rates, shares, obs_did),
    ]:
        n_req = required_total(rates, sh, mde)
        sizes.append({"scenario": key, "label": label, "mde": mde, "n_total": n_req,
                      "cells": [math.ceil(n_req * s) for s in sh],
                      "mde_at_actual": detectable_mde(rates, sh, N),
                      "power_obs_did": power_at(rates, sh, N, inter["conversion"]["did"]),
                      "power_mde": power_at(rates, sh, N, MDE_DID)})

    result = {"quality": q, "cells": {f"{s}_{a}": c[(s, a)] for s, a in order},
              "effects": {f"{s}_{m}": e for (s, m), e in eff.items()},
              "interaction": inter, "interaction_odds": inter_or, "srm": srm, "sample_size": sizes}

    # ---- 화면 출력
    pct = lambda v: f"{v * 100:.2f}%"
    pp = lambda v: f"{v * 100:+.2f}%p"
    print(f"행 {q['n_rows']:,} / 열 {q['n_cols']} / 완전 중복 행 {q['duplicate_rows']:,}")
    for col in q["columns"]:
        print("  ", col)
    print("\n[4개 칸]")
    for k in order:
        x = c[k]
        print(f"  {k}: n={x['n']:,} 구매={x['buyers']} 전환율={pct(x['conv'])} 방문율={pct(x['visit'])} "
              f"1인당매출=${x['spend_mean']:.3f} 구매자1인당=${x['aov']:.1f}")
    print("\n[SRM]", {k: (round(v['chi2'], 3), round(v['p'], 3)) for k, v in srm.items()})
    for m in ("conversion", "visit", "spend"):
        print(f"\n[{m}]")
        for seg in ("new", "old"):
            e = eff[(seg, m)]
            if m == "spend":
                print(f"  {seg}: A=${e['a']:.3f} B=${e['b']:.3f} 차이=${e['diff']:+.3f} CI[{e['lo']:+.3f},{e['hi']:+.3f}] 상대{e['rel'] * 100:+.0f}% p={e['p']:.2g}")
            else:
                print(f"  {seg}: A={pct(e['a'])} B={pct(e['b'])} 차이={pp(e['diff'])} CI[{pp(e['lo'])},{pp(e['hi'])}] 상대{e['rel'] * 100:+.0f}% p={e['p']:.2g}")
        i = inter[m]
        if m == "spend":
            print(f"  효과 차이(신규−기존)=${i['did']:+.3f} CI[{i['lo']:+.3f},{i['hi']:+.3f}] p={i['p']:.3f}")
        else:
            print(f"  효과 차이(신규−기존)={pp(i['did'])} CI[{pp(i['lo'])},{pp(i['hi'])}] p={i['p']:.3f}")
    print("\n[오즈비 척도 상호작용(참고)]", {k: round(v, 3) for k, v in inter_or.items()})
    print("\n[표본 수]")
    for s in sizes:
        print(f"  {s['label']}: 필요 전체 {s['n_total']:,}명, 칸별 {s['cells']}, 현재 표본 감지 가능 MDE {pp(s['mde_at_actual'])}, "
              f"관측 차이 검정력 {s['power_obs_did']:.0%}, MDE 0.5%p 검정력 {s['power_mde']:.0%}")

    if outdir:
        os.makedirs(outdir, exist_ok=True)
        with open(os.path.join(outdir, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1, default=str)
    return result


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")   # Windows 콘솔(cp949)에서 기호가 깨지지 않게
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
