# -*- coding: utf-8 -*-
"""정상 2% 사본 오경보 진단: 언제, 어떤 라벨이, 얼마나 길게 1위였는지. 사용: python normal_fa.py B 0 1 2"""
import os, pickle, sys
import numpy as np
import common as C

s, seeds = sys.argv[1], [int(x) for x in sys.argv[2:]]
for seed in seeds:
    P = pickle.load(open(os.path.join(C.WORK, 'probs', f'{s}_s{seed}.pkl'), 'rb'))[('NORMAL_r01', 0.02)]
    top = P.argmax(1)
    conf = P[np.arange(len(P)), top]
    nonnorm = np.where(top != 0)[0]
    # 같은 고장 라벨 연속 1위 최장 길이 (확률 조건별)
    def longest(pmin):
        best, run, prev, at = 0, 0, -1, None
        for t in range(30, len(P)):
            ok = top[t] != 0 and conf[t] >= pmin
            run = run + 1 if ok and top[t] == prev else (1 if ok else 0)
            prev = top[t] if ok else -1
            if run > best:
                best, at = run, (t, C.LABELS[top[t]])
        return best, at
    print(f'{s}_s{seed}: 고장 1위 {len(nonnorm)}/{len(P)}초, 라벨 {dict(zip(*np.unique([C.LABELS[k] for k in top[nonnorm]], return_counts=True)))}')
    print('   최장 연속(p≥0.6/0.8/0.9):', longest(0.6), longest(0.8), longest(0.9))
