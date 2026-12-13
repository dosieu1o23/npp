"""채택 단계 모델들을 같은 시험지·같은 노이즈로 다시 채점해 비교한다(기록용, 선택에 쓰지 않음).
시험지: 원래 test(v2 10) · late 16 · ic1 test(ic1 고장 10 + ic1 정상 900초) · v6 28(= val_hard의 v6) · v7 봉인 T 8.
채점은 score_v6.py의 score()(대회 contest.py score에 각 모델의 outputs/<EXP>/Team5를 그대로)와 같다. 노이즈 함수는 REF 실험에서 한 번 불러와
모든 모델에 같은 사본을 쓴다(곱셈 노이즈는 실험과 무관하고, 덧셈 노이즈 기준 크기만 REF의 train 범위).

  .venv/bin/python tools/score_compare.py baseline_v2 A2_es_v2 ...   # 모델마다 outputs/compare_final/<EXP>.csv (이미 있으면 건너뜀)
  .venv/bin/python tools/score_compare.py --report baseline_v2 ...   # 요약표 outputs/compare_final/summary.csv"""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_v6   # noqa: E402

REPO, REF = score_v6.REPO, 'E15_v7_P2'
OUT = REPO / 'outputs' / 'compare_final'
CONDS = [('mult', 0), ('mult', .01), ('mult', .02), ('mult', .03), ('add', .01)]
MAIN = ['mult 0%', 'mult 1%', 'mult 2%']
SETS = ['원래 test', 'late', 'ic1 test', 'v6', 'v7 T']


def set_of(split, ver):
    if split == 'test':
        return 'ic1 test' if ver == 'v1' else '원래 test'
    return {'late': 'late', 'extra': 'ic1 test', 'sealed': 'v7 T'}.get(split, 'v6' if (split, ver) == ('val_hard', 'v6') else None)


def cases():
    sp = pd.read_csv(REPO / 'data' / 'split_all.csv', encoding='utf-8-sig')
    sp['set'] = [set_of(s, v) for s, v in zip(sp.split, sp.ver)]
    sp = sp[sp.set.notna()]
    out, grp = [], {}
    for ver, d in sp.groupby('ver'):
        folder = (REPO / 'add' / 'data' / 'aop_v5' if ver.startswith('v5') else REPO / 'data') / f'contest_format_{ver}'
        ans = pd.read_csv(folder / 'answers.csv').assign(run=lambda x: x.file.str[:-4]).set_index('run')
        for r, st in zip(d.file, d.set):
            a = ans.loc[r]
            out.append((r, folder / a.file, a.label, None if pd.isna(a.inject) else int(a.inject), int(a.end)))
            grp[r] = st
    return out, grp


def summary(exps):
    rows = []
    for e in exps:
        o = pd.read_csv(OUT / f'{e}.csv', encoding='utf-8-sig')
        for st in SETS + ['합계(원래 test+late+ic1)']:
            d = o[o['묶음'].isin(SETS[:3])] if st.startswith('합계') else o[o['묶음'] == st]
            M = d[d['조건'].isin(MAIN)]; F, N = M[M['정답'] != 'NORMAL'], M[M['정답'] == 'NORMAL']
            rows.append({'모델': e, '묶음': st, '점수': round(F['포인트(pt)'].sum() / 3, 2), '만점': 15 * F.run.nunique(),
                         '미탐지': int((F['결과'] == '미탐지').sum()), '오진': int((F['결과'] == '오진').sum()),
                         '정상 오경보': int((N['결과'] == '오경보').sum()) + int((F['결과'] == '오경보').sum()),
                         '평균 지연(초)': round(F.loc[F['결과'] == '정답', '지연(초)'].mean(), 1),
                         '곱셈 3 %': round(d[(d['조건'] == 'mult 3%') & (d['정답'] != 'NORMAL')]['포인트(pt)'].sum(), 1),
                         '덧셈 1 %': round(d[(d['조건'] == 'add 1%') & (d['정답'] != 'NORMAL')]['포인트(pt)'].sum(), 1)})
    s = pd.DataFrame(rows)
    s.to_csv(OUT / 'summary.csv', index=False, encoding='utf-8-sig')
    return s


def main(args):
    report = '--report' in args
    exps = [a for a in args if not a.startswith('--')]
    OUT.mkdir(parents=True, exist_ok=True)
    if not report:
        g = score_v6.notebook(REF)
        score_v6.notebook = lambda exp: g   # 모든 모델에 같은 노이즈 함수
        cs, grp = cases()
        for e in exps:
            f = OUT / f'{e}.csv'
            if f.exists():
                print('있음, 건너뜀:', e); continue
            score_v6.score(e, cs, CONDS).assign(묶음=lambda x: x.run.map(grp)).to_csv(f, index=False, encoding='utf-8-sig')
            print('끝', e, flush=True)
    pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300)
    s = summary(exps)
    for col in ['점수', '미탐지', '정상 오경보']:
        print(f'\n{col} (곱셈 노이즈 0·1·2 %)\n', s.pivot_table(index='모델', columns='묶음', values=col, sort=False).reindex(exps)[SETS + ['합계(원래 test+late+ic1)']].to_string())


if __name__ == '__main__':
    main(sys.argv[1:])
