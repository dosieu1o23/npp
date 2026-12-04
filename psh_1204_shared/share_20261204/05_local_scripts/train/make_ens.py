# -*- coding: utf-8 -*-
"""시드 모델들의 val 확률을 평균해 앙상블 '시드 9'로 저장 → tune.py <set> --seeds 9 로 채점.
사용: AOP_VER=v2 python make_ens.py B B-n2 [--seeds 0 1 2]"""
import argparse, os, pickle
import numpy as np
import common as C

ap = argparse.ArgumentParser()
ap.add_argument('sets', nargs='+')
ap.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
args = ap.parse_args()
for s in args.sets:
    ps = [pickle.load(open(os.path.join(C.WORK, 'probs', f'{s}_s{k}.pkl'), 'rb')) for k in args.seeds]
    ens = {key: np.mean([p[key] for p in ps], axis=0) for key in ps[0]}
    pickle.dump(ens, open(os.path.join(C.WORK, 'probs', f'{s}_s9.pkl'), 'wb'))
    print(s, 'ens of', args.seeds, '→', f'{s}_s9.pkl', len(ens))
