"""어려운 val(계획 11: v6 28개 + v7 V 12개 = 고장 37 + 정상 3)과 봉인 시험(v7 T 8개)을 제출 형식 폴더 outputs/<EXP>/Team5로 채점한다.
채점은 score_v6.py와 같다(대회 contest.py score, 같은 노이즈 함수·시드). 주 점수 = 곱셈 노이즈 0·1·2 % 평균. 곱셈 3 %·덧셈 1 %는 참고.

  .venv/bin/python tools/score_hard.py G2_vars_add               # 어려운 val → outputs/<EXP>/hard_scores.csv, hard_summary.json
  .venv/bin/python tools/score_hard.py G2_vars_add --report      # 다시 채점하지 않고 요약만
  .venv/bin/python tools/score_hard.py G2_final --sealed         # 봉인 시험. 모델마다 한 번만(이미 있으면 거부)"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_v6 import REPO, score   # noqa: E402

MAIN = ['mult 0%', 'mult 1%', 'mult 2%']
CONDS = [('mult', 0), ('mult', .01), ('mult', .02), ('mult', .03), ('add', .01)]


def cases(split):
    sp = pd.read_csv(REPO / 'data' / 'split_all.csv', encoding='utf-8-sig')
    sp = sp[sp.split == split]
    out, grp = [], {}
    plan = pd.read_csv(REPO / 'aop_v7' / 'scenarios_plan_v7.csv').set_index('name').note.str.split().str[1]
    for ver, d in sp.groupby('ver'):
        ans = pd.read_csv(REPO / 'data' / f'contest_format_{ver}' / 'answers.csv').assign(run=lambda x: x.file.str[:-4]).set_index('run')
        for r in d.file:
            a = ans.loc[r]
            out.append((r, REPO / 'data' / f'contest_format_{ver}' / a.file, a.label, None if pd.isna(a.inject) else int(a.inject), int(a.end)))
            grp[r] = 'v6' if ver == 'v6' else f'v7 {plan[r]}'
    return out, grp


def summary(o, exp, kind):
    F, N = o[o['정답'] != 'NORMAL'], o[o['정답'] == 'NORMAL']
    M, NM = F[F['조건'].isin(MAIN)], N[N['조건'].isin(MAIN)]
    res = {'실험': exp, '종류': kind, '고장 수': int(F.run.nunique()), '정상 수': int(N.run.nunique()),
           '주 점수(고장, 0·1·2 % 평균)': round(M['포인트(pt)'].sum() / 3, 2), '만점': 15 * int(F.run.nunique()),
           '미탐지(0·1·2 %)': int((M['결과'] == '미탐지').sum()), '오진(0·1·2 %)': int((M['결과'] == '오진').sum()),
           '정상 오경보(0·1·2 %)': int((NM['결과'] == '오경보').sum()),
           '오경보 run': sorted(set(NM.run[NM['결과'] == '오경보'])),
           '묶음별 주 점수': (M.groupby('묶음')['포인트(pt)'].sum() / 3).round(2).to_dict(),
           '조건별 합(고장)': F.groupby('조건')['포인트(pt)'].sum().round(2).to_dict()}
    return res


def main(exp, sealed=False, report=False):
    kind = 'sealed' if sealed else 'hard'
    out = REPO / 'outputs' / exp
    f = out / f'{kind}_scores.csv'
    if f.exists() and not report and sealed:
        sys.exit(f'{f}가 이미 있음: 봉인 시험은 모델마다 한 번만 채점한다')
    cs, grp = cases('sealed' if sealed else 'val_hard')
    if not report:
        score(exp, cs, CONDS).assign(묶음=lambda x: x.run.map(grp)).to_csv(f, index=False, encoding='utf-8-sig')
    o = pd.read_csv(f, encoding='utf-8-sig')
    res = summary(o, exp, kind)
    json.dump(res, open(out / f'{kind}_summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    M = o[o['조건'].isin(MAIN)]
    print(M.pivot_table(index=['묶음', 'run'], columns='조건', values='포인트(pt)').round(2).to_string())
    print('\n정답이 아닌 것 (0·1·2 %)\n', M[~M['결과'].isin(['정답', '정상 유지'])][['묶음', 'run', '조건', '결과', '첫 판정(초)', '첫 판정 라벨', '주입(초)']].to_string(index=False))
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(sys.argv[1], '--sealed' in sys.argv, '--report' in sys.argv)
