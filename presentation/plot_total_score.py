"""보고서 그림 6: 단계별 모델의 평가 데이터 총점 (원래 test + late + ic1 test + v6 + v7 T, 만점 930).

점수는 보고서 표 8(노이즈 0·1·2% 평균)과 같다. 그림 5와 같은 단계 이름·크기를 쓴다.
출력: total_score.png (300 dpi)
"""
import matplotlib.pyplot as plt

stages = ["Baseline", "Data +\nvars", "POSRV\n3 s", "Clean\n3 s", "Gain", "ic1", "12 s", "G2", "v7 data", "Final\n2 s"]
scores = {  # 원래 test, late, ic1 test, v6, v7 T
    "Baseline": (130.3, -13.5, 62.1, 163.5, -19.8),
    "Data +\nvars": (136.0, 104.9, 133.1, 232.0, 0.7),
    "POSRV\n3 s": (137.9, 106.9, 135.1, 259.7, 0.7),
    "Clean\n3 s": (140.6, 116.8, 137.7, 265.4, 1.1),
    "Gain": (141.1, 129.9, 139.0, 267.9, 6.0),
    "ic1": (141.2, 124.0, 138.6, 284.4, 39.7),
    "12 s": (142.6, 133.3, 139.9, 294.0, 40.4),
    "G2": (142.7, 135.6, 140.6, 294.2, 19.4),
    "v7 data": (142.6, 140.6, 140.2, 314.9, 79.1),
    "Final\n2 s": (142.8, 140.7, 140.3, 340.0, 79.1),
}
MAX = 150 + 150 + 150 + 375 + 105
totals = [round(sum(scores[s]), 1) for s in stages]

COLOR = "#34699a"
fig, ax = plt.subplots(figsize=(6.4, 3.46), dpi=300)
x = range(len(stages))
ax.axhline(MAX, color="#888888", lw=0.9, ls="--", zorder=1)
ax.text(-0.3, MAX + 12, f"Maximum {MAX}", ha="left", va="bottom", fontsize=8, color="#555555")
for y in (200, 400, 600, 800):
    ax.axhline(y, color="#eeeeee", lw=0.8, zorder=0)
ax.plot(x, totals, color=COLOR, lw=2, marker="o", ms=5, zorder=3)
last = len(stages) - 1
for i, t in enumerate(totals):
    if i == 0:
        off, ha, va = (7, -2), "left", "center"
    elif stages[i] == "G2" or i == last:
        off, ha, va = (0, -9), "center", "top"
    else:
        off, ha, va = (0, 7), "center", "bottom"
    label = f"{t:.1f}" + (f"\n({t / MAX * 100:.1f}%)" if i == last else "")
    ax.annotate(label, (i, t), xytext=off, textcoords="offset points", ha=ha, va=va, fontsize=7.5,
                color="#222222", fontweight="bold" if i == last else "normal")

ax.set_xticks(list(x))
ax.set_xticklabels(stages, fontsize=8)
ax.set_ylabel(f"Total score (max {MAX})", fontsize=9)
ax.set_ylim(0, 1000)
ax.set_xlim(-0.4, len(stages) - 0.6)
ax.tick_params(axis="y", labelsize=8)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig("total_score.png", dpi=300, facecolor="white")
print("totals", totals)
