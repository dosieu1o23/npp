# E12(계획 10-10) 교차 확인: cv2w_*.pkl(E8 방식 학습의 모든 epoch 가중치)에서 멈출 epoch만 val 30개 × 노이즈 0·1·2 % 손실로 다시 고른다
import os, sys, json, re
os.environ.update(CUDA_VISIBLE_DEVICES='-1', TF_CPP_MIN_LOG_LEVEL='3')
import matplotlib; matplotlib.use('Agg')
S = '/private/tmp/claude-501/s/728343595276/scratchpad'; K = int(sys.argv[1])
import numpy as np, pandas as pd, pickle
nb = json.load(open(f'{S}/train_e12.ipynb', encoding='utf-8')); C = {i: ''.join(c['source']) for i, c in enumerate(nb['cells'])}
a = "OUT = BASE / 'outputs' / EXP "; assert C[3].count(a) == 1
g = {'display': lambda *a: None, '__name__': 'cv'}
exec(C[3].replace(a, f"OUT = Path('{S}') / 'cvt12_{K}' "), g); exec(C[5], g); exec(C[7], g)
meta = g['meta']; sev = lambda r: float((re.search(r'_s([\d.]+)_', r) or [0, 0])[1]); key = lambda r: r.replace('_ic1', '') if not r.startswith('NORMAL') else r
groups = sorted({key(r) for r in g['tr_runs'] if r != 'NORMAL_long900_r01_ic1'}, key=lambda k: (k.split('_')[0], sev(k), k)); fold = {k: i % 5 for i, k in enumerate(groups)}
held = [r for r in g['tr_runs'] if r != 'NORMAL_long900_r01_ic1' and fold[key(r)] == K]; g['tr_runs'] = [r for r in g['tr_runs'] if r not in set(held)]
g['LOAD_FROM'] = 'x'; exec(C[9], g); exec(C[11], g); exec(C[12], g)   # 학습 창은 만들지 않음 (정규화·노이즈 문턱은 train으로 같게 계산)
names = ['conv1_w', 'conv1_b', 'conv2_w', 'conv2_b', 'dense1_w', 'dense1_b', 'out_w', 'out_b']; conv = lambda ws: {n: np.asarray(w, np.float64) for n, w in zip(names, ws)}
xs, ys = g['xes'], g['yes']; v2 = g['build']([r for r in g['va_runs'] if meta.loc[r, 'ver'] == 'v2'], [0.0], 2)
loss = lambda w, x, y: float(-np.log(np.clip(np.concatenate([g['np_forward'](w, x[i:i + 20000]) for i in range(0, len(x), 20000)])[np.arange(len(y)), y], 1e-7, 1)).mean())
def stop(vl):
    b = 0
    for e, v in enumerate(vl):
        if v < vl[b]: b = e
        if e - b >= 15: return b, True
    return b, False
for SEED in (0, 1):
    D = pickle.load(open(f'{S}/cv2w_{K}_{SEED}.pkl', 'rb')); W32 = [{n: v.astype(np.float32) for n, v in conv(w).items()} for w in D['ws']]
    chk = max(abs(loss(W32[e], *v2) - D['vl'][e]) for e in (0, 10, 30)); vl = [loss(w, xs, ys) for w in W32]; b, done = stop(vl); w = conv(D['ws'][b]); rows = []
    print('묶음', K, '시드', SEED, '고른 epoch E8', D['best']['옛'] + 1, '→ E12', b + 1, '멈춤 도달', done, '저장 epoch', len(vl), '| 예전 손실과 차이', round(chk, 6), flush=True)
    for tag, rs in [('처음 보는 train', held), ('val', g['va_runs']), ('val_ic1', g['vi_runs']), ('v2 test', [r for r in g['te_runs'] if meta.loc[r, 'ver'] == 'v2']), ('late', g['lt_runs'])]:
        for r in rs:
            for s in [0.0, .01, .02]:
                o = g['score_one'](r, g['ens_probs']([w], g['add_noise'](g['runs'][r], s, g['noise_seed'](r, s, 3))))
                rows.append(('E12', K, SEED, tag, r, meta.loc[r, 'label'], sev(r), meta.loc[r, 'ver'], s, o['result'], o['points'], o['delay'], o['first_label']))
    pd.DataFrame(rows, columns=['기준', 'fold', 'seed', '묶음', 'run', 'label', 'sev', 'ver', '노이즈', '결과', '점수', '지연', '판정']).to_pickle(f'{S}/cve12_{K}_{SEED}.pkl')
