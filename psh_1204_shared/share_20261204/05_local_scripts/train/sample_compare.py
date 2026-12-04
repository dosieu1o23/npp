# -*- coding: utf-8 -*-
"""샘플 정상 운전 vs 우리 데이터: 공통 변수 전체에서 초기 상태가 얼마나 다른지, 시간이 지나면 가까워지는지."""
import json, os
import numpy as np
import pandas as pd
import common as C

X, M = C.load()
d = C.contest.read_data(os.path.join(C.KIT, 'samples', 'sample_NORMAL.csv'))
common = [c for c in X.columns if c in d.columns and c not in ('run', 't', 'KCNTOMS')]
excl = set(open(os.path.join(C.ROOT, 'data', 'exclude_names.txt'), encoding='utf-8').read().split())
sets = C.load_sets()
nr = X[X.run == 'NORMAL_r01'][common].to_numpy(float)
sm = d[common].to_numpy(float)
t0 = X[X.t == 0][common].to_numpy(float)          # 90개 시나리오의 t=0
tr = X[X.run.isin(M.index[M.split == 'train'])][common].to_numpy(float)
lo, hi = tr.min(0), tr.max(0)
print(f'공통 변수 {len(common)}개 (우리 {X.shape[1]-2}, 샘플 {d.shape[1]})')
print(f'우리 90개 시나리오 t=0 값의 최대 상대 편차(중앙값): {np.median(np.ptp(t0, 0) / (np.abs(t0.mean(0)) + 1e-9)):.4f}')
rel = lambda a, b: np.abs(a - b) / (np.abs(b) + 1e-6)
for t in [0, 60, 200, 400]:
    r = rel(sm[t], nr[min(t, len(nr) - 1)])
    print(f't={t:3d}: 1% 넘게 다른 변수 {int((r > 0.01).sum())}개, 5% 넘게 {int((r > 0.05).sum())}개')
# 샘플 정상 값이 train 범위 밖인 변수 (세트 D 기준)
out = []
for v in sets['D']:
    i = common.index(v)
    smin, smax = sm[:, i].min(), sm[:, i].max()
    if smin < lo[i] or smax > hi[i]:
        out.append((v, round(smin, 3), round(smax, 3), round(lo[i], 3), round(hi[i], 3)))
print('\n세트 D 변수 중 샘플 정상 값이 train 범위 밖:', len(out))
print(pd.DataFrame(out, columns=['var', 'sample_min', 'sample_max', 'train_min', 'train_max']).to_string(index=False))
# 샘플이 우리 시나리오 중 어느 것과도 다른지 (t=0 거리)
r0 = rel(sm[0], t0.mean(0))
top = np.argsort(-r0)[:25]
print('\nt=0 차이 상위 25개 (모델 입력 제외 목록 여부 표시):')
print(pd.DataFrame({'var': [common[i] for i in top], 'sample': sm[0, top].round(3), 'ours': t0.mean(0)[top].round(3),
                    'rel': r0[top].round(3), 'excluded': [common[i] in excl for i in top]}).to_string(index=False))
