"""단계별 모델 점수 꺾은선 그래프 (만점 대비 %, v7 T 강조)."""
import matplotlib.pyplot as plt

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

models = ["baseline_v2", "A2_es_v2", "C2_v5_dchg", "D_rule", "D_gate",
          "E5_gain", "E8_N12", "G2_vars_add", "E15_v7", "E15_v7_P2"]
scores = {  # (점수 목록, 만점)
    "원래 test": ([130.3, 130.8, 136.0, 138.0, 140.6, 141.1, 142.6, 142.7, 142.6, 142.8], 150),
    "late":      ([-13.5, -7.0, 104.9, 106.9, 116.8, 129.9, 133.3, 135.6, 140.6, 140.7], 150),
    "ic1 test":  ([62.1, -50.0, 133.1, 135.1, 137.7, 139.0, 139.9, 140.6, 140.2, 140.3], 150),
    "v6":        ([163.5, 147.9, 232.0, 259.7, 265.4, 267.9, 294.0, 294.2, 314.9, 340.0], 375),
    "v7 T (봉인)": ([-19.8, -23.7, 0.7, 0.7, 1.1, 6.0, 40.4, 19.4, 79.1, 79.1], 105),
}

fig, ax = plt.subplots(figsize=(10, 5.5), dpi=200)
x = range(len(models))
grays = {"원래 test": "#b0b0b0", "late": "#8c8c8c", "ic1 test": "#b0b0b0", "v6": "#6e6e6e"}
styles = {"원래 test": "-", "late": "--", "ic1 test": ":", "v6": "-."}
markers = {"원래 test": "o", "late": "s", "ic1 test": "^", "v6": "D"}

for name, (vals, full) in scores.items():
    pct = [v / full * 100 for v in vals]
    if name.startswith("v7"):
        ax.plot(x, pct, color="#d62728", lw=3, marker="o", ms=7, label=name, zorder=5)
        for i, p in enumerate(pct):
            ax.annotate(f"{p:.0f}%", (i, p), textcoords="offset points",
                        xytext=(0, -16 if i == 7 else 9), ha="center",
                        fontsize=9, color="#d62728", fontweight="bold")
    else:
        ax.plot(x, pct, color=grays[name], lw=1.6, ls=styles[name],
                marker=markers[name], ms=4, label=name)

ax.axhline(0, color="#444", lw=0.8)
ax.set_xticks(list(x))
ax.set_xticklabels(models, rotation=30, ha="right", fontsize=9)
ax.get_xticklabels()[-1].set_fontweight("bold")
ax.set_ylabel("점수 (만점 대비 %)")
ax.set_ylim(-40, 108)
ax.set_xlim(-0.4, len(models) - 0.6)
ax.set_title("단계별 모델 점수 (곱셈 노이즈 0·1·2 % 평균, 고장만)", fontsize=12)
ax.grid(axis="y", alpha=0.3)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.legend(loc="lower right", fontsize=8.5, frameon=False)

fig.tight_layout()
fig.savefig("stage_scores_line.png", bbox_inches="tight")
print("saved stage_scores_line.png")
