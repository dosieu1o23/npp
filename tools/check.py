"""채택 기준 확인 (memo.md 10-11). 먼저 run_exp.py로 실험을 끝내야 한다.
  .venv/bin/python tools/check.py E13_lr                  # 1차: 주 지표 676점 이상, 정상 오경보 0
  .venv/bin/python tools/check.py E13_lr E13_lr_s345      # 2차 (a)·(c). (b)는 tools/cv_summary.py"""
import json, re, sys
from pathlib import Path
import numpy as np, pandas as pd
REPO = Path(__file__).resolve().parents[1]


def load(e):
    r = json.load(open(REPO / 'outputs' / e / 'results.json'))
    u = [x for x in r['rule_selection']['grid'] if x['p'] == r['settings']['rule']['p'] and x['N'] == r['settings']['rule']['N']][0]
    t = pd.DataFrame(r['test']['per_scenario'])
    print(f"\n{e}: 주 지표 {r['ic1_val']['val_plus_ic1']} (val {u['val 점수']}, ic1 val {r['ic1_val']['score']}) | val 정답 {u['정답']} 오진 {u['오진']} 미탐지 {u['미탐지']} "
          f"주입 전 오경보 {u['오경보(주입 전)']} 정상 오경보 {u['정상 오경보 합']}\n   스트레스 {r['rule_selection']['normal_noise_stress']} | check {r['contest_cli']['check']} | "
          f"test(기록용) { {k: x['점수'] for k, x in r['test']['score_by_group'].items()} } {t['결과'].value_counts().to_dict()}")
    for f in r['training']:
        print('  ', {k: f[k] for k in ('seed', 'epochs_run', 'best_epoch_saved', 'val_loss', 'train_seconds', 'lr_last', 'lr_drop_epochs') if k in f})
    return dict(main=r['ic1_val']['val_plus_ic1'], ic1=r['ic1_val']['score'], fa=u['정상 오경보 합'], check=r['contest_cli']['check'],
                stress=sum(int(v.split('/')[0]) for k, v in r['rule_selection']['normal_noise_stress'].items() if k in ('1%', '2%', '3%')))


def sample_fa(e, n=200):
    # sample_NORMAL에 새 노이즈를 넣은 사본 n개 중 오경보(30초 뒤 정상이 아닌 판정) 수
    code = [''.join(c['source']) for c in json.load(open(REPO / 'analyze.ipynb', encoding='utf-8'))['cells'] if c['cell_type'] == 'code']
    g = {'display': lambda *a: None, 'print': lambda *a, **k: None}
    for i, c in enumerate(code[1:4]):
        exec(re.sub(r"^EXP = '[^']*'", f"EXP = '{e}'", c, flags=re.M) if i == 0 else c, g)
    sn = g['samples']['sample_NORMAL'][g['VARS']].to_numpy(float)
    fa = lambda s, k: any(x != 'NORMAL' for x in g['apply_rule'](g['ens_probs'](g['models'], g['add_noise'](sn, s, 9000 + k + int(s * 1000))))[30:])
    return {s: sum(fa(s, k) for k in range(1000, 1000 + n)) for s in (.02, .03)}


if __name__ == '__main__':
    R = [load(e) for e in sys.argv[1:]]
    if len(R) == 1:
        print('\n1차', '통과 → 시드 3·4·5와 교차 확인으로' if R[0]['main'] >= 676 and R[0]['fa'] == 0 else '탈락 → 여기서 멈춤')
    else:
        S = [sample_fa(e) for e in sys.argv[1:]]; s2, s3 = (sum(x[k] for x in S) for k in (.02, .03))
        m, i = np.mean([r['main'] for r in R]), np.mean([r['ic1'] for r in R])
        a = sum(r['fa'] for r in R) == 0 and sum(r['stress'] for r in R) == 0 and all(r['check'] == 'PASS' for r in R) and s2 == 0 and s3 <= 5
        print(f"\n(a) {'통과' if a else '실패'}: sample_NORMAL 새 사본 2 % {s2}/{200 * len(R)}, 3 % {s3}/{200 * len(R)}")
        print(f"(c) {'통과' if m >= 677.85 - 1e-6 and i >= 298.8 else '실패'}: 주 지표 쌍 평균 {m:.2f} (기준 677.85), ic1 val 쌍 평균 {i:.2f} (기준 298.8)")
