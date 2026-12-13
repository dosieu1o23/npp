"""논문용 그림: 단계별 모델 점수 (데이터셋별 패널, 만점 대비 %).

출력: stage_scores_panels.png (600 dpi), stage_scores_panels.pdf (벡터)
그림 제목은 넣지 않음 (보고서 캡션에서 설명).
"""
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator

plt.rcParams.update({
    "font.family": "Malgun Gothic",
    "axes.unicode_minus": False,
    "font.size": 8,
    "pdf.fonttype": 42,
})

INK, INK2, GRID = "#191919", "#666666", "#e3e3e3"
LINE = "#4a4a4a"          # 일반 데이터셋
ACCENT = "#ec4647"        # v7 T (봉인)
DATA = "#257de0"          # 학습 데이터 추가 단계

# (x축 모델명, 바뀐 점, 데이터 추가 여부)
stages = [
    ("baseline", "v2 데이터", True),
    ("A2", "+v3·v4", True),
    ("C2", "+v5 late\n+변수 2개", True),
    ("D_rule", "POSRV\n빠른 확정", False),
    ("D_gate", "깨끗하면\n빠른 확정", False),
    ("E5", "배율 증강", False),
    ("E8", "+ic1\n확정 12초", True),
    ("G2", "+변수 4개", False),
    ("E15", "+v7", True),
    ("E15_P2", "POSRV 2초", False),
]
scores = [  # (패널 이름, 점수, 만점, 강조)
    ("원래 test", [130.3, 130.8, 136.0, 138.0, 140.6, 141.1, 142.6, 142.7, 142.6, 142.8], 150, False),
    ("late",      [-13.5, -7.0, 104.9, 106.9, 116.8, 129.9, 133.3, 135.6, 140.6, 140.7], 150, False),
    ("ic1 test",  [62.1, -50.0, 133.1, 135.1, 137.7, 139.0, 139.9, 140.6, 140.2, 140.3], 150, False),
    ("v6",        [163.5, 147.9, 232.0, 259.7, 265.4, 267.9, 294.0, 294.2, 314.9, 340.0], 375, False),
    ("v7 T (봉인)", [-19.8, -23.7, 0.7, 0.7, 1.1, 6.0, 40.4, 19.4, 79.1, 79.1], 105, True),
]

n = len(stages)
x = list(range(n))
fig, axes = plt.subplots(len(scores), 1, figsize=(7.0, 5.6), sharex=True,
                         gridspec_kw={"hspace": 0.18})

for ax, (name, vals, full, hot) in zip(axes, scores):
    pct = [v / full * 100 for v in vals]
    color = ACCENT if hot else LINE

    # 학습 데이터를 추가한 단계: 옅은 세로 띠
    for i, (_, _, is_data) in enumerate(stages):
        if is_data and i > 0:
            ax.axvspan(i - 0.44, i + 0.44, color=DATA, alpha=0.07, lw=0, zorder=0)

    for yv in (0, 50, 100):
        ax.axhline(yv, color="#bdbdbd" if yv == 0 else GRID, lw=0.7 if yv == 0 else 0.5, zorder=1)

    ax.plot(x, pct, color=color, lw=1.6, zorder=3, solid_capstyle="round")
    ax.plot(x, pct, ls="none", marker="o", ms=4, mfc=color, mec="white", mew=0.8, zorder=4)

    # 최종값만 오른쪽에 표시
    ax.annotate(f"{pct[-1]:.0f}%", (x[-1], pct[-1]), xytext=(7, 0), textcoords="offset points",
                ha="left", va="center", fontsize=8, color=INK, fontweight="bold")
    # 패널 이름과 만점
    ax.text(-0.065, 0.5, f"{name}\n(만점 {full})", transform=ax.transAxes, ha="right", va="center",
            fontsize=8, color=ACCENT if hot else INK, fontweight="bold" if hot else "normal",
            linespacing=1.3)

    ax.set_ylim(-45, 112)
    ax.yaxis.set_major_locator(FixedLocator([0, 50, 100]))
    ax.tick_params(axis="y", labelsize=6.5, colors=INK2, length=0, pad=2)
    ax.tick_params(axis="x", length=0)
    for s in ax.spines.values():
        s.set_visible(False)

# x축: 모델명 + 바뀐 점 (데이터 추가는 파란색)
last = axes[-1]
last.set_xticks(x)
last.set_xticklabels([m for m, _, _ in stages], fontsize=7.5, color=INK)
last.get_xticklabels()[-1].set_fontweight("bold")
for i, (_, change, is_data) in enumerate(stages):
    last.annotate(change, (i, 0), xycoords=("data", "axes fraction"), xytext=(0, -20),
                  textcoords="offset points", ha="center", va="top", fontsize=6.5,
                  color=DATA if is_data else INK2, fontweight="bold" if is_data else "normal",
                  linespacing=1.15)
last.set_xlim(-0.5, n - 0.5)

fig.text(0.55, 0.005,
         "y축: 만점 대비 점수(%) · 곱셈 노이즈 0·1·2 % 평균, 고장 run만 · "
         "파란 띠·파란 글씨 = 학습 데이터 추가 단계",
         ha="center", fontsize=7, color=INK2)

fig.subplots_adjust(left=0.17, right=0.93, top=0.98, bottom=0.13)
fig.savefig("stage_scores_panels.png", dpi=600, bbox_inches="tight", facecolor="white")
fig.savefig("stage_scores_panels.pdf", bbox_inches="tight")
print("saved")
