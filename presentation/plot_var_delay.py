"""보고서 그림 1: 입력 변수 추가 전후의 평균 진단 확정 지연.

자료 (memo.md)
- AXBD: baseline_v2 → C2_v5_dchg (WCHGNO·WNETCH + 늦게 시작한 데이터). val 95.4 → 34.9초, test 81.5 → 21.3초
- LTHX·TCS: E8_N12_wsl → G2_vars_add (유출 계통 4개). val 13.17 → 10.82초, v6 24.83 → 18.46초 (seed 두 묶음 평균)
출력: var_delay.png (300 dpi)
"""
import matplotlib.pyplot as plt

PANELS = [
    ("AXBD  (+WCHGNO, WNETCH)", ["Validation", "Test"], [95.4, 81.5], [34.9, 21.3]),
    ("LTHX · TCS  (+4 letdown variables)", ["Validation", "v6"], [13.17, 24.83], [10.82, 18.46]),
]
BEFORE, AFTER = "#b9bec4", "#34699a"

fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.7), dpi=300, gridspec_kw={"wspace": 0.35})
for ax, (title, groups, before, after) in zip(axes, PANELS):
    w = 0.36
    xs = range(len(groups))
    b1 = ax.bar([x - w / 2 - 0.01 for x in xs], before, w, color=BEFORE, label="Before")
    b2 = ax.bar([x + w / 2 + 0.01 for x in xs], after, w, color=AFTER, label="After")
    top = max(before) * 1.25
    for bars, vals, bold in ((b1, before, False), (b2, after, True)):
        for r, v in zip(bars, vals):
            ax.text(r.get_x() + r.get_width() / 2, v + top * 0.015, f"{v:.1f}", ha="center", va="bottom",
                    fontsize=7.5, color="#222222", fontweight="bold" if bold else "normal")
    for x, b, a in zip(xs, before, after):
        ax.text(x, top * 0.93, f"−{(1 - a / b) * 100:.0f}%", ha="center", fontsize=8, color=AFTER, fontweight="bold")
    ax.set_title(title, fontsize=8.5, loc="left")
    ax.set_xticks(list(xs))
    ax.set_xticklabels(groups, fontsize=8)
    ax.set_ylim(0, top)
    ax.tick_params(axis="y", labelsize=7.5)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.yaxis.grid(True, color="#eeeeee", lw=0.8)
    ax.set_axisbelow(True)
axes[0].set_ylabel("Mean confirmation delay (s)", fontsize=8.5)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, frameon=False, fontsize=8, loc="upper center", ncol=2, bbox_to_anchor=(0.54, 1.0))
fig.subplots_adjust(left=0.09, right=0.99, top=0.82, bottom=0.11)
fig.savefig("var_delay.png", dpi=300, facecolor="white")
print("saved")
