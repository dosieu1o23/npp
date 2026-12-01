# -*- coding: utf-8 -*-
"""공식 샘플 2개(sample_NORMAL, sample_LTDN 주입 120초)로 모델 채점. 원본 + 노이즈 1%·2% 사본(각 5개 시드).
사용: AOP_VER=v2 python sample_eval.py E-r 0.7 10 [--seeds 0 1 2] [--ens] [--offset 0 10 30]
  --ens: 시드 모델들의 확률 평균으로도 채점
  --offset k: 샘플 앞 k초를 잘라 '기록 시작이 k초 늦은' 경우를 흉내 (잔차 입력의 시간 정렬 위험 점검)"""
import argparse, json, os
import numpy as np
import pandas as pd
import common as C

ap = argparse.ArgumentParser()
ap.add_argument('set'); ap.add_argument('p', type=float); ap.add_argument('N', type=int)
ap.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
ap.add_argument('--ens', action='store_true')
ap.add_argument('--offset', nargs='+', type=int, default=[0])
ap.add_argument('--quiet', action='store_true')
args = ap.parse_args()

SAMP = os.path.join(C.KIT, 'samples')
LAB = {'sample_NORMAL': ('NORMAL', None), 'sample_LTDN': ('LTDN[LK]', 120)}
data = {n: C.contest.read_data(os.path.join(SAMP, n + '.csv')) for n in LAB}
models = {}
for seed in args.seeds:
    tag = f'{args.set}_s{seed}'
    z = np.load(os.path.join(C.WORK, 'models', f'{tag}.npz'))
    models[seed] = ({k: z[k] for k in z.files}, z['lo'], z['den'], C.ref_of(z),
                    json.load(open(os.path.join(C.WORK, 'models', f'{tag}.json')))['variables'])

rows = []
for off in args.offset:
    for name, (label, inj0) in LAB.items():
        d = data[name].iloc[off:].reset_index(drop=True)
        inj = None if inj0 is None else inj0 - off
        end = C.contest.eval_end(label, inj, len(d))
        for sig in [0.0, 0.01, 0.02]:
            for k in (range(5) if sig > 0 else [0]):
                Ps = {}
                for seed, (wts, lo, den, ref, vars_) in models.items():
                    a = C.add_noise(d[vars_].to_numpy(float), sig, 777 + 13 * k + int(sig * 1000))
                    Ps[seed] = C.np_forward(wts, C.windows(C.apply_ref(a, ref), lo, den))
                if args.ens:
                    Ps['ens'] = np.mean([Ps[s] for s in models], axis=0)
                for seed, P in Ps.items():
                    r = C.contest.score_scenario(label, inj, end, C.apply_rule(P, args.p, args.N))
                    rows.append(dict(offset=off, sample=name, noise=sig, k=k, model=seed, result=r['result'],
                                     first=r['first'], first_label=r['first_label'], points=r['points']))
R = pd.DataFrame(rows)
pd.set_option('display.width', 250)
print(f'== {args.set} p={args.p} N={args.N}')
if not args.quiet:
    print(R.groupby(['offset', 'sample', 'noise', 'model']).agg(points=('points', 'mean'),
          results=('result', lambda s: ','.join(sorted(set(s)))),
          first=('first', lambda s: ','.join(str(x) for x in s))).to_string())
print('총점(오프셋별, 샘플 2 × 노이즈 0/1/2% 평균 합, 모델별, 최대 15):')
print(R.groupby(['offset', 'model', 'sample', 'noise']).points.mean().groupby(['offset', 'model']).sum()
      .unstack('model').round(2).to_string())
