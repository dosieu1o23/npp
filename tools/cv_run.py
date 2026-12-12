"""다섯 묶음 교차 확인: train run을 5묶음으로 나눠, 4묶음으로 학습하고 나머지 1묶음(처음 보는 run)을 채점한다.
설정은 outputs/<EXP>/train.ipynb의 것을 그대로 쓴다. 결과는 outputs/<EXP>/cv/<묶음>_<시드>.csv

  .venv/bin/python tools/cv_run.py E13_lr            # 시드 0·1 × 묶음 0~4 (10번 학습). 끊겼다가 다시 실행하면 끝난 것은 건너뛴다
  .venv/bin/python tools/cv_run.py E13_lr 0 0        # 묶음 0, 시드 0만
"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def one(exp, K, SEED, nb_path=None, out_dir=None):
    os.environ.update(CUDA_VISIBLE_DEVICES='-1', TF_CPP_MIN_LOG_LEVEL='3')
    import matplotlib; matplotlib.use('Agg')
    nb = json.load(open(nb_path or REPO / 'outputs' / exp / 'train.ipynb', encoding='utf-8'))
    C = {i: ''.join(c['source']) for i, c in enumerate(nb['cells'])}
    a = "OUT = BASE / 'outputs' / EXP "; assert C[3].count(a) == 1
    g = {'display': lambda *a: None, '__name__': 'cv'}
    exec(C[3].replace(a, f"OUT = Path('{tempfile.mkdtemp()}') / 'cv' "), g); exec(C[5], g); exec(C[7], g)
    assert g['LOAD_FROM'] is None, '학습하는 실험의 노트북이어야 한다'
    import numpy as np, pandas as pd
    meta = g['meta']; sev = lambda r: float((re.search(r'_s([\d.]+)_', r) or [0, 0])[1])
    key = lambda r: r.replace('_ic1', '') if not r.startswith('NORMAL') else r      # startA·ic1 짝은 같은 묶음
    long_ic1 = 'NORMAL_long900_r01_ic1'                                             # 늘 학습에 남긴다
    groups = sorted({key(r) for r in g['tr_runs'] if r != long_ic1}, key=lambda k: (k.split('_')[0], sev(k), k))
    fold = {k: i % 5 for i, k in enumerate(groups)}
    held = [r for r in g['tr_runs'] if r != long_ic1 and fold[key(r)] == K]
    g['tr_runs'] = [r for r in g['tr_runs'] if r not in set(held)]
    for i in (9, 11, 12): exec(C[i], g)
    m = g['make_model'](SEED); h = g['fit'](m, g['xtr'], g['ytr'], g['xes'], g['yes'], verbose=0); w = g['weights_of'](m)
    print('묶음', K, '시드', SEED, 'epoch', len(h['loss']), '고른 epoch', int(np.argmin(h['val_loss'])) + 1, 'val 손실', round(min(h['val_loss']), 4), flush=True)
    rows = []
    for tag, rs in [('처음 보는 train', held), ('val', g['va_runs']), ('val_ic1', g['vi_runs']),
                    ('v2 test', [r for r in g['te_runs'] if meta.loc[r, 'ver'] == 'v2']), ('late', g['lt_runs'])]:
        for r in rs:
            for s in [0.0, .01, .02]:
                o = g['score_one'](r, g['ens_probs']([w], g['add_noise'](g['runs'][r], s, g['noise_seed'](r, s, 3))))
                rows.append((exp, K, SEED, tag, r, meta.loc[r, 'label'], sev(r), meta.loc[r, 'ver'], s, o['result'], o['points'], o['delay'], o['first_label']))
    out = Path(out_dir) if out_dir else REPO / 'outputs' / exp / 'cv'; out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=['기준', 'fold', 'seed', '묶음', 'run', 'label', 'sev', 'ver', '노이즈', '결과', '점수', '지연', '판정']).to_csv(
        out / f'{K}_{SEED}.csv', index=False, encoding='utf-8-sig')


if __name__ == '__main__':
    if len(sys.argv) > 2:
        one(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), *sys.argv[4:6])
    else:      # 학습마다 새 프로세스에서 (메모리를 비우려고)
        for s in (0, 1):
            for k in range(5):
                if (REPO / 'outputs' / sys.argv[1] / 'cv' / f'{k}_{s}.csv').exists():
                    print('묶음', k, '시드', s, '이미 끝남, 건너뜀', flush=True); continue
                subprocess.run([sys.executable, __file__, sys.argv[1], str(k), str(s)], cwd=REPO, check=True)
