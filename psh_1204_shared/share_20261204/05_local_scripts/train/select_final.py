# -*- coding: utf-8 -*-
"""최종 후보 비교: 시드 앙상블(확률 평균)로 (p, N) 격자마다 val 총점 + 공식 샘플 점수 + 정상 오경보 수.
사용: AOP_VER=v2 python select_final.py E-drop-n2w3 E-drop-n2w6 [--seeds 0 1 2]
- val: train.py가 저장한 확률(노이즈 0/1/2%)의 시드 평균. NORMAL_r02(val의 유일한 정상 시나리오) 결과를 따로 셈.
- 샘플: sample_NORMAL·sample_LTDN × 노이즈 0%, 1%·2% 각 5개 사본, 기록 시작 0·10·30초 어긋남."""
import argparse, json, os, pickle
import numpy as np
import pandas as pd
import common as C

ap = argparse.ArgumentParser()
ap.add_argument('sets', nargs='+')
ap.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
args = ap.parse_args()
PS = [0.5, 0.6, 0.7, 0.8, 0.9]
NS = [3, 5, 7, 10, 15, 20, 25, 30]
_, M = C.load()
va = list(M.index[M.split == 'val'])
SAMP = os.path.join(C.KIT, 'samples')
LAB = {'sample_NORMAL': ('NORMAL', None), 'sample_LTDN': ('LTDN[LK]', 120)}
data = {n: C.contest.read_data(os.path.join(SAMP, n + '.csv')) for n in LAB}
rows = []
for s in args.sets:
    ps = [pickle.load(open(os.path.join(C.WORK, 'probs', f'{s}_s{k}.pkl'), 'rb')) for k in args.seeds]
    ens = {key: np.mean([p[key] for p in ps], axis=0) for key in ps[0]}
    ms = []
    for k in args.seeds:
        z = np.load(os.path.join(C.WORK, 'models', f'{s}_s{k}.npz'))
        ms.append((dict(z), z['lo'], z['den'], C.ref_of(z), json.load(open(os.path.join(C.WORK, 'models', f'{s}_s{k}.json')))['variables']))
    sp = []   # (name, label, inj, end, P)
    for off in [0, 10, 30]:
        for name, (label, inj0) in LAB.items():
            d = data[name].iloc[off:].reset_index(drop=True)
            inj = None if inj0 is None else inj0 - off
            end = C.contest.eval_end(label, inj, len(d))
            for sig in [0.0, 0.01, 0.02]:
                for k in (range(5) if sig > 0 else [0]):
                    P = np.mean([C.np_forward(w, C.windows(C.apply_ref(C.add_noise(d[v].to_numpy(float), sig, 777 + 13 * k + int(sig * 1000)), ref), lo, den))
                                 for w, lo, den, ref, v in ms], axis=0)
                    sp.append((off, name, sig, label, inj, end, P))
    for p in PS:
        for N in NS:
            vt, nfa, res = 0.0, 0, {}
            for sig in C.NOISE_EVAL:
                for r in va:
                    o = C.score(M.loc[r], C.apply_rule(ens[(r, sig)], p, N))
                    vt += o['points'] / len(C.NOISE_EVAL)
                    res[o['result']] = res.get(o['result'], 0) + 1
                    if M.label[r] == 'NORMAL' and o['result'] == '오경보':
                        nfa += 1
            n2 = C.score(M.loc['NORMAL_r01'], C.apply_rule(ens[('NORMAL_r01', 0.02)], p, N))['result'] == '오경보'
            S = pd.DataFrame([dict(off=o_, name=n_, sig=g_, pts=C.contest.score_scenario(l_, i_, e_, C.apply_rule(P_, p, N))['points'])
                              for o_, n_, g_, l_, i_, e_, P_ in sp])
            sm = S.groupby(['off', 'name', 'sig']).pts.mean().groupby(['off', 'name']).sum().unstack('name')
            rows.append(dict(set=s, p=p, N=N, val=round(vt, 2), val_fa=res.get('오경보', 0) / 3, val_mis=res.get('오진', 0) / 3,
                             val_miss=res.get('미탐지', 0) / 3, r02_fa=nfa, r01n2_fa=int(n2),
                             sNORM0=round(sm.loc[0, 'sample_NORMAL'], 2), sLTDN0=round(sm.loc[0, 'sample_LTDN'], 2),
                             sNORM10=round(sm.loc[10, 'sample_NORMAL'], 2), sNORM30=round(sm.loc[30, 'sample_NORMAL'], 2)))
R = pd.DataFrame(rows)
R['score'] = R.val + R.sNORM0 + R.sLTDN0 + R.sNORM10 + R.sNORM30
R.to_csv(os.path.join(C.WORK, 'select_final.csv'), index=False)
pd.set_option('display.width', 250)
print('val 최대', 15 * len(va), '/ 샘플: sNORM 최대 0(노이즈 0/1/2% 합), sLTDN 최대 45')
print(R.sort_values('score', ascending=False).head(25).to_string(index=False))
