# 학습할 때 쓴 노이즈 사본과 새로 뽑은 노이즈 사본의 train 손실 비교(노이즈를 외웠는지)
import json, re, numpy as np
nb = json.load(open('analyze.ipynb', encoding='utf-8')); code = [''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code']
for e in ['E8_N12', 'E8_N12_s345', 'E14_dropout', 'E14_dropout_s345']:
    g = {'display': lambda *a: None, 'print': lambda *a, **k: None}
    for i, c in enumerate(code[1:4]): exec(re.sub(r"^EXP = '[^']*'", f"EXP = '{e}'", c, flags=re.M) if i == 0 else c, g)
    meta, L, W = g['meta'], g['LABELS'], g['W']; onset = meta.onset_noise1_s - (meta.inject_s - meta.inject_row); out = {}
    for tag, base in [('본 노이즈', 1), ('새 노이즈', 901)]:
        for s in [.01, .02]:
            ce, er, nfa = [[] for _ in g['models']], [[] for _ in g['models']], [[] for _ in g['models']]
            for r in g['tr_runs']:
                m, T = meta.loc[r], len(g['runs'][r]); y, t = np.zeros(T, int), np.arange(T)
                if m.label != 'NORMAL': y[(t >= m.inject_row) & (t < onset[r])] = -1; y[t >= onset[r]] = L.index(m.label)
                k = np.where((t >= W - 1) & (y >= 0))[0][::2]; x = g['windows'](g['add_noise'](g['runs'][r], s, g['noise_seed'](r, s, base)), g['lo'], g['den'])[k]
                for q, mdl in enumerate(g['models']):
                    p = g['np_forward'](mdl, x); ce[q].append(-np.log(np.clip(p[np.arange(len(k)), y[k]], 1e-7, 1))); er[q].append(p.argmax(1) != y[k]); nfa[q].append((p[y[k] == 0][:, 1:].max(1) >= .9) if (y[k] == 0).any() else np.zeros(0, bool))
            out[f'{tag} {int(s*100)}%'] = (round(float(np.mean([np.concatenate(c).mean() for c in ce])), 4), round(100 * float(np.mean([np.concatenate(c).mean() for c in er])), 2), round(1e4 * float(np.mean([np.concatenate(c).mean() for c in nfa])), 1))
    print(e, '(손실, 틀린 창 %, 정상에서 고장 >=0.9인 창 만분율)', out, flush=True)
