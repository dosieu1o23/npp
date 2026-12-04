# -*- coding: utf-8 -*-
"""AXBD 창 중 NORMAL로 판정된 창이 어디에 몰려 있는지: 증상 시작(onset) 기준 시각별, 시나리오별."""
import sys, os, numpy as np
src = open('hint_compare.py', encoding='utf-8').read(); src = src[:src.index('GRID = ')]
sys.argv = ['x', '../..', 'out']
g = {'__name__': 'x'}; exec(src, g)
for sname in ['base31', 'base31+hint']:
    vars_ = g['SETS'][sname]; col = [g['ALLV'].index(v) for v in vars_]
    ms = []
    for s in g['SEEDS']:
        z = np.load(f'out/{sname}_s{s}.npz'); ms.append({k: z[k] for k in z.files if k not in ('lo', 'den')}); lo, den = z['lo'], z['den']
    print(f'== {sname}  (노이즈 0%, AXBD val 6개, 앙상블 1위 라벨)')
    for n in g['VA']:
        m = g['meta'][n]
        if m['label'] != 'AXBD[LK]': continue
        a = g['RAW'][n][:, col]; P = np.mean([g['forward'](p, g['windows'](a, lo, den).astype(np.float32)) for p in ms], 0)
        top = P.argmax(1); inj = float(m['inject_row']); on = float(m['onset_noise1_s']) - (float(m['inject_s']) - inj)
        t = np.arange(len(a)); post = t >= on
        nn = (top == 0) & post
        last_normal = int(t[nn].max() - on) if nn.any() else None
        first_axbd = int(t[(top == 2) & post].min() - on) if ((top == 2) & post).any() else None
        late = int(((top == 0) & (t >= on + 120)).sum())
        print(f'  {n}: 주입 {inj:.0f}, 증상 {on:.0f}({m["onset_noise1_var"]}), 증상 후 NORMAL 창 {nn.sum()}/{post.sum()}, '
              f'AXBD 첫 1위 = 증상+{first_axbd}s, 마지막 NORMAL = 증상+{last_normal}s, 증상 120초 뒤 NORMAL {late}개')
