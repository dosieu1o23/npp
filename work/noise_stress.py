# -*- coding: utf-8 -*-
"""노이즈 크기 스트레스: 공식 샘플 + val NORMAL_r02에 노이즈 0~5%(사본 10개)를 입혀 시드 앙상블로 판정.
사용: AOP_VER=v2 python noise_stress.py E-drop-n2w3 0.9 7 [--seeds 0 1 2]"""
import argparse, json, os
import numpy as np
import pandas as pd
import common as C

ap = argparse.ArgumentParser()
ap.add_argument('set'); ap.add_argument('p', type=float); ap.add_argument('N', type=int)
ap.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
args = ap.parse_args()
X, M = C.load()
ms = []
for k in args.seeds:
    z = np.load(os.path.join(C.WORK, 'models', f'{args.set}_s{k}.npz'))
    ms.append((dict(z), z['lo'], z['den'], C.ref_of(z), json.load(open(os.path.join(C.WORK, 'models', f'{args.set}_s{k}.json')))['variables']))
V = ms[0][4]
cases = {'sample_NORMAL': (C.contest.read_data(os.path.join(C.KIT, 'samples', 'sample_NORMAL.csv')), 'NORMAL', None),
         'sample_LTDN': (C.contest.read_data(os.path.join(C.KIT, 'samples', 'sample_LTDN.csv')), 'LTDN[LK]', 120),
         'NORMAL_r02': (X[X.run == 'NORMAL_r02'].reset_index(drop=True), 'NORMAL', None)}
rows = []
for name, (d, label, inj) in cases.items():
    end = C.contest.eval_end(label, inj, len(d))
    for sig in [0.0, 0.01, 0.02, 0.03, 0.05]:
        for k in (range(10) if sig > 0 else [0]):
            P = np.mean([C.np_forward(w, C.windows(C.apply_ref(C.add_noise(d[v].to_numpy(float), sig, 9000 + 31 * k + int(sig * 1000)), ref), lo, den))
                         for w, lo, den, ref, v in ms], axis=0)
            r = C.contest.score_scenario(label, inj, end, C.apply_rule(P, args.p, args.N))
            rows.append(dict(case=name, noise=sig, result=r['result'], points=r['points'], first=r['first']))
R = pd.DataFrame(rows)
pd.set_option('display.width', 250)
print(f'== {args.set} ens p={args.p} N={args.N}')
print(R.groupby(['case', 'noise']).agg(mean_pts=('points', 'mean'), results=('result', lambda s: dict(s.value_counts()))).to_string())
