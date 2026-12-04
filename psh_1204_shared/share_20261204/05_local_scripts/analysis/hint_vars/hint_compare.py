# -*- coding: utf-8 -*-
"""힌트 변수(제외했던 고장 명령·내부 유량)를 넣으면 성능이 오르는지 비교.
최종 모델(final_pipeline/3_training/train.py)과 같은 데이터·특징·구조·학습 설정을 numpy로 다시 구현했다.
(이 PC는 TensorFlow·pandas DLL이 애플리케이션 제어 정책에 막혀 있음)
  - 데이터: data/runs_v2, metadata_v2.csv, split_v2.csv (train 58 / val 23, test는 열지 않음)
  - 특징: 10초 창 × [정규화 값, 5초 변화량], 노이즈 증강 0/0.5/1/2 %, NORMAL 가중치 ×3
  - 모델: Conv1D 32(k3) → Conv1D 32(k3) → GAP → Dense 20 → Dense 6, Adam 1e-3, 배치 256, 조기 종료 15
  - 채점: 시드 3개 확률 평균 → 확정 규칙 (p, N) → contest.score_scenario, val × 노이즈 0/1/2 %
사용: python -I hint_compare.py <aop_local 폴더> <출력 폴더> [세트 이름 ...]
"""
import csv, json, os, sys, time
import numpy as np

ROOT, OUT = sys.argv[1], sys.argv[2]
ONLY = sys.argv[3:]
sys.path.insert(0, os.path.join(ROOT, 'kit', 'aop_contest_kit'))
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


# ------------------------------------------------------------------ numpy CNN (Keras와 같은 구조·초기화)
def glorot(rng, shape, fan_in, fan_out):
    lim = np.sqrt(6.0 / (fan_in + fan_out))
    return rng.uniform(-lim, lim, shape).astype(np.float32)


def init(C2, seed):
    r = np.random.default_rng(seed)
    return {'c1k': glorot(r, (3, C2, 32), 3 * C2, 3 * 32), 'c1b': np.zeros(32, np.float32),
            'c2k': glorot(r, (3, 32, 32), 96, 96), 'c2b': np.zeros(32, np.float32),
            'd1k': glorot(r, (32, 20), 32, 20), 'd1b': np.zeros(20, np.float32),
            'd2k': glorot(r, (20, 6), 20, 6), 'd2b': np.zeros(6, np.float32)}


def im2col(h):  # (B, L, C) → (B, L-2, 3C), j-major (Keras 커널 (3, C, out)을 reshape한 순서와 같음)
    L = h.shape[1] - 2
    return np.concatenate([h[:, j:j + L] for j in range(3)], axis=2)


def forward(p, x, keep=False):
    X1 = im2col(x); H1 = np.maximum(X1 @ p['c1k'].reshape(-1, 32) + p['c1b'], 0)
    X2 = im2col(H1); H2 = np.maximum(X2 @ p['c2k'].reshape(-1, 32) + p['c2b'], 0)
    g = H2.mean(1); D = np.maximum(g @ p['d1k'] + p['d1b'], 0)
    z = D @ p['d2k'] + p['d2b']; z = z - z.max(1, keepdims=True); e = np.exp(z); P = e / e.sum(1, keepdims=True)
    return (P, (X1, H1, X2, H2, g, D)) if keep else P


def backward(p, cache, P, y, w):
    X1, H1, X2, H2, g, D = cache; B = len(y)
    dz = P.copy(); dz[np.arange(B), y] -= 1; dz *= (w / B)[:, None]
    gr = {'d2k': D.T @ dz, 'd2b': dz.sum(0)}
    dD = (dz @ p['d2k'].T) * (D > 0)
    gr['d1k'] = g.T @ dD; gr['d1b'] = dD.sum(0)
    dH2 = np.repeat(((dD @ p['d1k'].T) / H2.shape[1])[:, None, :], H2.shape[1], 1) * (H2 > 0)
    gr['c2k'] = (X2.reshape(-1, X2.shape[2]).T @ dH2.reshape(-1, 32)).reshape(p['c2k'].shape); gr['c2b'] = dH2.sum((0, 1))
    dX2 = dH2 @ p['c2k'].reshape(-1, 32).T
    dH1 = np.zeros_like(H1)
    for j in range(3):
        dH1[:, j:j + dH2.shape[1]] += dX2[:, :, j * 32:(j + 1) * 32]
    dH1 *= (H1 > 0)
    gr['c1k'] = (X1.reshape(-1, X1.shape[2]).T @ dH1.reshape(-1, 32)).reshape(p['c1k'].shape); gr['c1b'] = dH1.sum((0, 1))
    return gr


def ce(P, y):
    return float(-np.log(np.clip(P[np.arange(len(y)), y], 1e-7, 1)).mean())


def train(xtr, ytr, xva, yva, cw, seed, epochs=200, patience=15, bs=256):
    p = init(xtr.shape[2], seed); m = {k: np.zeros_like(v) for k, v in p.items()}; v2 = {k: np.zeros_like(v) for k, v in p.items()}
    b1, b2, lr, eps, step = 0.9, 0.999, 1e-3, 1e-7, 0
    rng = np.random.default_rng(seed + 100)
    wtr = cw[ytr].astype(np.float32)
    best, best_p, best_ep, wait, hist = np.inf, None, 0, 0, []
    for ep in range(epochs):
        order = rng.permutation(len(xtr))
        for i in range(0, len(order), bs):
            b = order[i:i + bs]
            P, cache = forward(p, xtr[b], keep=True)
            gr = backward(p, cache, P, ytr[b], wtr[b]); step += 1
            for k in p:
                m[k] = b1 * m[k] + (1 - b1) * gr[k]; v2[k] = b2 * v2[k] + (1 - b2) * gr[k] ** 2
                a = lr * np.sqrt(1 - b2 ** step) / (1 - b1 ** step)
                p[k] -= (a * m[k] / (np.sqrt(v2[k]) + eps)).astype(np.float32)
        Pv = forward(p, xva); vl = ce(Pv, yva); va = float((Pv.argmax(1) == yva).mean())
        hist.append((vl, va))
        if vl < best:
            best, best_p, best_ep, wait = vl, {k: v.copy() for k, v in p.items()}, ep + 1, 0
        else:
            wait += 1
            if wait >= patience:
                break
    return best_p, {'epochs': len(hist), 'best_epoch': best_ep, 'val_loss': best, 'val_acc': hist[best_ep - 1][1]}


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
        np.savez(os.path.join(OUT, f'{sname}_s{seed}.npz'), lo=lo, den=den, **p)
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
