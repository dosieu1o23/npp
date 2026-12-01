# -*- coding: utf-8 -*-
"""서버 IC 비교 테스트(run_ic_compare.sh) 결과 → 구간별로 공식 sample_NORMAL과 비교.
사용: python compare_ic.py ../server_results/TEST_ic_compare_YYYYMMDD_HHMM.csv [구간 이름 ...]
  구간 이름 기본값: startA ic1 ic2  (스크립트 인자 순서와 같게)
구간은 KCNTOMS가 줄거나 크게 뛰는 행에서 나눈다. 비교는 각 구간 5~55행 평균 vs 샘플 5~55행 평균.
다르다 = |차이| > 0.01(기록 정밀도) 이고 |차이| > 1%(또는 5%) × max(|a|, |b|)."""
import os, sys
import numpy as np
import pandas as pd
import common as C

path = sys.argv[1]
names = sys.argv[2:] or ['startA', 'ic1', 'ic2']
d = pd.read_csv(path)
k = d['KCNTOMS'].to_numpy(float)
cut = [0] + [i + 1 for i in range(len(k) - 1) if not (0 < k[i + 1] - k[i] <= 15)] + [len(k)]
segs = [d.iloc[a:b].reset_index(drop=True) for a, b in zip(cut[:-1], cut[1:]) if b - a >= 20]
print(f'{os.path.basename(path)}: {len(d)}행, 구간 {len(segs)}개 (20행 미만 조각 제외)')
if len(segs) != len(names):
    print(f'주의: 구간 수 {len(segs)} ≠ 이름 수 {len(names)}. 이름을 순서대로 붙이되 남는 것은 seg#로 표시')
names = (names + [f'seg{i}' for i in range(len(segs))])[:len(segs)]

samp = C.contest.read_data(os.path.join(C.KIT, 'samples', 'sample_NORMAL.csv'))
X, M = C.load()
ours = X[X.run == 'NORMAL_r01'].reset_index(drop=True)
common = [c for c in d.columns if c in samp.columns and c not in ('KCNTOMS', 'sim_time_str')]
KEY = ['QPROREL', 'ZINST1', 'BPRZSP', 'WSPRAY', 'WDEMI', 'ZINST39', 'ZINST43', 'ZINST44', 'ZINST30', 'ZINST66',
       'CAUTRDC', 'KSARW', 'BLV614', 'KHLV614', 'KLAMPO254', 'KLAMPO256', 'KLAMPO271', 'KLAMPO298', 'KSWO115']
KEY = [v for v in KEY if v in common]


def window_mean(df):
    return df[common].iloc[5:56].astype(float).mean()


def ndiff(a, b, frac):
    diff = (a - b).abs()
    return int(((diff > 0.01) & (diff > frac * np.maximum(a.abs(), b.abs()))).sum())


ref = {'sample_NORMAL': window_mean(samp), 'ours_NORMAL_r01': window_mean(ours)}
rows, key = [], {'sample_NORMAL': ref['sample_NORMAL'][KEY], 'ours_NORMAL_r01': ref['ours_NORMAL_r01'][KEY]}
for nm, s in zip(names, segs):
    m = window_mean(s)
    key[nm] = m[KEY]
    rows.append(dict(segment=nm, rows=len(s), KCNTOMS_first=int(s.KCNTOMS.iloc[0]),
                     vs_sample_1pct=ndiff(m, ref['sample_NORMAL'], 0.01), vs_sample_5pct=ndiff(m, ref['sample_NORMAL'], 0.05),
                     vs_ours_1pct=ndiff(m, ref['ours_NORMAL_r01'], 0.01), vs_ours_5pct=ndiff(m, ref['ours_NORMAL_r01'], 0.05)))
pd.set_option('display.width', 250)
print(f'\n공통 변수 {len(common)}개 중 다른 변수 수 (작을수록 같음)')
print(pd.DataFrame(rows).to_string(index=False))
print(f'참고: 우리 NORMAL_r01 vs 샘플 = 1% {ndiff(ref["ours_NORMAL_r01"], ref["sample_NORMAL"], 0.01)}개, '
      f'5% {ndiff(ref["ours_NORMAL_r01"], ref["sample_NORMAL"], 0.05)}개')
print('\n주요 변수 (5~55행 평균)')
print(pd.DataFrame(key).round(3).to_string())
best = min(rows, key=lambda r: r['vs_sample_1pct'])
print(f'\n샘플과 가장 가까운 구간: {best["segment"]} (1% 넘게 다른 변수 {best["vs_sample_1pct"]}개)')
m = window_mean(segs[names.index(best['segment'])])
diff = (m - ref['sample_NORMAL']).abs()
bad = diff[(diff > 0.01) & (diff > 0.01 * np.maximum(m.abs(), ref['sample_NORMAL'].abs()))].index
if len(bad):
    print('그 구간에서도 다른 변수 (최대 20개):')
    print(pd.DataFrame({'segment': m[bad], 'sample': ref['sample_NORMAL'][bad]}).head(20).round(3).to_string())
