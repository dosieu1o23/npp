"""제외 변수 214개가 고장별로 언제, 얼마나, 어느 방향으로 반응하는지 훑기.
기준 궤적 = NORMAL_r01, r02 평균. 반응 = |잔차| > 문턱이 5초 연속인 첫 시각(주입 후 초).
문턱 = max(3 x 주입 전 |잔차| 최대, 1.5 x |r01-r02| 최대, 1 % x |정상 평균|, 1e-6)
사용: python -I excluded_scan.py <data 폴더> <exclude_names.txt> <out.csv>
"""
import csv, os, sys
import numpy as np

D, EXCL, OUT = sys.argv[1:4]
def load(name):
    with open(os.path.join(D, 'runs_v2', name + '.csv'), newline='') as f:
        r = csv.reader(f); h = next(r)
        return h, np.array([[float(x) for x in row] for row in r])

meta = list(csv.DictReader(open(os.path.join(D, 'metadata_v2.csv'), encoding='utf-8')))
excl = [v for v in open(EXCL, encoding='utf-8').read().split() if v != 'exclude']
h, n1 = load('NORMAL_r01'); _, n2 = load('NORMAL_r02')
L = min(len(n1), len(n2)); ref = (n1[:L] + n2[:L]) / 2
nn = np.nanmax(np.abs(n1[:L] - n2[:L]), 0); mag = np.abs(np.nanmean(ref, 0))
cols = [h.index(v) for v in excl if v in h]
LABS = ['POSRV[VO]', 'AXBD[LK]', 'LTDN[LK]', 'LTHX[LK]', 'TCS[VC]']
per = {l: [] for l in LABS}
for m in meta:
    if m['label'] not in LABS: continue
    _, a = load(m['file'])
    inj = int(float(m['inject_row'])); T = min(len(a), L, int(m['contest_rows']))
    res = a[:T] - ref[:T]
    pre = np.nanmax(np.abs(res[10:inj]), 0)
    thr = np.maximum.reduce([3 * pre, 1.5 * nn, 0.01 * mag, np.full_like(mag, 1e-6)])
    over = np.abs(res[inj:]) > thr
    d = np.full(a.shape[1], np.nan)
    for j in cols:
        run = 0
        for t, b in enumerate(over[:, j]):
            run = run + 1 if b else 0
            if run >= 5: d[j] = t - 4; break
    sev = float(m['severity'])
    per[m['label']].append((sev, d, np.sign(res[-1]), res[-1] / max(1e-6, 1)))
rows = []
for j in cols:
    rec = {'var': h[j], 'normal_mean': round(float(np.nanmean(ref[:, j])), 4),
           'normal_range': round(float(np.nanmax(ref[:, j]) - np.nanmin(ref[:, j])), 4),
           'r01_r02_maxdiff': round(float(nn[j]), 4)}
    for l in LABS:
        k = l[:4] if l[0] != 'T' else 'TCS'
        ds = np.array([d[j] for s, d, sg, _ in per[l]])
        weak = np.array([d[j] for s, d, sg, _ in per[l] if s <= np.median([x[0] for x in per[l]])])
        rec[k + '_det'] = f"{int(np.sum(~np.isnan(ds)))}/{len(ds)}"
        rec[k + '_med'] = round(float(np.nanmedian(ds)), 1) if np.any(~np.isnan(ds)) else ''
        rec[k + '_weakmed'] = round(float(np.nanmedian(weak)), 1) if np.any(~np.isnan(weak)) else ''
        rec[k + '_sign'] = round(float(np.mean([sg[j] for s, d, sg, _ in per[l]])), 2)
    rows.append(rec)
with open(OUT, 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print('done', len(rows))
