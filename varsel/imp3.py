"""3·4단계: 고장별 one-vs-rest Extra Trees 중요도, 변수 수준 RFECV, 상위 k, 평균 이상.
특성 = 값 + 5초 변화량, 0.5%·1% 곱셈 노이즈 사본 추가. 교차검증은 시나리오 단위 GroupKFold."""
import os, sys, json, numpy as np, pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import balanced_accuracy_score
SRC = sys.argv[1]                      # filter_v1_<src>.csv
WIN = 60
rng = np.random.default_rng(20261129)
VER = os.environ.get('AOP_VER', 'v1'); SUF = '' if VER == 'v1' else '_' + VER
X = pd.read_pickle(f'all_runs{SUF}.pkl'); m = pd.read_pickle(f'meta{SUF}.pkl')
f = pd.read_csv(SRC)
cand = f[f.status == 'pass']['var'].tolist()
AOPS = ['POSRV[VO]', 'AXBD[LK]', 'LTDN[LK]', 'LTHX[LK]', 'TCS[VC]']

def rows_for(split):
    """(run, t, label) 표: 정상 = NORMAL_r01 30초~ + 각 시나리오 주입 전(30초~),
    고장 = 증상 시작(onset_noise1)부터 주입+60초까지."""
    out = []
    for run, r in m[m.split == split].iterrows():
        n = int(X[X.run == run].t.max()) + 1
        if r.label == 'NORMAL':
            out += [(run, t, 'NORMAL') for t in range(30, n)]; continue
        inj = int(np.floor(r.inject_row)); on = int(np.ceil(max(r.onset_row, r.inject_row)))
        out += [(run, t, 'NORMAL') for t in range(30, inj)]
        out += [(run, t, r.label) for t in range(on, min(inj + WIN, n - 1) + 1)]
    return pd.DataFrame(out, columns=['run', 't', 'y'])

def features(idx, noise):
    """idx의 각 (run,t)에 대해 [값, 값 − 5초 전 값]. 노이즈는 시나리오 전체에 먼저 입힌다."""
    feats, ys, groups = [], [], []
    for run, g in idx.groupby('run'):
        raw = X[X.run == run][cand].to_numpy(float)
        if noise > 0:
            raw = raw * (1 + rng.normal(0, noise, raw.shape))
        lag = np.vstack([np.repeat(raw[:1], 5, 0), raw])[:len(raw)]
        F = np.hstack([raw, raw - lag])
        feats.append(F[g.t.to_numpy()]); ys += g.y.tolist(); groups += [run] * len(g)
    return np.vstack(feats), np.array(ys), np.array(groups)

tr = rows_for('train'); va = rows_for('val')
parts = [features(tr, s) for s in (0.0, 0.005, 0.01)]
Ftr = np.vstack([p[0] for p in parts]); ytr = np.concatenate([p[1] for p in parts]); gtr = np.concatenate([p[2] for p in parts])
Fva, yva, _ = features(va, 0.01)
print('train rows', Ftr.shape, 'val rows', Fva.shape, pd.Series(ytr).value_counts().to_dict())
nv = len(cand)

def var_cols(vs):
    ix = [cand.index(v) for v in vs]; return ix + [i + nv for i in ix]

def et(n=200, seed=0):
    return ExtraTreesClassifier(n_estimators=n, criterion='gini', max_features='sqrt', n_jobs=-1,
                                class_weight='balanced', random_state=seed, min_samples_leaf=2)

def cv_score(vs, yb, n=60):
    cols = var_cols(vs); s = []
    for a, b in GroupKFold(5).split(Ftr, yb, gtr):
        clf = et(n).fit(Ftr[a][:, cols], yb[a]); s.append(balanced_accuracy_score(yb[b], clf.predict(Ftr[b][:, cols])))
    return float(np.mean(s))

res = {}
for aop in AOPS:
    yb = (ytr == aop).astype(int); yvb = (yva == aop).astype(int)
    clf = et().fit(Ftr, yb)
    imp = pd.Series(clf.feature_importances_[:nv] + clf.feature_importances_[nv:], index=cand).sort_values(ascending=False)
    # 변수 수준 RFECV: 30개 이상이면 20%씩, 그 아래는 1개씩 제거. 최소 1개.
    cur = imp.index.tolist(); curve = []
    while True:
        curve.append((len(cur), cv_score(cur, yb)))
        if len(cur) == 1: break
        sub = et(60).fit(Ftr[:, var_cols(cur)], yb)
        k = len(cur); vi = sub.feature_importances_[:k] + sub.feature_importances_[k:]
        order = [cur[i] for i in np.argsort(-vi)]
        cur = order[:max(1, int(k * 0.8))] if k > 30 else order[:-1]
    best_score = max(s for _, s in curve)
    best_n = min(n for n, s in curve if s >= best_score - 0.002)   # 최고점 0.002 안에서 가장 작은 개수
    lists = {'rfecv': imp.index[:best_n].tolist(), 'top10': imp.index[:10].tolist(),
             'top20': imp.index[:20].tolist(), 'top50': imp.index[:50].tolist(),
             'mean': imp[imp >= imp.mean()].index.tolist()}
    val = {}
    for name, vs in lists.items():
        c = et(200).fit(Ftr[:, var_cols(vs)], yb)
        val[name] = (len(vs), round(balanced_accuracy_score(yvb, c.predict(Fva[:, var_cols(vs)])), 4))
    res[aop] = {'importance': imp.round(5).to_dict(), 'curve': curve, 'rfecv_n': best_n, 'lists': lists, 'val': val}
    print(aop, 'rfecv_n', best_n, 'val', val, 'top5', imp.index[:5].tolist(), flush=True)
json.dump(res, open(SRC.replace('filter_', 'imp_').replace('.csv', '.json'), 'w'), ensure_ascii=False, indent=1)
