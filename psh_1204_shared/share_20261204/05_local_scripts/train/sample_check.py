# -*- coding: utf-8 -*-
"""11/30 키트 샘플 2개 확인: 시작 시점(KCNTOMS), 노이즈 크기, 우리 데이터와 값 비교, 세트 B 모델 결과.
사용: python sample_check.py B 0.6 10"""
import json, os, sys
import numpy as np
import pandas as pd
import common as C

s, p, N = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
SAMP = os.path.join(C.KIT, 'samples')
X, M = C.load()
nr = X[X.run == 'NORMAL_r01']
vars_ = json.load(open(os.path.join(C.WORK, 'models', f'{s}_s0.json')))['variables']
pd.set_option('display.width', 250)
for name in ['sample_NORMAL', 'sample_LTDN']:
    d = C.contest.read_data(os.path.join(SAMP, name + '.csv'))
    print(f'== {name}: {d.shape}')
    for c in ['KCNTOMS', 'KRXTRIP', 'KSWO115', 'KSWO228', 'KMALFU']:
        if c in d.columns:
            v = d[c].to_numpy()
            print(f'   {c}: 처음 {v[0]}, 끝 {v[-1]}, 바뀐 행 {np.flatnonzero(np.diff(v) != 0)[:5].tolist()}')
    # 노이즈 추정: 1초 차분의 상대 크기 (정상 구간 앞 60행)
    a = d[vars_].to_numpy(float)[:60]
    b = nr[vars_].to_numpy(float)[:60]
    rel = lambda z: np.median(np.abs(np.diff(z, axis=0)) / (np.abs(z[1:]) + 1e-9), axis=0)
    tab = pd.DataFrame({'sample_t0': a[0], 'ours_t0': b[0], 'ratio': a[0] / np.where(b[0] == 0, np.nan, b[0]),
                        'sample_diff_rel': rel(a), 'ours_diff_rel': rel(b)}, index=vars_)
    print(tab.round(4).to_string())
# 모델 판정
lab = {'sample_NORMAL': ('NORMAL', None), 'sample_LTDN': ('LTDN[LK]', 120)}
for seed in [0, 1, 2]:
    z = np.load(os.path.join(C.WORK, 'models', f'{s}_s{seed}.npz'))
    wts = {k: z[k] for k in z.files if k not in ('lo', 'den')}
    for name, (label, inj) in lab.items():
        d = C.contest.read_data(os.path.join(SAMP, name + '.csv'))
        P = C.np_forward(wts, C.windows(d[vars_].to_numpy(float), z['lo'], z['den']))
        j = C.apply_rule(P, p, N)
        end = C.contest.eval_end(label, inj, len(d))
        r = C.contest.score_scenario(label, inj, end, j)
        top = P.argmax(1)
        print(f'{s}_s{seed} {name}: {r["result"]} 첫 판정 {r["first"]} {r["first_label"]} {r["points"]:+.2f}  '
              f'(고장 1위 {int((top != 0).sum())}/{len(P)}초)')
