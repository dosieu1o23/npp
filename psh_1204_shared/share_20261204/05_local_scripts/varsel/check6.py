"""세트 A~D 참고용 점검: 6클래스 Extra Trees(1D-CNN 아님)로 val 평가. 1D-CNN 비교 전 감 잡기용."""
import json, numpy as np, pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import balanced_accuracy_score
X = pd.read_pickle('all_runs.pkl'); m = pd.read_pickle('meta.pkl')
S = json.load(open('sets_v1.json'))['sets']
rng = np.random.default_rng(7)
def build(split, noise, vs):
    F, Y, R, T = [], [], [], []
    for run, r in m[m.split == split].iterrows():
        d = X[X.run == run]; raw = d[vs].to_numpy(float)
        if noise: raw = raw * (1 + rng.normal(0, noise, raw.shape))
        lag = np.vstack([np.repeat(raw[:1], 5, 0), raw])[:len(raw)]
        Fe = np.hstack([raw, raw - lag]); n = len(raw)
        if r.label == 'NORMAL': idx, y = range(30, n), ['NORMAL'] * (n - 30)
        else:
            inj = int(np.floor(r.inject_row)); on = int(np.ceil(max(r.onset_row, r.inject_row)))
            pre = list(range(30, inj)); post = list(range(on, min(inj + 60, n - 1) + 1))
            idx = pre + post; y = ['NORMAL'] * len(pre) + [r.label] * len(post)
        F.append(Fe[list(idx)]); Y += y; R += [run] * len(y)
    return np.vstack(F), np.array(Y)
rows = []
for k, vs in S.items():
    parts = [build('train', s, vs) for s in (0, 0.005, 0.01)]
    clf = ExtraTreesClassifier(300, max_features='sqrt', class_weight='balanced', min_samples_leaf=2, n_jobs=-1, random_state=0)
    clf.fit(np.vstack([p[0] for p in parts]), np.concatenate([p[1] for p in parts]))
    for nz in (0.01, 0.02):
        Fv, yv = build('val', nz, vs); p = clf.predict(Fv)
        fp = ((yv == 'NORMAL') & (p != 'NORMAL')).mean() / (yv == 'NORMAL').mean()
        rows.append({'set': k, 'n_vars': len(vs), 'val_noise': f'{nz:.0%}', 'balanced_acc': round(balanced_accuracy_score(yv, p), 3),
                     'normal_rows_flagged': f'{fp:.2%}'})
print(pd.DataFrame(rows).to_string(index=False))
pd.DataFrame(rows).to_csv('check6_v1.csv', index=False)
