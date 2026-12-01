"""2단계: 상수 제거, |r|>0.98 중복 제거, 노이즈 이하 변화·드리프트 변수 표시.
입력: keep 목록(없으면 CLAUDE.md에 이름이 나온 제외 변수만 뺀 임시 목록)."""
import os, sys, numpy as np, pandas as pd
VER = os.environ.get('AOP_VER', 'v1'); SUF = '' if VER == 'v1' else '_' + VER
X = pd.read_pickle(f'all_runs{SUF}.pkl'); m = pd.read_pickle(f'meta{SUF}.pkl')
meta_cols = ['run', 't']
allv = [c for c in X.columns if c not in meta_cols]
L = open('../data/exclude_names.txt').read().split('\n')
drop = set(L[0].split()[1:]) | set(L[1].split()[1:])      # exclude 190 + review 24 (팀 결정 전까지 제외)
keep = [v for v in allv if v not in drop]; src = 'v1' if VER == 'v1' else VER   # 출력: filter_v1_v1.csv / filter_v1_v2.csv
print('keep source:', src, len(keep))
tr_runs = set(m.index[m.split == 'train'])
T = X[X.run.isin(tr_runs)]
V = T[keep].astype(float)
rng = V.max() - V.min()
const = rng[rng <= 0.011].index.tolist()          # 기록 정밀도 0.01 이하 = 상수
live = [v for v in keep if v not in const]
scale = V[live].abs().mean().replace(0, np.nan)
rel = (rng[live] / scale).fillna(np.inf)
tiny = rel[rel < 0.01].index.tolist()             # 학습 데이터 전체 변화폭 < 평균의 1% → 노이즈 1%에 묻힘
# 드리프트: 정상 운전(NORMAL_r01 + 모든 train 주입 전 구간) 안의 변화폭 / train 전체 변화폭
pre = T[(T.run == 'NORMAL_r01') | (T.t < T.run.map(m.inject_row))]
nrng = pre[live].astype(float).max() - pre[live].astype(float).min()
drift_ratio = (nrng / rng[live]).fillna(0)
drift = drift_ratio[(drift_ratio > 0.5) & (nrng / scale > 0.01)].sort_values(ascending=False)
# 중복 제거 (train 행 기준 |r| > 0.98). 순서: ZINST 계측기 우선 → 이름순 (실제 지시값을 남기기 위해)
cand = [v for v in live if v not in tiny]
cand = sorted(cand, key=lambda v: (not v.startswith('ZINST'), v))
C = V[cand].corr().abs().values
dropped, kept_dup = {}, []
alive = np.ones(len(cand), bool)
for i in range(len(cand)):
    if not alive[i]: continue
    kept_dup.append(cand[i])
    for j in range(i + 1, len(cand)):
        if alive[j] and C[i, j] > 0.98:
            alive[j] = False; dropped[cand[j]] = cand[i]
out = pd.DataFrame({'var': keep})
out['status'] = np.select([out['var'].isin(const), out['var'].isin(tiny), out['var'].isin(list(dropped))],
                          ['const', 'tiny_change', 'duplicate'], 'pass')
out['dup_of'] = out['var'].map(dropped)
out['rel_range'] = out['var'].map(rel).round(4)
out['drift_ratio'] = out['var'].map(drift_ratio).round(3)
out['drift_flag'] = out['var'].isin(drift.index)
out.to_csv(f'filter_v1_{src}.csv', index=False)
print(out.status.value_counts().to_dict(), 'drift flagged (pass only):', int((out.drift_flag & (out.status == 'pass')).sum()))
print('top drift:', drift.head(15).round(2).to_dict())
