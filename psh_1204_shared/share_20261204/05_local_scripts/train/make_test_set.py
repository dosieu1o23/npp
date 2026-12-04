# -*- coding: utf-8 -*-
"""test 시나리오(split_v2의 test 10개)를 평가 형식 그대로 + 곱셈 가우시안 노이즈 1%·2% 사본으로 만들고 정답표를 쓴다.
→ work/v2/test_set/*.csv, answers_test.csv. 이후 contest.py score <TeamN> work/v2/test_set/answers_test.csv
노이즈는 KCNTOMS 이외 모든 열에 입힌다(평가 노이즈 형태는 비공개라 학습과 같은 형태로 가정)."""
import os
import numpy as np
import pandas as pd
import common as C

src = os.path.join(C.ROOT, 'data', 'contest_format_v2')
out = os.path.join(C.WORK, 'test_set')
os.makedirs(out, exist_ok=True)
ans = pd.read_csv(os.path.join(src, 'answers.csv'), dtype=str, keep_default_na=False)
sp = pd.read_csv(os.path.join(C.VARSEL, 'split_v2.csv'))
test = set(sp[sp.split == 'test'].file)
rows = []
for _, r in ans.iterrows():
    name = r['file'].replace('.csv', '')
    if name not in test:
        continue
    d = pd.read_csv(os.path.join(src, r['file']))
    for sig in [0.0, 0.01, 0.02]:
        fn = f'{name}_n{int(sig * 100)}.csv'
        e = d.copy()
        if sig > 0:
            rng = np.random.default_rng(C.noise_seed(name, sig, base=11))
            cols = [c for c in e.columns if c != 'KCNTOMS']
            e[cols] = e[cols].to_numpy(float) * (1 + sig * rng.standard_normal((len(e), len(cols))))
        e.to_csv(os.path.join(out, fn), index=False)
        rows.append(dict(file=fn, label=r['label'], inject=r['inject'], end=r['end']))
pd.DataFrame(rows).to_csv(os.path.join(out, 'answers_test.csv'), index=False)
print(len(rows), 'files →', out, sorted(test))
