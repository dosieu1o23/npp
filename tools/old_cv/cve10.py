# 다섯 묶음 교차 확인, E10_fresh_long(계획 10-7). 기준(E8 방식)은 cv2_*.pkl의 '옛'
import os, sys, json, re
os.environ.update(CUDA_VISIBLE_DEVICES='-1', TF_CPP_MIN_LOG_LEVEL='3')
import matplotlib; matplotlib.use('Agg')
K, SEED = int(sys.argv[1]), int(sys.argv[2]); S = '/private/tmp/claude-501/s/728343595276/scratchpad'
nb = json.load(open(f'{S}/train_e10.ipynb', encoding='utf-8')); C = {i: ''.join(c['source']) for i, c in enumerate(nb['cells'])}
a = "OUT = BASE / 'outputs' / EXP "; assert C[3].count(a) == 1
g = {'display': lambda *a: None, '__name__': 'cv'}
exec(C[3].replace(a, f"OUT = Path('{S}') / 'cvt10_{K}' "), g); exec(C[5], g); exec(C[7], g)
import numpy as np, pandas as pd, pickle
meta = g['meta']; sev = lambda r: float((re.search(r'_s([\d.]+)_', r) or [0, 0])[1])
key = lambda r: r.replace('_ic1', '') if not r.startswith('NORMAL') else r
groups = sorted({key(r) for r in g['tr_runs'] if r != 'NORMAL_long900_r01_ic1'}, key=lambda k: (k.split('_')[0], sev(k), k))
fold = {k: i % 5 for i, k in enumerate(groups)}
held = [r for r in g['tr_runs'] if r != 'NORMAL_long900_r01_ic1' and fold[key(r)] == K]
g['tr_runs'] = [r for r in g['tr_runs'] if r not in set(held)]
exec(C[9], g); exec(C[11], g); exec(C[12], g)
m = g['make_model'](SEED); h = g['fit'](m, g['xtr'], g['ytr'], g['xes'], g['yes'], verbose=0); w = g['weights_of'](m)
print('묶음', K, '시드', SEED, 'epoch', len(h['loss']), '고른 epoch', int(np.argmax(g['ma3'](h['val_score']))) + 1, '멈춤 점수', round(max(h['val_score']), 1), flush=True)
pickle.dump({'w': w, 'hist': h, 'held': held}, open(f'{S}/cve10w_{K}_{SEED}.pkl', 'wb')); rows = []
for tag, rs in [('처음 보는 train', held), ('val', g['va_runs']), ('val_ic1', g['vi_runs']), ('v2 test', [r for r in g['te_runs'] if meta.loc[r, 'ver'] == 'v2']), ('late', g['lt_runs'])]:
    for r in rs:
        for s in [0.0, .01, .02]:
            o = g['score_one'](r, g['ens_probs']([w], g['add_noise'](g['runs'][r], s, g['noise_seed'](r, s, 3))))
            rows.append(('E10', K, SEED, tag, r, meta.loc[r, 'label'], sev(r), meta.loc[r, 'ver'], s, o['result'], o['points'], o['delay'], o['first_label']))
pd.DataFrame(rows, columns=['기준', 'fold', 'seed', '묶음', 'run', 'label', 'sev', 'ver', '노이즈', '결과', '점수', '지연', '판정']).to_pickle(f'{S}/cve10_{K}_{SEED}.pkl'); print('끝', K, SEED, flush=True)
