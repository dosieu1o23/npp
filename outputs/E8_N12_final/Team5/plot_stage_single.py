"""논문용 그림: 개발 단계별 시험셋 점수 (단일 축, 시험셋별 색).

출력: stage_scores_single.png (600 dpi), stage_scores_single.pdf (벡터)
"""
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator

plt.rcParams.update({
    "font.family": "Malgun Gothic",
    "axes.unicode_minus": False,
    "font.size": 8,
    "pdf.fonttype": 42,
})

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SHADE = "#000000"  # 학습 데이터 추가 단계 음영 (alpha로 옅게)

# (모델명, 변경 내용, 학습 데이터 추가 여부)
stages = [
    ("baseline", "v2 데이터", True),
    ("A2", "+v3·v4\n데이터", True),
    ("C2", "+v5 데이터\n입력 변수 +2", True),
    ("D_rule", "POSRV\n조기 확정 규칙", False),
    ("D_gate", "무잡음 구간\n조기 확정", False),
    ("E5", "스케일 증강", False),
    ("E8", "+ic1 데이터\n확정 시간 12 s", True),
    ("G2", "입력 변수 +4", False),
    ("E15", "+v7 데이터", True),
    ("E15_P2", "POSRV\n확정 시간 2 s", False),
]
# (범례 이름, 점수, 만점, 색, 마커) — 색은 기본 범주 팔레트 순서(1~5)
series = [
    ("v7 봉인 시험셋",   [-19.8, -23.7, 0.7, 0.7, 1.1, 6.0, 40.4, 19.4, 79.1, 79.1], 105, "#257de0", "o"),
    ("v6 시험셋",        [163.5, 147.9, 232.0, 259.7, 265.4, 267.9, 294.0, 294.2, 314.9, 340.0], 375, "#f47230", "s"),
    ("ic1 시험셋",       [62.1, -50.0, 133.1, 135.1, 137.7, 139.0, 139.9, 140.6, 140.2, 140.3], 150, "#00b894", "^"),
    ("late 시험셋",      [-13.5, -7.0, 104.9, 106.9, 116.8, 129.9, 133.3, 135.6, 140.6, 140.7], 150, "#f2a600", "D"),
    ("기존 시험셋",      [130.3, 130.8, 136.0, 138.0, 140.6, 141.1, 142.6, 142.7, 142.6, 142.8], 150, "#ee7fac", "v"),
]

n = len(stages)
x = list(range(n))
fig, ax = plt.subplots(figsize=(7.0, 3.6))

for i, (_, _, is_data) in enumerate(stages):
    if is_data and i > 0:
        ax.axvspan(i - 0.44, i + 0.44, color=SHADE, alpha=0.045, lw=0, zorder=0)

for yv in (-25, 25, 50, 75, 100):
    ax.axhline(yv, color=GRID, lw=0.5, zorder=1)
ax.axhline(0, color="#9e9e9e", lw=0.7, zorder=1)

for name, vals, full, color, mk in series:
    pct = [v / full * 100 for v in vals]
    hot = name.startswith("v7")
    ax.plot(x, pct, color=color, lw=2.0 if hot else 1.4, zorder=4 if hot else 3,
            solid_capstyle="round", marker=mk, ms=4.6 if hot else 4, mfc=color, mec="white",
            mew=0.7, label=f"{name} (만점 {full})")

ax.set_xlim(-0.5, n - 0.5)
ax.set_ylim(-40, 105)
ax.yaxis.set_major_locator(FixedLocator([-25, 0, 25, 50, 75, 100]))
ax.set_ylabel("만점 대비 점수 (%)", fontsize=8, color=INK)
ax.tick_params(axis="y", labelsize=7, colors=INK2, length=0, pad=3)
ax.tick_params(axis="x", length=0)
for s in ax.spines.values():
    s.set_visible(False)

ax.set_xticks(x)
ax.set_xticklabels([m for m, _, _ in stages], fontsize=7.5, color=INK)
ax.get_xticklabels()[-1].set_fontweight("bold")
for i, (_, change, is_data) in enumerate(stages):
    ax.annotate(change, (i, 0), xycoords=("data", "axes fraction"), xytext=(0, -17),
                textcoords="offset points", ha="center", va="top", fontsize=6.3,
                color=INK if is_data else INK2, fontweight="bold" if is_data else "normal",
                linespacing=1.15)

ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=5, frameon=False,
          fontsize=7, handlelength=1.8, handletextpad=0.4, columnspacing=1.2)

fig.subplots_adjust(left=0.09, right=0.97, top=0.90, bottom=0.22)
fig.savefig("stage_scores_single.png", dpi=600, bbox_inches="tight", facecolor="white")
fig.savefig("stage_scores_single.pdf", bbox_inches="tight")
print("saved")
