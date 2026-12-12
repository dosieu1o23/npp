# 5겹 교차 확인: train run을 5묶음으로 나눠, 4묶음으로 학습하고 나머지 1묶음(처음 보는 run)을 채점. E8 설정 그대로, 시드 1개
import os, sys, json, re
os.environ.update(CUDA_VISIBLE_DEVICES='-1', TF_CPP_MIN_LOG_LEVEL='3')
import matplotlib; matplotlib.use('Agg')
K = int(sys.argv[1]); S = '/private/tmp/claude-501/s/728343595276/scratchpad'
nb = json.load(open('train.ipynb', encoding='utf-8')); C = {i: ''.join(c['source']) for i, c in enumerate(nb['cells'])}
def one(s, a, b):
    assert s.count(a) == 1, (a, s.count(a)); return s.replace(a, b)
c3 = one(C[3], "OUT = BASE / 'outputs' / EXP ", f"OUT = Path('{S}') / 'cv{K}' ")
c3 = re.sub(r"^LOAD_FROM = '[^']*'", "LOAD_FROM = None", c3, flags=re.M); c3 = re.sub(r"^OVERWRITE = False", "OVERWRITE = True", c3, flags=re.M)
g = {'display': lambda *a: None, '__name__': 'cv'}
exec(c3, g); exec(C[5], g); exec(C[7], g)
import numpy as np, pandas as pd
meta = g['meta']; sev = lambda r: float((re.search(r'_s([\d.]+)_', r) or [0, 0])[1])
key = lambda r: r.replace('_ic1', '') if not r.startswith('NORMAL') else r
groups = sorted({key(r) for r in g['tr_runs'] if r != 'NORMAL_long900_r01_ic1'}, key=lambda k: (k.split('_')[0], sev(k), k))
fold = {k: i % 5 for i, k in enumerate(groups)}
held = [r for r in g['tr_runs'] if r in meta.index and r != 'NORMAL_long900_r01_ic1' and fold[key(r)] == K]
g['tr_runs'] = [r for r in g['tr_runs'] if r not in set(held)]
print('묶음', K, '학습', len(g['tr_runs']), '처음 보는 run', len(held), flush=True)
exec(C[9], g); exec(C[11], g); exec(C[12], g)
m = g['make_model'](0); h = g['fit'](m, g['xtr'], g['ytr'], g['xes'], g['yes'], verbose=0)
w = g['weights_of'](m); print('묶음', K, 'epoch', len(h['loss']), 'best', int(np.argmin(h['val_loss'])) + 1, 'val_loss', round(min(h['val_loss']), 4), flush=True)
rows = []
for tag, rs in [('처음 보는 train', held), ('val', g['va_runs']), ('val_ic1', g['vi_runs']), ('v2 test', [r for r in g['te_runs'] if meta.loc[r, 'ver'] == 'v2']), ('late', g['lt_runs'])]:
    for r in rs:
        for s in [0.0, .01, .02]:
            P = g['ens_probs']([w], g['add_noise'](g['runs'][r], s, g['noise_seed'](r, s, 3))); o = g['score_one'](r, P)
            rows.append((K, tag, r, meta.loc[r, 'label'], sev(r), meta.loc[r, 'ver'], s, o['result'], o['points'], o['delay'], o['first_label']))
pd.DataFrame(rows, columns=['fold', '묶음', 'run', 'label', 'sev', 'ver', '노이즈', '결과', '점수', '지연', '판정']).to_pickle(f'{S}/cv{K}.pkl'); print('묶음', K, '끝', flush=True)
