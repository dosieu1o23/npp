"""AXBD 시나리오에서 변수별 반응 시각 분석.
기준 궤적 = NORMAL_r01, r02 평균 (v2 정상 궤적은 행 단위로 같음).
잔차 = 시나리오 값 - 기준 궤적(같은 행).
반응 시각 = 주입 행 이후 |잔차| > 문턱이 5초 연속되는 첫 시각 (주입 기준 초).
  민감 문턱: max(3 x 주입 전 |잔차| 최대, 1e-6 + 0.002 x 정상 범위스케일)
  강건 문턱: 민감 문턱과 1% x |정상 평균| 중 큰 값 (곱셈 노이즈 1~2%에서도 보일 크기)
"""
import csv, os, sys, json
import numpy as np

D = sys.argv[1]
EXCL = sys.argv[2]
OUT = sys.argv[3]
CUR = set("ZINST58 ZINST47 ZINST55 ZINST56 ZINST66 QPRZ KBHON KLAMPO112 KLAMPO309 KLAMPO312 USUBMA ZINST39 ZINST63 ZINST44 ZINST41 ZINST43 ZINST36 ZINST30 ZINST15 UCCWNR WLETDNO WDEMI BTV143 ZINST104 ZINST101 ZINST1 ZINST49 ZINST59 ZINST4 WRHDT KSARW".split())

def load(name):
    with open(os.path.join(D, 'runs_v2', name + '.csv'), newline='') as f:
        r = csv.reader(f)
        h = next(r)
        a = np.array([[float(x) if x not in ('', 'nan') else np.nan for x in row] for row in r])
    return h, a

meta = list(csv.DictReader(open(os.path.join(D, 'metadata_v2.csv'), encoding='utf-8')))
excl = set(open(EXCL, encoding='utf-8').read().split()) - {'exclude'}

h, n1 = load('NORMAL_r01')
_, n2 = load('NORMAL_r02')
L = min(len(n1), len(n2))
ref = (n1[:L] + n2[:L]) / 2
nn_diff = np.nanmax(np.abs(n1[:L] - n2[:L]), axis=0)  # 정상 두 번 사이 차이(깜박임 지표)
scale = np.nanmax(ref, 0) - np.nanmin(ref, 0)
mag = np.abs(np.nanmean(ref, 0))
cols = [i for i, v in enumerate(h) if v not in excl]

def onset(a, inj, end, persist=5):
    T = min(len(a), L, end)
    res = a[:T] - ref[:T]
    pre = np.nanmax(np.abs(res[10:inj]), axis=0) if inj > 12 else np.zeros(a.shape[1])
    thr_s = np.maximum(3 * pre, 1e-6 + 0.002 * np.maximum(scale, 1e-3))
    thr_s = np.maximum(thr_s, 1.5 * nn_diff)
    thr_r = np.maximum(thr_s, 0.01 * mag)
    out = {}
    for name, thr in (('sens', thr_s), ('rob', thr_r)):
        over = np.abs(res[inj:]) > thr
        d = np.full(a.shape[1], np.nan)
        for j in cols:
            o = over[:, j]
            run = 0
            for t, b in enumerate(o):
                run = run + 1 if b else 0
                if run >= persist:
                    d[j] = t - persist + 1
                    break
        out[name] = d
    # 300초(또는 끝)에서 잔차의 부호 / 크기(정상 스케일 대비)
    last = res[-1]
    out['sign'] = np.sign(last)
    out['rel'] = last / np.maximum(mag, 1e-6)
    return out

res = {}
for m in meta:
    lab = m['label']
    if lab not in ('AXBD[LK]', 'LTDN[LK]', 'LTHX[LK]'):
        continue
    _, a = load(m['file'])
    inj = int(float(m['inject_row']))
    end = int(m['contest_rows'])
    res[m['file']] = (lab, float(m['severity']), onset(a, inj, end))
    print(m['file'], file=sys.stderr)

rows = []
for j in cols:
    v = h[j]
    rec = {'var': v, 'in31': v in CUR, 'nn_diff': nn_diff[j], 'mag': mag[j]}
    for lab in ('AXBD[LK]', 'LTDN[LK]', 'LTHX[LK]'):
        for kind in ('sens', 'rob'):
            ds = [(s, o[kind][j]) for f, (l, s, o) in res.items() if l == lab]
            weak = [d for s, d in ds if s <= 10]
            alld = [d for s, d in ds]
            key = lab[:4] + '_' + kind
            rec[key + '_det_all'] = int(np.sum(~np.isnan(alld)))
            rec[key + '_n_all'] = len(alld)
            rec[key + '_det_weak'] = int(np.sum(~np.isnan(weak)))
            rec[key + '_n_weak'] = len(weak)
            rec[key + '_med_weak'] = float(np.nanmedian(weak)) if np.any(~np.isnan(weak)) else np.nan
            rec[key + '_med_all'] = float(np.nanmedian(alld)) if np.any(~np.isnan(alld)) else np.nan
            rec[key + '_max_weak'] = float(np.nanmax(weak)) if np.any(~np.isnan(weak)) else np.nan
        signs = [o['sign'][j] for f, (l, s, o) in res.items() if l == lab and s >= 10]
        rec[lab[:4] + '_sign'] = float(np.mean(signs)) if signs else np.nan
        rels = [o['rel'][j] for f, (l, s, o) in res.items() if l == lab and s >= 10]
        rec[lab[:4] + '_rel'] = float(np.median(rels)) if rels else np.nan
    rows.append(rec)

with open(OUT, 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)

# 강도별 AXBD 시나리오 단위: 가장 빠른 변수(전체) vs 현재 31개 중 가장 빠른 변수
print('\n== AXBD 시나리오별 가장 빠른 반응 (주입 후 초) ==')
print('file, sev, fastest_any(sens), var, fastest_31(sens), var, fastest_any(rob), var, fastest_31(rob), var')
for f, (l, s, o) in sorted(res.items(), key=lambda x: x[1][1]):
    if l != 'AXBD[LK]':
        continue
    line = [f, int(s)]
    for kind in ('sens', 'rob'):
        d = o[kind]
        ja = min(cols, key=lambda j: d[j] if not np.isnan(d[j]) else 1e9)
        jc = min([j for j in cols if h[j] in CUR], key=lambda j: d[j] if not np.isnan(d[j]) else 1e9)
        line += [d[ja], h[ja], d[jc], h[jc]]
    print(', '.join(str(x) for x in line))
