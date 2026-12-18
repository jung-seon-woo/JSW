"""
신규 vs 기존 고객 이메일 효과 분석 그래프 (matplotlib)
- 숫자는 newbie_ab_analysis.py의 main()이 Kevin.csv에서 계산한 값을 그대로 사용한다.

실행 (저장소 최상위에서): python 12-18_ab_test/newbie_ab_plots.py materials/Kevin_Hillstrom_MineThatData_E-MailAnalytics_DataMiningChallenge_2008.03.20.csv 12-18_ab_test/plots
"""
import contextlib
import io
import os
import sys

import matplotlib
matplotlib.use("Agg")                       # 창을 띄우지 않고 파일로 저장
import matplotlib.pyplot as plt

from newbie_ab_analysis import MDE_DID, main as analyze

plt.rcParams["font.family"] = "Malgun Gothic"   # 한글 글꼴 (Windows 기본)
plt.rcParams["axes.unicode_minus"] = False      # 마이너스 기호 깨짐 방지
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False

COLOR_A, COLOR_B = "#2a6fdb", "#b0b7c3"         # A: 메일 발송, B: 미발송
SEGS = [("new", "신규 고객"), ("old", "기존 고객")]


def grouped_bars(ax, R, value, fmt, title, ylabel, required=None):
    """고객 유형(신규/기존) × A/B 묶음 막대. required가 있으면 필요 표본을 점선으로 표시."""
    width = 0.36
    for i, (seg, seg_label) in enumerate(SEGS):
        for j, (arm, color, label) in enumerate([("A", COLOR_A, "메일 발송 (A)"), ("B", COLOR_B, "미발송 (B)")]):
            cell = R["cells"][f"{seg}_{arm}"]
            x = i + (j - 0.5) * width
            v = value(cell)
            ax.bar(x, v, width * 0.92, color=color, label=label if i == 0 else None)
            ax.text(x, v, fmt(v), ha="center", va="bottom", fontsize=9)
            if required:
                r = required[f"{seg}_{arm}"]
                ax.hlines(r, x - width * 0.5, x + width * 0.5, colors="black", linestyles="--", linewidth=1.3,
                          label="필요 표본 (가정 1)" if (i, j) == (0, 0) else None)
    ax.set_xticks(range(len(SEGS)), [s[1] for s in SEGS])
    ax.set_title(title, loc="left", fontsize=12, pad=28)   # 제목과 그래프 사이에 범례 자리를 둔다
    ax.set_ylabel(ylabel)
    ax.margins(y=0.15)
    ax.legend(frameon=False, fontsize=9, ncol=3, loc="lower left", bbox_to_anchor=(0, 1.0))   # 범례는 그래프 바깥 위쪽


def plot_sample_sizes(R, path):
    s = next(x for x in R["sample_size"] if x["scenario"] == "obs_actual")
    required = dict(zip(["new_A", "new_B", "old_A", "old_B"], s["cells"]))
    fig, ax = plt.subplots(figsize=(7, 4.2))
    grouped_bars(ax, R, lambda c: c["n"], lambda v: f"{v:,}", "고객 유형별 표본 수 (실제 vs 필요)", "고객 수 (명)", required)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def plot_conversion(R, path):
    fig, ax = plt.subplots(figsize=(7, 4.2))
    grouped_bars(ax, R, lambda c: c["conv"] * 100, lambda v: f"{v:.2f}%", "메일 발송 여부에 따른 구매 전환율", "구매 전환율 (%)")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def plot_uplift_ci(R, path):
    """세그먼트별 메일 효과와 효과 차이의 95% 신뢰구간 + 0선 + MDE 기준선"""
    rows = [
        ("신규 고객 효과", R["effects"]["new_conversion"], "diff", COLOR_A),
        ("기존 고객 효과", R["effects"]["old_conversion"], "diff", COLOR_A),
        ("효과 차이 (신규 - 기존)", R["interaction"]["conversion"], "did", "#d9822b"),
    ]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for y, (label, e, key, color) in enumerate(reversed(rows)):
        d, lo, hi = e[key] * 100, e["lo"] * 100, e["hi"] * 100
        ax.errorbar(d, y, xerr=[[d - lo], [hi - d]], fmt="o", color=color, capsize=5, linewidth=2.2, markersize=7)
        ax.text(hi + 0.03, y, f"{d:+.2f}%p  [{lo:+.2f}, {hi:+.2f}]", va="center", fontsize=9)
    ax.axvline(0, color="black", linewidth=1)
    ax.axvline(MDE_DID * 100, color="#c0392b", linestyle="--", linewidth=1.3)
    ax.text(MDE_DID * 100, len(rows) - 0.45, f" MDE +{MDE_DID * 100:.1f}%p\n (효과 차이 기준)", color="#c0392b", fontsize=9, va="bottom")
    ax.set_yticks(range(len(rows)), [r[0] for r in reversed(rows)])
    ax.set_xlabel("구매 전환율 증가 (%p), 가로선 = 95% 신뢰구간")
    ax.set_xlim(-0.2, 1.25)
    ax.set_ylim(-0.6, len(rows) - 0.1)
    ax.set_title("고객 유형별 이메일 효과와 효과 차이", loc="left", fontsize=12, pad=24)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def plot_secondary(R, path):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    grouped_bars(axes[0], R, lambda c: c["visit"] * 100, lambda v: f"{v:.2f}%", "사이트 방문율", "방문율 (%)")
    grouped_bars(axes[1], R, lambda c: c["spend_mean"], lambda v: f"${v:.2f}", "고객 1인당 평균 구매금액", "구매금액 ($)")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def run(csv_path, outdir="plots"):
    os.makedirs(outdir, exist_ok=True)
    with contextlib.redirect_stdout(io.StringIO()):   # 분석 결과 출력은 생략
        R = analyze(csv_path)
    files = {
        "1_sample_sizes.png": plot_sample_sizes,
        "2_conversion.png": plot_conversion,
        "3_uplift_ci_mde.png": plot_uplift_ci,
        "4_visit_spend.png": plot_secondary,
    }
    for name, fn in files.items():
        fn(R, os.path.join(outdir, name))
        print("저장:", os.path.join(outdir, name))


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "plots")
