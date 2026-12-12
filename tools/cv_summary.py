"""교차 확인 결과를 기준(E8 방식, outputs/E8_N12/cv_runs.csv)과 비교한다. 채택 기준 (b): 처음 보는 고장 12.97점보다 높고 처음 보는 묶음 오경보 5개 이하
  .venv/bin/python tools/cv_summary.py E13_lr"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
pd.set_option('display.width', 250)
OUT = Path(__file__).resolve().parents[1] / 'outputs'
exp = sys.argv[1] if len(sys.argv) > 1 else None
D = [pd.read_csv(OUT / 'E8_N12' / 'cv_runs.csv')]
if exp:
    D.append(pd.concat([pd.read_csv(OUT / exp / 'cv' / f'{k}_{s}.csv') for k in range(5) for s in (0, 1)]))
    kk = ['run', 'fold', 'seed', '묶음', '노이즈']; a, b = [d.set_index(kk).index for d in D]
    assert a.is_unique and b.is_unique and set(a) == set(b), '기준과 채점한 run이 다름'
D = pd.concat(D, ignore_index=True)
D['s'] = D.sev.where(D.label != 'POSRV[VO]', D.sev * 100)
D['강도'] = pd.cut(D.s, [-1, 1.001, 2.001, 1000], labels=['1 이하', '2', '3 이상'])
F = D[D.label != 'NORMAL']; H = F[F['묶음'] == '처음 보는 train']; hn = D[D['묶음'] == '처음 보는 train']
f = lambda x: pd.Series({'run': x.run.nunique(), '점수': x['점수'].mean(), '미탐지': (x['결과'] == '미탐지').sum(), '오진': (x['결과'] == '오진').sum(),
                         '오경보': (x['결과'] == '오경보').sum(), '지연': x['지연'].mean()})
for d, by in [(F, ['묶음', 'seed', '기준']), (H, ['강도', '기준']), (H, ['label', '기준']), (H, ['노이즈', '기준'])]:
    print(d.groupby(by, observed=True).apply(f, include_groups=False).round(3).to_string(), '\n')
tot = H.groupby('기준').apply(f, include_groups=False); fa = hn[hn['결과'] == '오경보'].groupby('기준').size().reindex(tot.index, fill_value=0)
print('처음 보는 고장\n', tot.round(3).to_string(), '\n처음 보는 묶음 오경보(정상 포함)', fa.to_dict())
if exp:
    p = H.groupby(['run', '기준'])['점수'].mean().unstack(); d = p[exp] - p['E8']; rng = np.random.default_rng(0)
    b = [rng.choice(d, len(d)).mean() for _ in range(4000)]
    print('run별 차이', round(d.mean(), 3), '95 % 구간', np.round(np.percentile(b, [2.5, 97.5]), 3))
    print('나빠진 run', d.sort_values().round(1).head(6).to_dict(), '\n좋아진 run', d.sort_values().round(1).tail(6).to_dict())
    print('(b)', '통과' if tot.loc[exp, '점수'] > tot.loc['E8', '점수'] and fa[exp] <= 5 else '실패')
