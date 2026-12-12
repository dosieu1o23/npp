# 다섯 묶음 교차 확인, 멈추는 기준 비교(계획 10-1): 같은 학습 한 번에서 옛 기준(v2 val 손실, patience 15)과 새 기준(val 대회 점수)이 고른 가중치를 각각 채점
import os, sys, json, re
os.environ.update(CUDA_VISIBLE_DEVICES='-1', TF_CPP_MIN_LOG_LEVEL='3')
import matplotlib; matplotlib.use('Agg')
K, SEED = int(sys.argv[1]), int(sys.argv[2]); S = '/private/tmp/claude-501/s/728343595276/scratchpad'
nb = json.load(open(f'{S}/train_e1.ipynb', encoding='utf-8')); C = {i: ''.join(c['source']) for i, c in enumerate(nb['cells'])}
a = "OUT = BASE / 'outputs' / EXP "; assert C[3].count(a) == 1
c3 = C[3].replace(a, f"OUT = Path('{S}') / 'cv{K}' ")
g = {'display': lambda *a: None, '__name__': 'cv'}
exec(c3, g); exec(C[5], g); exec(C[7], g)
import numpy as np, pandas as pd, pickle
meta = g['meta']; sev = lambda r: float((re.search(r'_s([\d.]+)_', r) or [0, 0])[1])
key = lambda r: r.replace('_ic1', '') if not r.startswith('NORMAL') else r
groups = sorted({key(r) for r in g['tr_runs'] if r != 'NORMAL_long900_r01_ic1'}, key=lambda k: (k.split('_')[0], sev(k), k))
fold = {k: i % 5 for i, k in enumerate(groups)}
held = [r for r in g['tr_runs'] if r != 'NORMAL_long900_r01_ic1' and fold[key(r)] == K]
g['tr_runs'] = [r for r in g['tr_runs'] if r not in set(held)]
exec(C[9], g); exec(C[11], g); exec(C[12], g); tf = g['tf']
def old_best(vl):   # Keras EarlyStopping(val_loss, patience 15)이 남기는 epoch. 아직 안 멈췄으면 None
    b = 0
    for e, v in enumerate(vl):
        if v < vl[b]: b = e
        if e - b >= 15: return b
    return None
vl = []
class Both(g['ScoreStop']):
    def on_epoch_end(self, epoch, logs=None):
        super().on_epoch_end(epoch, logs); vl.append(logs['val_loss'])
        new = self.model.stop_training; self.model.stop_training = False
        self.new_done = getattr(self, 'new_done', None) if getattr(self, 'new_done', None) is not None else (self.best() if new else None)
        if self.new_done is not None and old_best(vl) is not None: self.model.stop_training = True
m = g['make_model'](SEED); cb = Both(g['make_select']())
m.fit(g['xtr'], g['ytr'], validation_data=(g['xes'], g['yes']), epochs=g['EPOCHS'], batch_size=g['BATCH'], class_weight=g['class_weight'], callbacks=[cb], verbose=0, shuffle=True)
best = {'옛': old_best(vl) if old_best(vl) is not None else int(np.argmin(vl)), '새': cb.new_done if cb.new_done is not None else cb.best()}
print('묶음', K, '시드', SEED, 'epoch', len(vl), '고른 epoch', {k: v + 1 for k, v in best.items()}, '멈춤 점수', {k: round(cb.hist['val_score'][v], 1) for k, v in best.items()}, flush=True)
pickle.dump({'ws': cb.ws, 'hist': cb.hist, 'vl': vl, 'best': best}, open(f'{S}/cv2w_{K}_{SEED}.pkl', 'wb'))
rows = []
for nm, b in best.items():
    m.set_weights(cb.ws[b]); w = g['weights_of'](m)
    for tag, rs in [('처음 보는 train', held), ('val', g['va_runs']), ('val_ic1', g['vi_runs']), ('v2 test', [r for r in g['te_runs'] if meta.loc[r, 'ver'] == 'v2']), ('late', g['lt_runs'])]:
        for r in rs:
            for s in [0.0, .01, .02]:
                o = g['score_one'](r, g['ens_probs']([w], g['add_noise'](g['runs'][r], s, g['noise_seed'](r, s, 3))))
                rows.append((nm, K, SEED, tag, r, meta.loc[r, 'label'], sev(r), meta.loc[r, 'ver'], s, o['result'], o['points'], o['delay'], o['first_label']))
pd.DataFrame(rows, columns=['기준', 'fold', 'seed', '묶음', 'run', 'label', 'sev', 'ver', '노이즈', '결과', '점수', '지연', '판정']).to_pickle(f'{S}/cv2_{K}_{SEED}.pkl'); print('끝', K, SEED, flush=True)
