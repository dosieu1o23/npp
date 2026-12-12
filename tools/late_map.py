"""늦은 주입 지도: 고장을 시작 후 T초에 넣으면 모델이 잡는지, 실제 생산 없이 어림한다 (memo.md 계획 11, 고르는 데 쓰지 않는 점검).
방법: 실제 고장 run - 같은 시작 상태의 정상 = 고장의 변화량. 이것을 정상 긴 기록의 T초에 더한다. AXBD는 누설량이 충전 유량에 비례하므로 유량 비율을 곱한다.
한계: LTDN은 온도를 정해진 값으로 바꾸는 고장이라 이 방법으로 만들 수 없어 뺐다. 실제 늦은 run과의 비교는 --verify.

  .venv/bin/python tools/late_map.py E8_N12            # → outputs/<EXP>/late_map.csv
  .venv/bin/python tools/late_map.py E8_N12 --verify   # 실제 늦은 run과 지연 비교"""
import re, sys
from pathlib import Path
import numpy as np, pandas as pd
REPO = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(REPO / 'tools'))
from score_v6 import notebook
SIGMAS, PRE = (0.0, 0.01, 0.02), 120          # 곱셈 노이즈, 주입 전에 붙이는 정상 길이(초)
SRC = ['AXBD_s002_i079_r01', 'AXBD_s005_i171_r01', 'AXBD_s008_i176_r01', 'LTHX_s002_i078_r01', 'LTHX_s006_i178_r01', 'LTHX_s010_i177_r01',
       'TCS_s002_i071_r01', 'TCS_s005_i112_r01', 'TCS_s010_i085_r01']       # ic1(v1)과 startA(v2)에 모두 있는 run
REAL = [('TCS_s003_i116_r01_d900', 'TCS_s003_i114_r01'), ('LTHX_s003_i165_r01_d900', 'LTHX_s003_i142_r01'), ('AXBD_s004_i062_r01_d900', 'AXBD_s004_i117_r01'),
        ('AXBD_s002_i143_r07_d838', 'AXBD_s002_i079_r01'), ('TCS_s004_i125_r07_d941', 'TCS_s004_i127_r01'), ('LTHX_s004_i119_r05_d2000', 'LTHX_s004_i100_r01'),
        ('AXBD_s005_i099_r05_d2000', 'AXBD_s005_i171_r01'), ('TCS_s002_i137_r07_ic1_d380', 'TCS_s002_i071_r01')]   # (실제 늦은 run, 합성에 쓸 run)
num = lambda p, s: int(m[1]) if (m := re.search(p, s)) else 0


def setup(exp):
    g = notebook(exp); V = g['VARS']
    rd = lambda f: pd.read_csv(REPO / f, usecols=V)[V].to_numpy(float)
    norm = {'ic1': rd('data/runs_v6/NORMAL_long2400_r07_ic1.csv'),
            'startA': np.concatenate([rd(f'add/data/aop_v5/runs_v5/NORMAL_long3000_r01_{k}.csv') for k in 'abcde'])}
    return g, rd, norm


def synth(g, n, a, i, T, kind):
    # a: 주입 i초인 실제 고장 run, n: 같은 시작 상태의 정상 → T초에 주입한 것처럼 만든 기록 (주입 행 = PRE + 2)
    D = a[i - 2:i + 300] - n[i - 2:i - 2 + len(a[i - 2:i + 300])]
    b = n[T - PRE - 2:T + len(D) - 2].copy(); m = len(b) - PRE; D = D[:m]
    if kind == 'AXBD':
        w = [g['VARS'].index('WCHGNO')]; D = D * (n[T - 2:T - 2 + m, w] / np.maximum(n[i - 2:i - 2 + m, w], 0.1))
    b[PRE:] += D
    return b


def judge(g, x, kind, inj, s, seed):
    y = x if s == 0 else x * (1 + s * np.random.default_rng(seed).standard_normal(x.shape))
    lab = g['apply_rule'](g['ens_probs'](g['models'], y)); j = next((u for u, z in enumerate(lab) if z != 'NORMAL'), None)
    if j is None: return '미탐지', None, ''
    if j < inj: return '주입 전 오경보', None, lab[j]
    return ('정답', j - inj, lab[j]) if lab[j].startswith(kind) else ('오진', None, lab[j])


def main(exp, verify):
    g, rd, norm = setup(exp)
    if verify:
        meta = pd.concat([pd.read_csv(f) for f in [REPO / 'data/metadata_v6.csv', *(REPO / 'add/data/aop_v5').glob('metadata_*.csv')]]).set_index('file')
        for r, m in REAL:
            kind, ic = r.split('_')[0], '_ic1' in r; inj = int(meta.loc[r].inject_row)
            f = next(p for d in ('data/runs_v6', 'add/data/aop_v5/runs_v5', 'add/data/aop_v5/runs_v5b') if (p := REPO / d / f'{r}.csv').exists())
            a = rd(f'{"previous_materials/runs" if ic else "data/runs_v2"}/{m}.csv')
            b = synth(g, norm['ic1' if ic else 'startA'], a, num(r'_i(\d+)', m), num(r'_d(\d+)', r) + num(r'_i(\d+)', r), kind)
            show = lambda x, q: [v[1] if v[0] == '정답' else v[0] for v in (judge(g, x, kind, q, s, k) for k, s in enumerate(SIGMAS))]
            print(f'{r:30s} 실제 {show(rd(f), inj)}  합성 {show(b, PRE + 2)}')
        return
    rows = []
    for start, n in norm.items():
        for name in SRC:
            a = rd(f'{"previous_materials/runs" if start == "ic1" else "data/runs_v2"}/{name}.csv'); kind, i = name.split('_')[0], num(r'_i(\d+)', name)
            for T in range(200, 2051, 50):
                b = synth(g, n, a, i, T, kind)
                for k, s in enumerate(SIGMAS):
                    res, d, lab = judge(g, b, kind, PRE + 2, s, 1000 * k + T)
                    rows.append(dict(시작=start, 종류=kind, 강도=num(r'_s(\d+)', name), 주입초=T, 노이즈=s, 결과=res, 지연=d, 판정=lab))
    o = pd.DataFrame(rows); out = REPO / 'outputs' / exp / 'late_map.csv'; o.to_csv(out, index=False, encoding='utf-8-sig')
    o['구간'] = pd.cut(o['주입초'], [0, 400, 700, 1000, 1300, 1600, 2051], right=False, labels=['200~399', '400~699', '700~999', '1000~1299', '1300~1599', '1600~2050'])
    o['실패'] = (o['결과'] != '정답') * 100
    print('못 맞힌 비율(%)\n', o.pivot_table(index=['시작', '종류'], columns='구간', values='실패', observed=True, margins=True).round(0).to_string())
    print(o.groupby('시작')['결과'].value_counts().unstack().to_string(), '\n→', out.relative_to(REPO))


if __name__ == '__main__':
    main(sys.argv[1], '--verify' in sys.argv)
