"""v6(한 번만 채점할 새 시험 데이터, memo.md 10-9)를 실제 평가처럼 채점한다: 제출 형식 폴더 outputs/<EXP>/Team5를 대회 프로그램 contest.py score로 돌린다.
주 점수 = 곱셈 노이즈 0·1·2 % 평균(만점 375 = 고장 25 × 15). 곱셈 3 %·덧셈 1 %는 참고.
결과: outputs/<EXP>/v6_scores.csv, v6_summary.json. 이미 있으면 다시 채점하지 않는다.

  .venv/bin/python tools/score_v6.py E8_N12 --verify   # v6를 열지 않고 기존 test 36개로 채점 코드만 확인 (results.json과 같아야 함)
  .venv/bin/python tools/score_v6.py E8_N12
  .venv/bin/python tools/score_v6.py E8_N12 --report   # 다시 채점하지 않고 저장된 결과의 요약만 출력"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
import numpy as np, pandas as pd
REPO = Path(__file__).resolve().parents[1]; KIT = REPO / 'kit' / 'aop_contest_kit'
pd.set_option('display.width', 220); pd.set_option('display.max_rows', 200)


def notebook(exp):
    # analyze.ipynb의 노이즈 함수와 덧셈 노이즈 기준 크기(train 범위)를 그대로 쓴다
    code = [''.join(c['source']) for c in json.load(open(REPO / 'analyze.ipynb', encoding='utf-8'))['cells'] if c['cell_type'] == 'code']
    g = {'display': lambda *a: None, 'print': lambda *a, **k: None}
    for i, c in enumerate(code[1:4]):
        exec(re.sub(r"^EXP = '[^']*'", f"EXP = '{exp}'", c, flags=re.M) if i == 0 else c, g)
    return g


def noisy(g, d, run, cond):
    kind, s = cond; e = d.copy()
    if kind == 'mult' and s:        # train.ipynb 8장과 같은 방식·시드: KCNTOMS 외 모든 열
        cols = [c for c in e.columns if c != 'KCNTOMS']; rng = np.random.default_rng(g['noise_seed'](run, s, 11))
        e[cols] = e[cols].to_numpy(float) * (1 + s * rng.standard_normal((len(e), len(cols))))
    elif kind == 'add':
        e[g['VARS']] = g['perturb'](e[g['VARS']].to_numpy(float), cond, g['cond_seed'](run, cond, 11))
    return e


def score(exp, cases, conds):
    # cases: (run, csv 경로, label, inject, end)
    g, rows = notebook(exp), []
    env = {**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONDONTWRITEBYTECODE': '1'}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for run, path, lab, inj, end in cases:
            d = g['contest'].read_data(path)
            for k, c in enumerate(conds):
                noisy(g, d, run, c).to_csv(tmp / f'{run}__{k}.csv', index=False); rows.append((f'{run}__{k}.csv', lab, inj, end))
        pd.DataFrame(rows, columns=['file', 'label', 'inject', 'end']).astype({'inject': 'Int64', 'end': 'Int64'}).to_csv(tmp / 'answers.csv', index=False)
        p = subprocess.run([sys.executable, str(KIT / 'contest.py'), 'score', str(REPO / 'outputs' / exp / 'Team5'), str(tmp / 'answers.csv'), '--out', str(tmp / 'score.csv')],
                           capture_output=True, text=True, encoding='utf-8', env=env, cwd=tmp)
        if p.returncode:
            sys.exit(p.stdout[-1500:] + p.stderr[-1500:])
        print('\n'.join(l for l in p.stdout.splitlines() if '__' not in l))
        o = pd.read_csv(tmp / 'score.csv', encoding='utf-8-sig')
    assert len(o) == len(rows)
    o = o[o.columns[:9]].copy(); key = o['시나리오'].str.replace('.csv', '', regex=False).str.rsplit('__', n=1)
    o.insert(0, 'run', key.str[0]); o.insert(1, '조건', [f'{conds[int(k)][0]} {conds[int(k)][1] * 100:g}%' for k in key.str[1]])
    o['지연(초)'] = np.where(o['결과'] == '정답', pd.to_numeric(o['첫 판정(초)'], errors='coerce') - pd.to_numeric(o['주입(초)'], errors='coerce'), np.nan)
    return o.drop(columns='시나리오')


def verify(exp):
    r = json.load(open(REPO / 'outputs' / exp / 'results.json')); ref = pd.DataFrame(r['test']['per_scenario']); ref = ref[ref['묶음'] != 'ic1 정상']
    ref['run'] = ref.file.str.replace(r'_n\d\.csv$', '', regex=True); ref['조건'] = 'mult ' + ref['노이즈']
    A = {v: pd.read_csv(d / f'contest_format_{v}' / 'answers.csv').assign(file=lambda x: x.file.str[:-4]).set_index('file') for v, d in
         [(v, REPO / 'add/data/aop_v5' if v.startswith('v5') else REPO / 'data') for v in r['settings']['data_versions']]}
    cases = []
    for run in ref.run.unique():
        v = [k for k in A if run in A[k].index]; assert len(v) == 1, (run, v)
        a = A[v[0]].loc[run]; base = REPO / ('add/data/aop_v5' if v[0].startswith('v5') else 'data') / f'contest_format_{v[0]}' / f'{run}.csv'
        cases.append((run, base, a.label, None if pd.isna(a.inject) else int(a.inject), int(a.end)))
    o = score(exp, cases, [('mult', s) for s in (0, .01, .02)]).merge(ref, on=['run', '조건'], suffixes=('', '_ref'))
    d = (o['포인트(pt)'] - o['점수']).abs().max(); same = (o['결과'] == o['결과_ref']).all()
    print(f"확인: {len(o)}/{len(ref)}건, 합 {o['포인트(pt)'].sum():.1f} ↔ results.json {ref['점수'].sum():.1f}, 점수 차이 최대 {d:.3f}, 결과 같음 {same}")
    return 0 if len(o) == len(ref) and d < 0.011 and same else 1


def main(exp, report=False):
    out = REPO / 'outputs' / exp
    if (out / 'v6_scores.csv').exists() and not report:
        sys.exit(f'outputs/{exp}/v6_scores.csv가 이미 있음: v6는 모델마다 한 번만 채점한다')
    plan = pd.read_csv(REPO / 'aop_v6' / 'scenarios_plan_v6.csv').set_index('name'); ans = pd.read_csv(REPO / 'data' / 'contest_format_v6' / 'answers.csv')
    ans['run'] = ans.file.str[:-4]; src = ans.run.str.replace(r'_o\d+$', '', regex=True)
    ans['묶음'] = [plan.note[s].split()[1].strip(';') for s in src]; ans.loc[ans.run == 'NORMAL_long2400_r07_ic1', '묶음'] = '참고(정상 2400초 전체)'
    ans['sev'] = [float(re.search(r'_s([\d.]+)_', r)[1]) * (100 if r.startswith('POSRV') else 1) if '_s' in r else np.nan for r in ans.run]
    cases = [(r.run, REPO / 'data' / 'contest_format_v6' / r.file, r.label, None if pd.isna(r.inject) else int(r.inject), int(r.end)) for r in ans.itertuples()]
    conds = [('mult', 0), ('mult', .01), ('mult', .02), ('mult', .03), ('add', .01)]
    if not report:
        score(exp, cases, conds).to_csv(out / 'v6_scores.csv', index=False, encoding='utf-8-sig')
    o = pd.read_csv(out / 'v6_scores.csv').drop(columns=['묶음', 'sev'], errors='ignore').merge(ans[['run', '묶음', 'sev']], on='run')
    o.to_csv(out / 'v6_scores.csv', index=False, encoding='utf-8-sig')
    F, N = o[o['정답'] != 'NORMAL'], o[(o['정답'] == 'NORMAL') & (o['묶음'] == 'D')]; main3 = ['mult 0%', 'mult 1%', 'mult 2%']; M = F[F['조건'].isin(main3)]
    assert F.run.nunique() == 25 and N.run.nunique() == 5
    tab = lambda d, by: d.assign(_c=d['조건']).groupby(by, observed=True).apply(lambda x: pd.Series({'run': x.run.nunique(), '점수/run': x['포인트(pt)'].mean(), '합(노이즈 평균)': x['포인트(pt)'].sum() / x['_c'].nunique(),
        **{k: int((x['결과'] == k).sum()) for k in ('정답', '오진', '오경보', '미탐지')}, '지연': x['지연(초)'].mean()}), include_groups=False).round(2)
    total = M['포인트(pt)'].sum() / 3; nfa = int((N[N['조건'].isin(main3)]['결과'] == '오경보').sum()); mis = int((M['결과'] == '오진').sum())
    print('\n조건별 (고장 25개)\n', tab(F, '조건').to_string(), '\n\n묶음별 (0·1·2 %)\n', tab(M, '묶음').to_string(), '\n\n종류별\n', tab(M, '정답').to_string(),
          '\n\n강도별\n', tab(M.assign(강도=np.where(M.sev <= 2, '2 이하', '3 이상')), '강도').to_string())
    print('\nrun별 점수\n', F.pivot_table(index=['묶음', 'run'], columns='조건', values='포인트(pt)')[[f'{k} {s * 100:g}%' for k, s in conds]].to_string())
    print('\n정답이 아닌 것\n', o[~o['결과'].isin(['정답', '정상 유지'])][['묶음', 'run', '조건', '결과', '첫 판정(초)', '첫 판정 라벨', '주입(초)']].to_string(index=False))
    print('\n정상\n', o[o['정답'] == 'NORMAL'].pivot_table(index=['묶음', 'run'], columns='조건', values='결과', aggfunc='first').to_string())
    ok = total >= 310 and nfa == 0 and mis == 0
    print(f"\n주 점수 {total:.1f} / 375 (기준 310), 정상 오경보 {nfa}, 오진 {mis} → {'통과' if ok else '미달'}")
    json.dump({'실험': exp, '주 점수': round(total, 2), '만점': 375, '정상 오경보(0·1·2 %)': nfa, '오진(0·1·2 %)': mis, '통과': bool(ok),
               '조건별 합': F.groupby('조건')['포인트(pt)'].sum().round(2).to_dict()}, open(out / 'v6_summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    sys.exit(verify(sys.argv[1]) if '--verify' in sys.argv else main(sys.argv[1], '--report' in sys.argv))
