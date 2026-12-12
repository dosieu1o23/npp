# 학습 곡선 질문: 같은 조건(노이즈·가중치)으로 train과 held-out의 손실·정확도 비교 (E8 모델 3개 각각의 평균)
import json, re
import numpy as np, pandas as pd
pd.set_option('display.width', 220)
nb = json.load(open('analyze.ipynb', encoding='utf-8')); code = [''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code']
g = {'display': lambda *a: None, 'print': lambda *a, **k: None}
for i, c in enumerate(code[1:4]): exec(re.sub(r"^EXP = '[^']*'", "EXP = 'E8_ic1_normal'", c, flags=re.M) if i == 0 else c, g)
meta, runs, L, W = g['meta'], g['runs'], g['LABELS'], g['W']; sp = meta['split']; meta['onset_row'] = meta.onset_noise1_s - (meta.inject_s - meta.inject_row)
cw = np.array([1.09, 2.3, 1.1, 1.4, 1.56, 1.83])
def lab(r):
    m, T = meta.loc[r], len(runs[r]); y, t = np.zeros(T, int), np.arange(T)
    if m.label != 'NORMAL': y[(t >= m.inject_row) & (t < m.onset_row)] = -1; y[t >= m.onset_row] = L.index(m.label)
    return y
def stat(names, cond, seed=0, stride=1):
    X, Y = [], []
    for r in names:
        y = lab(r); keep = np.where((np.arange(len(y)) >= W - 1) & (y >= 0))[0][::stride]; rng = np.random.default_rng(g['noise_seed'](r, cond[1], 900 + seed)); a = runs[r]
        if cond[0] == 'gain': a = a * (1 + rng.uniform(-.03, .03))
        if cond[1]: a = a * (1 + cond[1] * rng.standard_normal(a.shape))
        X.append(g['windows'](a, g['lo'], g['den'])[keep]); Y.append(y[keep])
    x, y = np.concatenate(X), np.concatenate(Y); out = []
    for m in g['models']:
        p = np.concatenate([g['np_forward'](m, x[i:i + 20000]) for i in range(0, len(x), 20000)]); ce = -np.log(np.clip(p[np.arange(len(y)), y], 1e-7, 1)); out.append([ce.mean(), (ce * cw[y]).mean(), (p.argmax(1) == y).mean()])
    return np.mean(out, 0), len(y)
v = lambda s, vers=None: [r for r in meta.index if sp[r] == s and (vers is None or meta.loc[r].ver in vers)]
G = {'train 전체': (g['tr_runs'], 3), 'train v2만': (v('train', ['v2']), 1), 'val v2 23개(곡선)': (v('val', ['v2']), 1), 'val 전체 30': (v('val'), 1), 'ic1 val 22': (v('val_ic1'), 1), 'test v2 10': ([r for r in v('test') if meta.loc[r].ver != 'v1'], 1), 'late 16': (v('late'), 1)}
C = [(k, s) for k in ('mult', 'gain') for s in (0, .005, .01, .02)]
rows = []
for n, (rs, st) in G.items():
    z = {c: stat(rs, c, stride=st) for c in C}; a = np.mean([x[0] for x in z.values()], 0)
    rows.append({'묶음': n, 'run': len(rs), '창': z[C[0]][1], '깨끗 손실': z[('mult', 0)][0][0], '깨끗 정확도': z[('mult', 0)][0][2], '2% 손실': z[('mult', .02)][0][0], '2% 정확도': z[('mult', .02)][0][2], '증강 8종 손실(가중 없음)': a[0], '증강 8종 손실(가중)': a[1], '증강 8종 정확도': a[2]})
print(pd.DataFrame(rows).round(4).to_string(index=False))
# train 안에서 틀리는 창이 어디인지(증강 8종 평균): 버전·라벨·증상 시작 후 경과
E = []
for r in g['tr_runs']:
    y = lab(r); keep = np.where((np.arange(len(y)) >= W - 1) & (y >= 0))[0]
    rng = np.random.default_rng(g['noise_seed'](r, .02, 901)); x = g['windows'](runs[r] * (1 + .02 * rng.standard_normal(runs[r].shape)), g['lo'], g['den'])[keep]
    p = g['np_forward'](g['models'][1], x); bad = p.argmax(1) != y[keep]; m = meta.loc[r]; dt = keep - (m.onset_row if m.label != 'NORMAL' else 10**9)
    E.append(pd.DataFrame({'ver': m.ver, 'label': np.array(L)[y[keep]], 'bad': bad, '구간': np.where(y[keep] == 0, '정상', np.where(dt < 30, '증상 0~30초', '증상 30초 뒤'))}))
E = pd.concat(E); print(E.groupby(['label', '구간'])['bad'].agg(['mean', 'sum', 'size']).round(3)); print(E.groupby('ver')['bad'].agg(['mean', 'sum']).round(3))
