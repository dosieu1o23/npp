#!/usr/bin/env python3
"""v2 시나리오 계획: v1의 고장 89개(파일럿 27 + 본 생산 62)를 그대로 + 정상 2개(600초).
바뀐 점
  - 모든 시나리오는 startA 직후 상태에서 시작 (run_batch_v2.py가 시나리오마다 startA/stopA)
  - POSRV·TCS 수동 전환(KSWO115/KSWO228=1)은 처음부터가 아니라 preop_s = inject_s - PREOP_LEAD 초에 한다
    (평가 샘플은 시작 시 KSWO115=0. 수동 전환 시점은 비공개 → 주입 직전으로 가정) [팀 결정, 바꿔도 됨]
  - 순서: 검증용 6개(정상 1 + 종류별 1)를 먼저, 그다음 종류를 돌아가며 섞음 → 중간에 멈춰도 균형 유지
사용: python3 make_plan_v2.py PILOT.csv MAIN.csv OUT.csv
"""
import csv
import sys

PREOP_LEAD = 5
N_NORMAL = 2      # 같은 상태에서 시작하면 정상 궤적은 매번 같다(notes 11장) → 2개(학습 1 + 재현성 확인 1)
NORMAL_S = 600    # 평가 최장 길이(180 + 300 = 480초)보다 길게
KINDS = ['NORMAL', 'AXBD', 'LTDN', 'LTHX', 'POSRV', 'TCS']


def main(pilot, main_plan, out):
    rows = []
    for path in (pilot, main_plan):
        with open(path) as f:
            rows += list(csv.DictReader(f))
    for r in rows:
        r['preop_s'] = str(int(r['inject_s']) - PREOP_LEAD) if r['preop'] else ''
    for k in range(1, N_NORMAL + 1):
        rows.append(dict(name='NORMAL_r%02d' % k, label='NORMAL', kind='NORMAL', method='NONE', target='',
                         severity='', value='', inject_s='0', preop='', preop_s='', rep=str(k),
                         max_s=str(NORMAL_S), seed='20261130', note='startA 직후 정상 운전'))
    by = {k: [r for r in rows if r['kind'] == k] for k in KINDS}
    for k in KINDS:  # v1 순서 유지
        by[k].sort(key=lambda r: (int(r.get('order') or 0), r['name']))
    ordered = [by[k].pop(0) for k in KINDS]          # 검증용 6개
    while any(by.values()):
        for k in KINDS:
            if by[k]:
                ordered.append(by[k].pop(0))
    cols = ['order', 'name', 'label', 'kind', 'method', 'target', 'severity', 'value', 'inject_s', 'preop',
            'preop_s', 'rep', 'max_s', 'seed', 'note']
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        for i, r in enumerate(ordered, 1):
            r['order'] = str(i)
            w.writerow(r)
    tot = sum(int(r['max_s']) + 45 for r in ordered)
    print('%d개 (%s), 예상 %.1f시간 (시나리오당 startA/stopA 약 45초 포함)' % (
        len(ordered), ', '.join('%s %d' % (k, sum(r['kind'] == k for r in ordered)) for k in KINDS), tot / 3600))


if __name__ == '__main__':
    main(*sys.argv[1:4])
