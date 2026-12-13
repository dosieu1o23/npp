"""발표자료 그림 5: 개선 단계별 모델의 평가 묶음 점수(만점 대비 %). outputs/compare_final/summary.csv → outputs/compare_final/stage_scores.png
  .venv/bin/python tools/plot_compare.py"""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / 'outputs' / 'compare_final'
for f in ['/mnt/c/Windows/Fonts/malgun.ttf', 'C:/Windows/Fonts/malgun.ttf']:
    if Path(f).exists():
        font_manager.fontManager.addfont(f); plt.rcParams['font.family'] = 'Malgun Gothic'; break
plt.rcParams['axes.unicode_minus'] = False

# 표 6의 단계 순서(발표자료와 같은 이름)
STAGES = [('baseline_v2', '기준'), ('C2_v5_dchg', '데이터·변수\n추가'), ('D_rule', 'POSRV\n3초'), ('D_gate', '무노이즈\n3초'),
          ('E5_gain', '배율\n증강'), ('E8_ic1_normal', 'ic1\n학습'), ('E8_N12', '확정\n12초'), ('G2_vars_add', '변수 4개\n(G2)'),
          ('E15_v7', 'v7\n데이터'), ('E15_v7_P2', 'POSRV 2초\n(최종)')]
SETS = [('원래 test', '원래 test', '#257de0', 'o'), ('late', 'late', '#f47230', 's'), ('ic1 test', 'ic1 test', '#00b894', '^'),
        ('v6', 'v6 (어려운 검증)', '#f2a600', 'D'), ('v7 T', 'v7 T (봉인 테스트)', '#ee7fac', 'v')]


def main():
    s = pd.read_csv(OUT / 'summary.csv', encoding='utf-8-sig')
    s['pct'] = 100 * s['점수'] / s['만점']
    fig, ax = plt.subplots(figsize=(7.2, 3.9), dpi=250)
    x = range(len(STAGES))
    ax.axhline(0, color='#9c9c9c', lw=0.8)
    ax.axhline(100, color='#e7e7e7', lw=0.8)
    for key, name, c, m in SETS:
        y = [s[(s['모델'] == e) & (s['묶음'] == key)].pct.iloc[0] for e, _ in STAGES]
        ax.plot(x, y, color=c, lw=2, marker=m, ms=6, mec='white', mew=1, label=name, zorder=3)
    ax.set_xticks(list(x)); ax.set_xticklabels([n for _, n in STAGES], fontsize=9)
    ax.set_xlim(-0.3, len(STAGES) - 0.7)
    ax.set_ylim(-25, 105); ax.set_yticks(range(-20, 101, 20))
    ax.set_ylabel('점수 / 만점 (%)', fontsize=10)
    ax.grid(axis='y', color='#e7e7e7', lw=0.6); ax.set_axisbelow(True)
    for sp in ['top', 'right']:
        ax.spines[sp].set_visible(False)
    ax.tick_params(colors='#555555', labelsize=9)
    ax.legend(loc='lower center', ncol=3, fontsize=9, frameon=False, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout()
    fig.savefig(OUT / 'stage_scores.png')
    print('저장', OUT / 'stage_scores.png')


if __name__ == '__main__':
    main()
