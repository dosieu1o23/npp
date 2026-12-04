# -*- coding: utf-8 -*-
"""3-4·3-5: 확정 규칙 (p, N) 튜닝과 세트 선택. val 22개 × 노이즈 0/1/2%, contest.score_scenario로 채점.
사용: python tune.py A B C D --seeds 0 1 2
"""
import argparse, os, pickle
import numpy as np
import pandas as pd
import common as C

ap = argparse.ArgumentParser()
ap.add_argument('sets', nargs='+')
ap.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
args = ap.parse_args()

PS = [0.5, 0.6, 0.7, 0.8, 0.9]
NS = [1, 2, 3, 5, 7, 10] if C.VER == 'v1' else [1, 2, 3, 5, 7, 10, 15, 20]   # v2: v1에서 최적 N이 격자 끝(10)이라 넓힘
_, M = C.load()
va_runs = list(M.index[M.split == 'val'])
NORMAL_RUN = 'NORMAL_r01'

rows, per_scen = [], []
for s in args.sets:
    for seed in args.seeds:
        probs = pickle.load(open(os.path.join(C.WORK, 'probs', f'{s}_s{seed}.pkl'), 'rb'))
        for p in PS:
            for N in NS:
                # 정상 2% 사본 오경보 (30초 이후 NORMAL이 아닌 판정이 하나라도 있으면)
                jn = C.apply_rule(probs[(NORMAL_RUN, 0.02)], p, N)
                nfa = C.score(M.loc[NORMAL_RUN], jn)['result'] == '오경보'
                for sig in C.NOISE_EVAL:
                    res = []
                    for r in va_runs:
                        out = C.score(M.loc[r], C.apply_rule(probs[(r, sig)], p, N))
                        res.append(out)
                        per_scen.append(dict(set=s, seed=seed, p=p, N=N, noise=sig, run=r, label=M.label[r],
                                             result=out['result'], first=out['first'], first_label=out['first_label'],
                                             delay=out['delay'], points=out['points']))
                    sm = C.contest.summarize(res, [0.0])
                    d = [x['delay'] for x in res if x['result'] == '정답']
                    rows.append(dict(set=s, seed=seed, p=p, N=N, noise=sig, total=sm['total'],
                                     correct=sm['counts']['정답'], misdiag=sm['counts']['오진'],
                                     false_alarm=sm['counts']['오경보'], missed=sm['counts']['미탐지'],
                                     mean_delay=np.mean(d) if d else np.nan, hold=sm['hold'], normal2_fa=int(nfa)))

R = pd.DataFrame(rows)
S = pd.DataFrame(per_scen)
R.to_csv(os.path.join(C.WORK, 'tune_grid.csv'), index=False)
S.to_csv(os.path.join(C.WORK, 'tune_per_scenario.csv'), index=False)

# 세트·(p,N)별: 노이즈 평균 → 시드 평균·편차
g = R.groupby(['set', 'p', 'N', 'seed']).agg(total=('total', 'mean'), correct=('correct', 'mean'),
                                              misdiag=('misdiag', 'mean'), false_alarm=('false_alarm', 'mean'),
                                              missed=('missed', 'mean'), mean_delay=('mean_delay', 'mean'),
                                              normal2_fa=('normal2_fa', 'max')).reset_index()
agg = g.groupby(['set', 'p', 'N']).agg(total=('total', 'mean'), total_sd=('total', 'std'),
                                       correct=('correct', 'mean'), misdiag=('misdiag', 'mean'),
                                       false_alarm=('false_alarm', 'mean'), missed=('missed', 'mean'),
                                       mean_delay=('mean_delay', 'mean'), normal2_fa=('normal2_fa', 'sum')).reset_index()
agg.to_csv(os.path.join(C.WORK, 'tune_summary.csv'), index=False)
best = agg.loc[agg.groupby('set').total.idxmax()].copy()
best['per_scenario'] = best.total / len(va_runs)
pd.set_option('display.width', 250)
print(f'val {len(va_runs)}개, 노이즈 {C.NOISE_EVAL} 평균, 시드 {args.seeds} 평균 (최대 {15*len(va_runs)}점)')
print(best.round(2).to_string(index=False))
print('\n세트별 상위 5개 (p, N)')
for s in args.sets:
    print(agg[agg.set == s].sort_values('total', ascending=False).head(5).round(2).to_string(index=False))
