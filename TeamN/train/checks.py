# -*- coding: utf-8 -*-
"""3-6 점검(7단계): 고른 세트·(p, N)으로 1·2·3·5번. 4번(변수 2개 제외)은 train.py --drop + tune.py로 비교.
사용: python checks.py B --p 0.9 --N 10 --seeds 0 1 2
"""
import argparse, json, os
import numpy as np
import pandas as pd
import common as C

ap = argparse.ArgumentParser()
ap.add_argument('set')
ap.add_argument('--p', type=float, required=True)
ap.add_argument('--N', type=int, required=True)
ap.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
args = ap.parse_args()

X, M = C.load()
va_runs = list(M.index[M.split == 'val'])
NORMAL_RUN = 'NORMAL_r01'
S = pd.read_csv(os.path.join(C.WORK, 'tune_per_scenario.csv'))
S = S[(S.set == args.set) & (S.p == args.p) & (S.N == args.N) & S.seed.isin(args.seeds)]
out = {}

# 1. 노이즈 2% 정상 구간 오경보: val 주입 전 구간 + NORMAL_r01 2% 사본
fa = S[(S.noise == 0.02) & (S.result == '오경보')]
out['1_val_noise2_false_alarms'] = fa.groupby('seed').run.apply(list).to_dict()

# 2·5. 약한 AXBD(s003, s010), LTDN s015
pick = S[S.run.str.contains('AXBD_s003|AXBD_s010|LTDN_s015')]
out['2_5_weak'] = pick.pivot_table(index=['run', 'noise'], columns='seed',
                                   values='first', aggfunc='first').to_string()
res_tab = pick.pivot_table(index=['run', 'noise'], columns='seed', values='result', aggfunc='first')

# 3. 모든 값 ×1.02 (노이즈 0) + NORMAL_r01 ×1.02
shift_rows = []
for seed in args.seeds:
    tag = f'{args.set}_s{seed}'
    z = np.load(os.path.join(C.WORK, 'models', f'{tag}.npz'))
    wts = {k: z[k] for k in z.files if k not in ('lo', 'den', 'ref')}
    ref = C.ref_of(z)
    vars_ = json.load(open(os.path.join(C.WORK, 'models', f'{tag}.json')))['variables']
    arrs = C.run_arrays(X, vars_)
    for r in va_runs + [NORMAL_RUN]:
        P = C.np_forward(wts, C.windows(C.apply_ref(arrs[r] * 1.02, ref), z['lo'], z['den']))
        o = C.score(M.loc[r], C.apply_rule(P, args.p, args.N))
        shift_rows.append(dict(seed=seed, run=r, label=M.label[r], result=o['result'], first=o['first'],
                               first_label=o['first_label'], points=o['points']))
SH = pd.DataFrame(shift_rows)
SH.to_csv(os.path.join(C.WORK, f'check3_shift102_{args.set}.csv'), index=False)

pd.set_option('display.width', 250)
print(f'== 세트 {args.set}, p={args.p}, N={args.N}, 시드 {args.seeds}')
print('\n[1] 노이즈 2% val 오경보 시나리오(시드별):', out['1_val_noise2_false_alarms'])
g = pd.read_csv(os.path.join(C.WORK, 'tune_grid.csv'))
g = g[(g.set == args.set) & (g.p == args.p) & (g.N == args.N) & g.seed.isin(args.seeds)]
print('    NORMAL_r01 노이즈 2% 오경보(시드별):', g.groupby('seed').normal2_fa.max().to_dict())
print('\n[2·5] 첫 판정 시각(행) — 약한 AXBD, LTDN s015')
print(out['2_5_weak'])
print(res_tab.to_string())
print('\n[3] ×1.02 이동: 시드별 결과 수')
print(SH.groupby(['seed', 'result']).size().unstack(fill_value=0).to_string())
print('    시드별 총점(val 22개):', SH[SH.run != NORMAL_RUN].groupby('seed').points.sum().round(1).to_dict())
print('    NORMAL_r01 ×1.02:', SH[SH.run == NORMAL_RUN][['seed', 'result', 'first', 'first_label']].to_string(index=False))
