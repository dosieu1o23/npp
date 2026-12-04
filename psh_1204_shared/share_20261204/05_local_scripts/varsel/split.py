"""시나리오 단위 분할: AOP별로 강도 그룹(같은 강도 반복은 한 그룹)을 정렬해
양 끝(최약·최강)은 train에 두고, 사이에서 val·test를 고르게 뽑는다."""
import pandas as pd, numpy as np, sys
m = pd.read_csv(sys.argv[1])
m['aop'] = m.file.str.split('_').str[0]
m['grp'] = m.file.str.split('_').str[1]
rows = []
for aop, g in m.groupby('aop'):
    if aop == 'NORMAL':
        rows += [(f, 'train') for f in g.file]; continue
    sev = g.groupby('grp').severity.first()
    # TCS의 severity는 BHTV 값(클수록 약함) → 파일명의 s(닫힌 정도)로 정렬
    order = sorted(sev.index, key=lambda k: float(k[1:]))
    n = len(order)
    test_pos = [round(q * (n - 1)) for q in (0.35, 0.65)]
    val_pos = [round(q * (n - 1)) for q in (0.15, 0.50, 0.80)]
    test_pos = [p if p not in val_pos else p + 1 for p in test_pos]
    for i, k in enumerate(order):
        s = 'val' if i in val_pos else 'test' if i in test_pos else 'train'
        rows += [(f, s) for f in g[g.grp == k].file]
out = pd.DataFrame(rows, columns=['file', 'split']).merge(m[['file', 'label', 'grp']], on='file')
out.to_csv(sys.argv[2], index=False)
print(out.groupby(['label', 'split']).size().unstack(fill_value=0))
print(out.split.value_counts(normalize=True).round(3))
for s in ('val', 'test'):
    print(s, out[out.split == s].groupby('label').grp.apply(lambda x: sorted(set(x))).to_dict())
