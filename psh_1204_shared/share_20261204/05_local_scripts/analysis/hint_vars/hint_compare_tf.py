# -*- coding: utf-8 -*-
"""힌트 변수(제외했던 고장 명령·내부 유량)를 넣으면 성능이 오르는지 비교.
최종 모델(final_pipeline/3_training/train.py)과 같은 데이터·특징·구조·학습 설정 (TensorFlow, Colab용).
  - 데이터: data/runs_v2, metadata_v2.csv, split_v2.csv (train 58 / val 23, test는 열지 않음)
  - 특징: 10초 창 × [정규화 값, 5초 변화량], 노이즈 증강 0/0.5/1/2 %, NORMAL 가중치 ×3
  - 모델: Conv1D 32(k3) → Conv1D 32(k3) → GAP → Dense 20 → Dense 6, Adam 1e-3, 배치 256, 조기 종료 15
  - 채점: 시드 3개 확률 평균 → 확정 규칙 (p, N) → contest.score_scenario, val × 노이즈 0/1/2 %
사용: python hint_compare_tf.py <번들 폴더> <출력 폴더> [세트 이름 ...]
"""
import csv, json, os, sys, time
import numpy as np

ROOT, OUT = sys.argv[1], sys.argv[2]
ONLY = sys.argv[3:]
sys.path.insert(0, ROOT)
import contest  # noqa: E402
LABELS = contest.LABELS
os.makedirs(OUT, exist_ok=True)

BASE31 = ['ZINST1', 'ZINST101', 'ZINST104', 'ZINST15', 'ZINST30', 'ZINST36', 'ZINST39', 'ZINST4', 'ZINST41',
          'ZINST43', 'ZINST44', 'ZINST47', 'ZINST49', 'ZINST55', 'ZINST56', 'ZINST58', 'ZINST59', 'ZINST63',
          'ZINST66', 'BTV143', 'KBHON', 'KLAMPO112', 'KLAMPO309', 'KLAMPO312', 'KSARW', 'QPRZ', 'UCCWNR', 'USUBMA',
          'WDEMI', 'WLETDNO', 'WRHDT']
# 제외 목록 중 주입 직후(대부분 1~6초) 고장별로 반응하는 변수 (analysis/excluded_scan.csv)
HINT = {'POSRV': ['BPORV', 'WPORV', 'HPORV', 'XPMBAL'],
        'AXBD': ['WNETCH'],
        'LTHX': ['WNETLD', 'BPV145I'],
        'TCS': ['BHTV', 'XSMBAL', 'WSTMFWE', 'QLOAD']}
HINT_ALL = sorted(set(sum(HINT.values(), [])))
SETS = {'base31': BASE31, 'base31+hint': BASE31 + HINT_ALL}
if ONLY:
    SETS = {k: v for k, v in SETS.items() if k in ONLY}

W, LAG = 10, 5
NOISE_TRAIN = [0.0, 0.005, 0.01, 0.02]
NOISE_EVAL = [0.0, 0.01, 0.02]
SEEDS = [0, 1, 2]
NORMAL_W = 3.0

# ------------------------------------------------------------------ 데이터
meta = {r['file']: r for r in csv.DictReader(open(os.path.join(ROOT, 'data', 'metadata_v2.csv'), encoding='utf-8'))}
split = {r['file']: r['split'] for r in csv.DictReader(open(os.path.join(ROOT, 'data', 'split_v2.csv'), encoding='utf-8'))}
ALLV = sorted(set(sum(SETS.values(), [])))


def read_run(name):
    with open(os.path.join(ROOT, 'data', 'runs_v2', name + '.csv'), newline='', encoding='utf-8') as f:
        r = csv.reader(f); h = next(r); idx = [h.index(v) for v in ALLV]
        a = np.array([[float(row[i]) for i in idx] for row in r])
    m = meta[name]
    end = int(np.floor(float(m['end_row']))) if m['end_row'] else len(a) - 1
    return a[:end + 1]


t0 = time.time()
RAW = {n: read_run(n) for n in meta if split.get(n) in ('train', 'val')}
print(f'loaded {len(RAW)} runs ({time.time()-t0:.0f}s)', flush=True)
TR = [n for n in RAW if split[n] == 'train']
VA = [n for n in RAW if split[n] == 'val']


def row_labels(m, T):
    y = np.zeros(T, dtype=np.int64)
    if m['label'] == 'NORMAL':
        return y
    t = np.arange(T); k = LABELS.index(m['label'])
    onset = float(m['onset_noise1_s']) - (float(m['inject_s']) - float(m['inject_row']))
    y[(t >= float(m['inject_row'])) & (t < onset)] = -1
    y[t >= onset] = k
    return y


def add_noise(a, s, seed):
    if s == 0:
        return a
    return a * (1.0 + s * np.random.default_rng(seed).standard_normal(a.shape))


def noise_seed(run, s, base):
    h = sum((i + 1) * ord(c) for i, c in enumerate(run))
    return int(base * 1_000_003 + h * 101 + round(s * 10000))


def fit_norm(arrays):
    allv = np.concatenate(arrays); mn, mx = allv.min(0), allv.max(0); rng = mx - mn
    den = 1.2 * rng; den[rng == 0] = 1.0
    return mn - 0.1 * rng, den


def windows(a, lo, den):
    pad = np.concatenate([np.repeat(a[:1], LAG, 0), a])
    f = np.concatenate([(a - lo) / den, (a - pad[:-LAG]) / den], 1)
    first = f[:1].copy(); first[:, f.shape[1] // 2:] = 0
    fp = np.concatenate([np.repeat(first, W - 1, 0), f])
    return fp[np.arange(len(a))[:, None] + np.arange(W)[None, :]]


# ------------------------------------------------------------------ Keras 1D-CNN (final_pipeline/3_training/train.py와 같음)
import tensorflow as tf  # noqa: E402


def make_model(C2, seed):
    tf.keras.utils.set_random_seed(seed)
    L = tf.keras.layers
    inp = L.Input((W, C2))
    h = L.Conv1D(32, 3, activation='relu')(inp)
    h = L.Conv1D(32, 3, activation='relu')(h)
    h = L.GlobalAveragePooling1D()(h)
    h = L.Dense(20, activation='relu')(h)
    out = L.Dense(6, activation='softmax')(h)
    m = tf.keras.Model(inp, out)
    m.compile(optimizer=tf.keras.optimizers.Adam(1e-3), loss='sparse_categorical_crossentropy', metrics=['accuracy'])
    return m


def train(xtr, ytr, xva, yva, cw, seed, epochs=200, patience=15, bs=256):
    m = make_model(xtr.shape[2], seed)
    es = tf.keras.callbacks.EarlyStopping(monitor='val_loss', patience=patience, restore_best_weights=True)
    h = m.fit(xtr, ytr, validation_data=(xva, yva), epochs=epochs, batch_size=bs,
              class_weight={k: float(cw[k]) for k in range(6)}, callbacks=[es], verbose=0, shuffle=True)
    best = int(np.argmin(h.history['val_loss']))
    return m, {'epochs': len(h.history['loss']), 'best_epoch': best + 1,
               'val_loss': float(h.history['val_loss'][best]), 'val_acc': float(h.history['val_accuracy'][best])}


def forward(m, x):
    return m.predict(x, batch_size=4096, verbose=0)


# ------------------------------------------------------------------ 확정 규칙·채점
def apply_rule(P, pth, N):
    top = P.argmax(1); ok = (top != 0) & (P[np.arange(len(P)), top] >= pth)
    out = ['NORMAL'] * len(P); run, prev = 0, -1
    for t in range(len(P)):
        if ok[t]:
            run = run + 1 if top[t] == prev else 1; prev = top[t]
        else:
            run, prev = 0, -1
        if run >= N:
            out[t:] = [LABELS[top[t]]] * (len(P) - t); break
    return out


def score(m, judg):
    T = len(judg)
    if m['label'] == 'NORMAL':
        inject = None; end = contest.eval_end('NORMAL', None, T, int(float(m['end_row'])))
    else:
        inject = int(float(m['inject_row'])); end = contest.eval_end(m['label'], inject, T, int(float(m['end_row'])))
    r = contest.score_scenario(m['label'], inject, end, judg)
    r['onset_delay'] = None if r['first'] is None or m['label'] == 'NORMAL' else r['first'] - (
        float(m['onset_noise1_s']) - (float(m['inject_s']) - float(m['inject_row'])))
    return r


GRID = [(p, n) for p in (0.7, 0.8, 0.9) for n in (5, 7, 10, 15)]
summary = {}
for sname, vars_ in SETS.items():
    col = [ALLV.index(v) for v in vars_]
    arr = {n: RAW[n][:, col] for n in RAW}
    lo, den = fit_norm([arr[n] for n in TR])
    xs, ys = [], []
    for n in TR:
        y = row_labels(meta[n], len(arr[n]))
        for s in NOISE_TRAIN:
            w = windows(add_noise(arr[n], s, noise_seed(n, s, 1)), lo, den)
            keep = (np.arange(len(y)) >= W - 1) & (y >= 0)
            xs.append(w[keep]); ys.append(y[keep])
    xtr = np.concatenate(xs).astype(np.float32); ytr = np.concatenate(ys)
    xs, ys = [], []
    for n in VA:
        y = row_labels(meta[n], len(arr[n])); w = windows(arr[n], lo, den)
        keep = (np.arange(len(y)) >= W - 1) & (y >= 0); xs.append(w[keep]); ys.append(y[keep])
    xva = np.concatenate(xs).astype(np.float32); yva = np.concatenate(ys)
    cnt = np.bincount(ytr, minlength=6); cw = len(ytr) / (6 * cnt); cw[0] *= NORMAL_W
    print(f'[{sname}] F={len(vars_)} train {xtr.shape} val {xva.shape}', flush=True)
    models, logs = [], []
    for seed in SEEDS:
        t0 = time.time()
        p, lg = train(xtr, ytr, xva, yva, cw.astype(np.float32), seed)
        lg['seed'] = seed; lg['seconds'] = round(time.time() - t0); logs.append(lg); models.append(p)
        print('  ', lg, flush=True)
        p.save(os.path.join(OUT, f'{sname}_s{seed}.keras'))
    # 시나리오별 앙상블 확률
    probs = {}
    for n in VA:
        for s in NOISE_EVAL:
            x = windows(add_noise(arr[n], s, noise_seed(n, s, 3)), lo, den).astype(np.float32)
            probs[(n, s)] = np.mean([forward(p, x) for p in models], 0)
    rows = []
    for (pth, N) in GRID:
        tot = []
        for (n, s), P in probs.items():
            r = score(meta[n], apply_rule(P, pth, N))
            rows.append({'set': sname, 'p': pth, 'N': N, 'run': n, 'label': meta[n]['label'], 'noise': s,
                         'result': r['result'], 'first_label': r['first_label'], 'delay': r['delay'],
                         'onset_delay': r['onset_delay'], 'points': round(r['points'], 2)})
    with open(os.path.join(OUT, f'{sname}_val_detail.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
    summary[sname] = {'vars': vars_, 'train_log': logs}
    print(f'[{sname}] done', flush=True)
json.dump(summary, open(os.path.join(OUT, 'summary_' + '_'.join(SETS) + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
