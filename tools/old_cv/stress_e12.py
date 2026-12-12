import json, re, numpy as np, pandas as pd
nb = json.load(open('analyze.ipynb', encoding='utf-8')); code = [''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code']
fa30 = lambda j: j[30:].count('NORMAL') < len(j) - 30
for e in ['E12_es_val30', 'E12_es_val30_s345']:
    g = {'display': lambda *a: None, 'print': lambda *a, **k: None}
    for i, c in enumerate(code[1:4]): exec(re.sub(r"^EXP = '[^']*'", f"EXP = '{e}'", c, flags=re.M) if i == 0 else c, g)
    V = g['VARS']; sn = g['samples']['sample_NORMAL'][V].to_numpy(float); ic = g['runs']['NORMAL_long900_r01_ic1']; v1 = pd.read_csv('data/runs_v1/NORMAL_r01_ic1.csv', usecols=V)[V].to_numpy(float)
    P = lambda a, s, seed: g['apply_rule'](g['ens_probs'](g['models'], g['add_noise'](a, s, seed)))
    a = {f'{int(s*100)}%': sum(fa30(P(sn, s, 9000 + k + int(s * 1000))) for k in range(1000, 1200)) for s in [.01, .02, .03, .05]}
    b = {f'{int(s*100)}%': sum(any(x != 'NORMAL' for x in P(ic, s, 50000 + 17 * k + int(s * 1000))) for k in range(30)) for s in [.01, .02, .03]}
    c = {f'{int(s*100)}%': sum(any(x != 'NORMAL' for x in P(v1, s, 70000 + 17 * k + int(s * 1000))) for k in range(30)) for s in [.01, .02]}
    nv = [sum(g['score_one'](r, g['ens_probs'](g['models'], g['add_noise'](g['runs'][r], s, g['noise_seed'](r, s, 303 + 100 * k))))['points'] for r in g['va_runs'] for s in [0, .01, .02]) / 3 for k in range(5)]
    print(e, 'sample_NORMAL/200', a, '| ic1 정상/30', b, c, '| val 새 시드 5벌', round(np.mean(nv), 1), np.round(nv, 1))
