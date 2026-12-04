# -*- coding: utf-8 -*-
"""3-2·3-3: 세트×시드별 1D-CNN 학습 → numpy 가중치 저장·일치 확인 → val(노이즈 0/1/2%)·정상 2% 확률 저장.
사용: python train.py A B C D --seeds 0 1 2
"""
import argparse, json, os, pickle, time
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '2')
import numpy as np
import common as C

ap = argparse.ArgumentParser()
ap.add_argument('sets', nargs='+')
ap.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
ap.add_argument('--epochs', type=int, default=200)
ap.add_argument('--patience', type=int, default=15)
ap.add_argument('--drop', nargs='*', default=[], help='세트에서 뺄 변수 (점검 4). 태그에 -drop 붙음')
ap.add_argument('--noise', nargs='+', type=float, default=None, help='train 증강 노이즈 (기본 common.NOISE_TRAIN)')
ap.add_argument('--suffix', default='', help='세트 이름 뒤에 붙일 태그 (예: --suffix=-n2 → B-n2_s0)')
ap.add_argument('--feat', choices=['raw', 'resid'], default='raw',
                help='resid: 입력 = 값 - 같은 경과 시간의 NORMAL_r01 값 (common.apply_ref)')
ap.add_argument('--normal-weight', type=float, default=1.0, help='NORMAL 클래스 가중치 배율')
ap.add_argument('--jitter', type=int, default=0, help='resid: train 사본마다 기준 궤적을 −J..J초 무작위로 밀기')
args = ap.parse_args()
NOISE_TRAIN = args.noise if args.noise is not None else C.NOISE_TRAIN

import tensorflow as tf  # noqa: E402

X, M = C.load()
SETS = C.load_sets()
tr_runs = list(M.index[M.split == 'train'])
va_runs = list(M.index[M.split == 'val'])
NORMAL_RUN = 'NORMAL_r01'


def build(arrs, runs, lo, den, sigmas, base, ref=None, jitter=0):
    xs, ys = [], []
    for r in runs:
        a = arrs[r]
        y = C.row_labels(M.loc[r], len(a))
        for s in sigmas:
            seed = C.noise_seed(r, s, base)
            d = int(np.random.default_rng(seed + 7).integers(-jitter, jitter + 1)) if jitter else 0
            w = C.windows(C.apply_ref(C.add_noise(a, s, seed), C.shift_ref(ref, d)), lo, den)
            keep = (np.arange(len(a)) >= C.W - 1) & (y >= 0)
            xs.append(w[keep]); ys.append(y[keep])
    return np.concatenate(xs).astype(np.float32), np.concatenate(ys)


def make_model(F2, seed):
    tf.keras.utils.set_random_seed(seed)
    L = tf.keras.layers
    inp = L.Input((C.W, F2))
    h = L.Conv1D(32, 3, activation='relu')(inp)
    h = L.Conv1D(32, 3, activation='relu')(h)
    h = L.GlobalAveragePooling1D()(h)
    h = L.Dense(20, activation='relu')(h)
    out = L.Dense(6, activation='softmax')(h)
    m = tf.keras.Model(inp, out)
    m.compile(optimizer=tf.keras.optimizers.Adam(1e-3), loss='sparse_categorical_crossentropy', metrics=['accuracy'])
    return m


def weights_of(model):
    convs = [l for l in model.layers if isinstance(l, tf.keras.layers.Conv1D)]
    dens = [l for l in model.layers if isinstance(l, tf.keras.layers.Dense)]
    g = lambda l: [w.astype(np.float64) for w in l.get_weights()]
    (c1k, c1b), (c2k, c2b), (d1k, d1b), (d2k, d2b) = map(g, convs + dens)
    return dict(c1k=c1k, c1b=c1b, c2k=c2k, c2b=c2b, d1k=d1k, d1b=d1b, d2k=d2k, d2b=d2b)


os.makedirs(os.path.join(C.WORK, 'models'), exist_ok=True)
os.makedirs(os.path.join(C.WORK, 'probs'), exist_ok=True)
log = []
for base_name in args.sets:
    vars_ = [v for v in SETS[base_name] if v not in args.drop]
    sname = base_name + ('-drop' if args.drop else '') + args.suffix
    arrs = C.run_arrays(X, vars_)
    ref = arrs[NORMAL_RUN].copy() if args.feat == 'resid' else None
    lo, den = C.fit_norm([C.apply_ref(arrs[r], ref) for r in tr_runs])
    t0 = time.time()
    xtr, ytr = build(arrs, tr_runs, lo, den, NOISE_TRAIN, base=1, ref=ref, jitter=args.jitter)
    if args.jitter:   # 지터 사본을 한 벌 더 (노이즈 수준별로 다른 이동량)
        x2, y2 = build(arrs, tr_runs, lo, den, NOISE_TRAIN, base=5, ref=ref, jitter=args.jitter)
        xtr, ytr = np.concatenate([xtr, x2]), np.concatenate([ytr, y2])
    xva, yva = build(arrs, va_runs, lo, den, [0.0], base=2, ref=ref)
    cnt = np.bincount(ytr, minlength=6)
    cw = {k: len(ytr) / (6 * cnt[k]) for k in range(6)}
    cw[0] *= args.normal_weight
    print(f'[{sname}] F={len(vars_)} train {xtr.shape} counts {cnt.tolist()} val {xva.shape} ({time.time()-t0:.0f}s)', flush=True)
    for seed in args.seeds:
        t0 = time.time()
        model = make_model(xtr.shape[2], seed)
        es = tf.keras.callbacks.EarlyStopping(monitor='val_loss', patience=args.patience, restore_best_weights=True)
        h = model.fit(xtr, ytr, validation_data=(xva, yva), epochs=args.epochs, batch_size=256,
                      class_weight=cw, callbacks=[es], verbose=0, shuffle=True)
        best = int(np.argmin(h.history['val_loss']))
        # 학습 곡선 (epoch별 train/val 손실·정확도)
        json.dump({k: [float(v) for v in vs] for k, vs in h.history.items()} | {'best_epoch': best + 1},
                  open(os.path.join(C.WORK, 'models', f'{sname}_s{seed}_hist.json'), 'w'))
        wts = weights_of(model)
        # numpy 추론 == Keras 확인
        sample = xva[:: max(1, len(xva) // 2000)]
        diff = float(np.abs(C.np_forward(wts, sample.astype(np.float64)) - model.predict(sample, verbose=0)).max())
        tag = f'{sname}_s{seed}'
        extra = {'ref': ref} if ref is not None else {}
        np.savez(os.path.join(C.WORK, 'models', f'{tag}.npz'), lo=lo, den=den, **extra, **wts)
        json.dump({'set': sname, 'seed': seed, 'variables': vars_, 'feat': args.feat, 'noise_train': NOISE_TRAIN,
                   'normal_weight': args.normal_weight,
                   'fit': {'optimizer': 'Adam', 'learning_rate': 1e-3, 'batch_size': 256, 'max_epochs': args.epochs,
                           'early_stopping': f'val_loss, patience {args.patience}, restore best weights',
                           'epochs_run': len(h.history['loss']), 'best_epoch': best + 1,
                           'val_loss': float(h.history['val_loss'][best]),
                           'val_accuracy': float(h.history['val_accuracy'][best]),
                           'train_windows': int(len(xtr)), 'val_windows': int(len(xva))}},
                  open(os.path.join(C.WORK, 'models', f'{tag}.json'), 'w'))
        # val 시나리오별 확률 (노이즈 0/1/2%, 독립 시드) + 정상 2%
        probs = {}
        for r in va_runs:
            for s in C.NOISE_EVAL:
                a = C.add_noise(arrs[r], s, C.noise_seed(r, s, base=3))
                probs[(r, s)] = C.np_forward(wts, C.windows(C.apply_ref(a, ref), lo, den))
        a = C.add_noise(arrs[NORMAL_RUN], 0.02, C.noise_seed(NORMAL_RUN, 0.02, base=4))
        probs[(NORMAL_RUN, 0.02)] = C.np_forward(wts, C.windows(C.apply_ref(a, ref), lo, den))
        pickle.dump(probs, open(os.path.join(C.WORK, 'probs', f'{tag}.pkl'), 'wb'))
        rec = dict(set=sname, seed=seed, n_vars=len(vars_), noise_train=NOISE_TRAIN, feat=args.feat,
                   normal_weight=args.normal_weight, jitter=args.jitter, epochs=len(h.history['loss']), best_epoch=best + 1,
                   val_loss=float(h.history['val_loss'][best]), val_acc=float(h.history['val_accuracy'][best]),
                   np_keras_maxdiff=diff, seconds=round(time.time() - t0, 1))
        print(rec, flush=True)
        log.append(rec)
        tf.keras.backend.clear_session()
json.dump(log, open(os.path.join(C.WORK, f'train_log_{"".join(args.sets)}{"-drop" if args.drop else ""}{args.suffix}.json'), 'w'), indent=1)
