# -*- coding: utf-8 -*-
"""힌트 모델 강건성: val 시나리오의 힌트 변수 11개를 정상 궤적(NORMAL_r01 같은 행)으로 바꿔 채점.
= 평가에서 힌트 변수가 우리 데이터처럼 움직이지 않는 경우. 사용: python -I freeze_check.py <aop_local> <out>"""
import sys, os, numpy as np
from collections import defaultdict
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hint_compare.py'), encoding='utf-8').read()
src = src[:src.index('GRID = ')]
sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2], 'base31+hint']
RAW_ALL = None
g = {'__name__': 'x'}; exec(src.replace("if split.get(n) in ('train', 'val')", "if split.get(n) in ('train', 'val')"), g)
vars_ = g['SETS']['base31+hint']; col = [g['ALLV'].index(v) for v in vars_]
hidx = [vars_.index(v) for v in g['HINT_ALL']]
models = []
for s in g['SEEDS']:
    z = np.load(os.path.join(sys.argv[2], f'base31+hint_s{s}.npz')); models.append({k: z[k] for k in z.files}); lo, den = z['lo'], z['den']
ref = g['RAW']['NORMAL_r01'][:, col]
for P, N in [(0.9, 15), (0.9, 7)]:
    tot = defaultdict(float); res = defaultdict(lambda: defaultdict(int)); dl = defaultdict(list)
    for n in g['VA']:
        a = g['RAW'][n][:, col].copy(); T = len(a)
        r = ref[:T] if T <= len(ref) else np.concatenate([ref, np.repeat(ref[-1:], T - len(ref), 0)])
        a[:, hidx] = r[:, hidx]
        for s in g['NOISE_EVAL']:
            x = g['windows'](g['add_noise'](a, s, g['noise_seed'](n, s, 3)), lo, den).astype(np.float32)
            pr = np.mean([g['forward']({k: v for k, v in m.items() if k not in ('lo', 'den')}, x) for m in models], 0)
            sc = g['score'](g['meta'][n], g['apply_rule'](pr, P, N)); lab = g['meta'][n]['label']
            tot[lab] += sc['points'] / 3; res[lab][sc['result']] += 1
            if sc['delay'] is not None: dl[lab].append(sc['delay'])
    print(f'p={P} N={N}  힌트 고정 총점 {sum(tot.values()):.1f}')
    for lab in sorted(tot): print(f'   {lab:10s} {tot[lab]:6.1f}  지연 {np.mean(dl[lab]) if dl[lab] else float("nan"):5.1f}  {dict(res[lab])}')
