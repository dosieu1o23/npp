# -*- coding: utf-8 -*-
"""6·7단계 공통: 데이터 읽기, 노이즈, 10초 창 특징, 라벨, numpy 추론, 확정 규칙, 채점."""
import json, os, sys
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VARSEL = os.path.join(ROOT, 'varsel')
# 데이터 버전: 환경변수 AOP_VER (기본 v1). v2 결과(models/probs/csv)는 work/v2/에 따로 쌓는다.
VER = os.environ.get('AOP_VER', 'v1')
SUF = '' if VER == 'v1' else '_' + VER
WORK = os.path.join(ROOT, 'work') if VER == 'v1' else os.path.join(ROOT, 'work', VER)
os.makedirs(WORK, exist_ok=True)
KIT = os.path.join(ROOT, 'kit', 'aop_contest_kit')
sys.path.insert(0, KIT)
import contest  # noqa: E402  (score_scenario, summarize, eval_end, LABELS)

LABELS = contest.LABELS
W = 10      # 창 길이(초)
LAG = 5     # 변화량 = 값 - 5초 전 값
NOISE_TRAIN = [0.0, 0.005, 0.01]   # train 증강
NOISE_EVAL = [0.0, 0.01, 0.02]     # val/test 채점


def load():
    X = pd.read_pickle(os.path.join(VARSEL, f'all_runs{SUF}.pkl'))
    m = pd.read_pickle(os.path.join(VARSEL, f'meta{SUF}.pkl'))
    return X, m


def load_sets():
    return json.load(open(os.path.join(VARSEL, f'sets_{VER}.json'), encoding='utf-8'))['sets']


def run_arrays(X, variables):
    """{run: (T, F) float64}. 행 t = t초 (load.py가 end_row까지 자름)."""
    return {r: g[variables].to_numpy(dtype=np.float64) for r, g in X.groupby('run', sort=False)}


def add_noise(a, sigma, seed):
    if sigma == 0:
        return a
    rng = np.random.default_rng(seed)
    return a * (1.0 + sigma * rng.standard_normal(a.shape))


def noise_seed(run, sigma, base):
    """시나리오·노이즈 수준마다 독립이면서 재현되는 시드."""
    h = sum((i + 1) * ord(c) for i, c in enumerate(run))
    return int(base * 1_000_003 + h * 101 + round(sigma * 10000))


# ---------------------------------------------------------------- 기준 정상 궤적 잔차 (v2 --feat resid)
def apply_ref(a, ref):
    """ref가 있으면 a(t) - ref(t). ref = train의 NORMAL_r01 원값(노이즈 없음). 경과 시간이 ref보다 길면 마지막 값 유지.
    평가 정상 궤적이 sample_NORMAL과 초 단위로 같다는 확인(2026-12-01)에 근거. 경과 시간 사용은 11/30 공지로 허용."""
    if ref is None:
        return a
    T = len(a)
    r = ref[:T] if T <= len(ref) else np.concatenate([ref, np.repeat(ref[-1:], T - len(ref), axis=0)], axis=0)
    return a - r


def shift_ref(ref, d):
    """기준 궤적을 d초 밀기 (d>0: 기준이 d초 앞선 시각 값). 끝은 처음/마지막 값 유지. 지터 증강용."""
    if ref is None or d == 0:
        return ref
    idx = np.clip(np.arange(len(ref)) + d, 0, len(ref) - 1)
    return ref[idx]


def ref_of(z):
    """저장된 npz에서 ref(없으면 None)."""
    return z['ref'] if 'ref' in getattr(z, 'files', z) else None


# ---------------------------------------------------------------- 정규화·특징
def fit_norm(arrays):
    """train 원본으로 변수별 min·max, 범위의 10% 여유. 범위 0이면 분모 1."""
    allv = np.concatenate(list(arrays), axis=0)
    mn, mx = allv.min(0), allv.max(0)
    rng = mx - mn
    lo = mn - 0.1 * rng
    den = 1.2 * rng
    den[rng == 0] = 1.0
    return lo, den


def features(a, lo, den):
    """(T, F) 원값 → (T, 2F) 정규화 [값, 값 - 5초 전 값]. 시작 전 값은 첫 값으로 채움."""
    pad = np.concatenate([np.repeat(a[:1], LAG, axis=0), a], axis=0)
    val = (a - lo) / den
    dlt = (a - pad[:-LAG]) / den
    return np.concatenate([val, dlt], axis=1)


def windows(a, lo, den):
    """(T, F) → (T, W, 2F). 창 끝 = t. 창 시작 전(음수 시각)은 첫 값(변화량 0)으로 채움."""
    f = features(a, lo, den)
    first = f[:1].copy()
    first[:, f.shape[1] // 2:] = 0.0
    fp = np.concatenate([np.repeat(first, W - 1, axis=0), f], axis=0)
    idx = np.arange(len(a))[:, None] + np.arange(W)[None, :]
    return fp[idx]


def row_labels(meta_row, T):
    """창 끝 시각별 학습 라벨. 0..5 = LABELS 인덱스, -1 = 학습 제외(주입 후 증상 전)."""
    y = np.zeros(T, dtype=np.int64)
    if meta_row.label == 'NORMAL':
        return y
    t = np.arange(T)
    k = LABELS.index(meta_row.label)
    y[(t >= meta_row.inject_row) & (t < meta_row.onset_row)] = -1
    y[t >= meta_row.onset_row] = k
    return y


# ---------------------------------------------------------------- numpy 추론 (제출용과 같은 계산)
def np_forward(wts, x):
    """x: (B, W, C). Conv1D(valid)×2 → GAP → Dense(relu) → Dense(softmax)."""
    def conv(h, k, b):
        L = h.shape[1] - k.shape[0] + 1
        out = b + sum(h[:, j:j + L, :] @ k[j] for j in range(k.shape[0]))
        return np.maximum(out, 0.0)
    wts = {k: v for k, v in wts.items() if k not in ('lo', 'den', 'ref')}
    h = conv(x, wts['c1k'], wts['c1b'])
    h = conv(h, wts['c2k'], wts['c2b'])
    h = h.mean(axis=1)
    h = np.maximum(h @ wts['d1k'] + wts['d1b'], 0.0)
    z = h @ wts['d2k'] + wts['d2b']
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


# ---------------------------------------------------------------- 확정 규칙·채점
def apply_rule(P, p, N):
    """P: (T, 6) 확률. 같은 고장 라벨이 확률 ≥ p로 N초 연속 1위 → 그 라벨 확정·유지."""
    top = P.argmax(1)
    ok = (top != 0) & (P[np.arange(len(P)), top] >= p)
    out = ['NORMAL'] * len(P)
    run, prev = 0, -1
    for t in range(len(P)):
        if ok[t]:
            run = run + 1 if top[t] == prev else 1
            prev = top[t]
        else:
            run, prev = 0, -1
        if run >= N:
            lab = LABELS[top[t]]
            out[t:] = [lab] * (len(P) - t)
            break
    return out


def contest_truth(meta_row, T):
    """정답표와 같게: inject = int(inject_row), end = int(end_row) → contest.eval_end."""
    if meta_row.label == 'NORMAL':
        inject = None
        end = contest.eval_end('NORMAL', None, T, int(meta_row.end_row))
    else:
        inject = int(float(meta_row.inject_row))
        end = contest.eval_end(meta_row.label, inject, T, int(float(meta_row.end_row)))
    return inject, end


def score(meta_row, judgments):
    inject, end = contest_truth(meta_row, len(judgments))
    return contest.score_scenario(meta_row.label, inject, end, judgments)
