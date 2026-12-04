# -*- coding: utf-8 -*-
"""hint_compare.py 결과(out/*_val_detail.csv) 요약: (p, N)별 val 총점(노이즈 3종 평균), 라벨별 결과·지연."""
import csv, glob, os, sys
from collections import defaultdict
OUT = sys.argv[1]
rows = []
for f in glob.glob(os.path.join(OUT, '*_val_detail.csv')):
    rows += list(csv.DictReader(open(f, encoding='utf-8-sig')))
tab = defaultdict(list)
for r in rows:
    tab[(r['set'], float(r['p']), int(r['N']))].append(r)
print('set, p, N, val점수(노이즈 3종 평균), 정답/오진/오경보/미탐지(합계), 평균 지연')
for k in sorted(tab):
    rs = tab[k]; pts = sum(float(r['points']) for r in rs) / 3
    c = defaultdict(int)
    for r in rs: c[r['result']] += 1
    d = [float(r['delay']) for r in rs if r['delay']]
    print(f'{k[0]:12s} {k[1]} {k[2]:2d}  {pts:6.1f}  {c["정답"]}/{c["오진"]}/{c["오경보"]}/{c["미탐지"]}  {sum(d)/max(len(d),1):5.1f}')
for P, N in [(0.9, 15), (0.9, 7)]:
    print(f'\n라벨별 (p={P}, N={N}): 점수 평균 / 평균 지연 / 결과')
    for s in sorted({r['set'] for r in rows}):
        by = defaultdict(list)
        for r in tab[(s, P, N)]: by[r['label']].append(r)
        for lab in sorted(by):
            rs = by[lab]; d = [float(r['delay']) for r in rs if r['delay']]
            res = defaultdict(int)
            for r in rs: res[r['result']] += 1
            print(f'  {s:12s} {lab:10s} {sum(float(r["points"]) for r in rs)/len(rs):5.2f}  {sum(d)/max(len(d),1):6.1f}s  {dict(res)}')
    print(f'\nAXBD 시나리오별 첫 판정 지연(초, 노이즈 0/1/2%) p={P}, N={N}')
    for s in sorted({r['set'] for r in rows}):
        by = defaultdict(list)
        for r in tab[(s, P, N)]:
            if r['label'] == 'AXBD[LK]': by[r['run']].append(r['delay'] or r['result'])
        print(' ', s, dict(by))
