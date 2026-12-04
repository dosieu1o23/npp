# -*- coding: utf-8 -*-
"""제출 폴더 만들기: <out>/diagnoser.py, model/(model.npz 하나 + config.json), README.md, train.ipynb, train/(학습 코드 사본).
사용: AOP_VER=v2 python make_team.py E-drop-n2w3 0.9 7 --out ../TeamN [--seeds 0 1 2]"""
import argparse, glob, json, os, shutil
import numpy as np
import common as C

ap = argparse.ArgumentParser()
ap.add_argument('set'); ap.add_argument('p', type=float); ap.add_argument('N', type=int)
ap.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
ap.add_argument('--out', required=True)
args = ap.parse_args()

out = os.path.abspath(args.out)
if os.path.exists(out):
    shutil.rmtree(out)
os.makedirs(os.path.join(out, 'model'))
os.makedirs(os.path.join(out, 'train'))
TPL = os.path.join(C.WORK if C.VER == 'v1' else os.path.dirname(C.WORK), 'submit_template')
for f in ['diagnoser.py', 'README.md', 'train.ipynb']:
    if os.path.exists(os.path.join(TPL, f)):
        shutil.copy(os.path.join(TPL, f), out)
# 모델 파일 하나(model.npz)로 묶는다. 이름: norm_low, norm_scale(공통) + m{번호}_{층}_{w|b}
RENAME = {'c1k': 'conv1_w', 'c1b': 'conv1_b', 'c2k': 'conv2_w', 'c2b': 'conv2_b',
          'd1k': 'dense1_w', 'd1b': 'dense1_b', 'd2k': 'out_w', 'd2b': 'out_b'}
meta, packed = None, {}
for i, k in enumerate(args.seeds, start=1):
    tag = f'{args.set}_s{k}'
    z = np.load(os.path.join(C.WORK, 'models', f'{tag}.npz'))
    assert 'ref' not in z.files, '잔차 입력 모델은 제출 형식에서 지원하지 않음'
    if 'norm_low' in packed:   # 정규화 기준은 train으로만 계산하므로 시드가 달라도 같아야 함
        assert np.array_equal(packed['norm_low'], z['lo']) and np.array_equal(packed['norm_scale'], z['den'])
    packed['norm_low'], packed['norm_scale'] = z['lo'], z['den']
    for old, new in RENAME.items():
        packed[f'm{i}_{new}'] = z[old]
    m = json.load(open(os.path.join(C.WORK, 'models', f'{tag}.json')))
    assert meta is None or m['variables'] == meta['variables']
    meta = m
np.savez(os.path.join(out, 'model', 'model.npz'), **packed)
F = len(meta['variables'])
cfg = {
    'input': {
        'variables': meta['variables'],
        'window_sec': C.W,
        'change_lag_sec': C.LAG,
        'channels': f'변수 {F}개 × [값, 값 − {C.LAG}초 전 값] = {2 * F}채널',
        'normalize': '(값 − norm_low) / norm_scale, train 데이터 최소·최대에 범위 10%씩 여유',
    },
    'model': {
        'type': '1D-CNN',
        'n_models': len(args.seeds),
        'ensemble': '같은 구조를 시드만 바꿔 학습한 모델들의 확률 평균',
        'layers': [
            f'입력 ({C.W}, {2 * F})',
            f'Conv1D 필터 32, 커널 3, relu → ({C.W - 2}, 32)',
            f'Conv1D 필터 32, 커널 3, relu → ({C.W - 4}, 32)',
            '시간 방향 평균 → (32,)',
            'Dense 20, relu → (20,)',
            'Dense 6, softmax → 라벨 6개 확률',
        ],
        'params_per_model': int(sum(packed[k].size for k in packed if k.startswith('m1_'))),
    },
    'confirm_rule': {
        'min_prob': args.p,
        'consecutive_sec': args.N,
        'rule': f'같은 고장 라벨이 확률 ≥ {args.p}로 {args.N}초 연속 1위면 확정, 이후 유지. 그 전에는 NORMAL',
    },
    'training': {
        'source': f'{args.set}, seeds {args.seeds}',
        'noise_augment': meta.get('noise_train'),
        'normal_class_weight_x': meta.get('normal_weight'),
        'optimizer': 'Adam, learning rate 0.001',
        'loss': 'sparse categorical cross-entropy, class weight (balanced, NORMAL ×{})'.format(meta.get('normal_weight')),
        'batch_size': 256,
        'max_epochs': 200,
        'early_stopping': 'val 손실이 15 epoch 동안 낮아지지 않으면 멈추고, 가장 낮았던 epoch의 가중치로 되돌림',
        'per_model': [],
    },
}
# 모델별 학습 결과 (train.py 로그) + epoch별 곡선
log_path = os.path.join(C.WORK, f'train_log_{args.set.replace("-drop", "")}.json')
if not os.path.exists(log_path):
    log_path = os.path.join(C.WORK, f'train_log_{args.set}.json')
log = {r['seed']: r for r in json.load(open(log_path))} if os.path.exists(log_path) else {}
curves = {}
for i, k in enumerate(args.seeds, start=1):
    r = log.get(k, {})
    cfg['training']['per_model'].append({
        'model': f'm{i}', 'seed': k, 'epochs_run': r.get('epochs'), 'best_epoch_saved': r.get('best_epoch'),
        'val_loss': round(r['val_loss'], 4) if 'val_loss' in r else None,
        'val_accuracy': round(r['val_acc'], 4) if 'val_acc' in r else None,
        'train_seconds': r.get('seconds')})
    # 곡선: 같은 설정 재학습판(…h)이 가중치까지 같음을 2026-12-01에 확인함
    for tag in (f'{args.set}_s{k}', f'{args.set}h_s{k}'):
        hp = os.path.join(C.WORK, 'models', f'{tag}_hist.json')
        if os.path.exists(hp):
            h = json.load(open(hp))
            curves[f'm{i}'] = {'seed': k, 'from': tag, **{n: [round(v, 4) for v in h[n]]
                               for n in ('loss', 'val_loss', 'accuracy', 'val_accuracy')}, 'best_epoch': h['best_epoch']}
            break
json.dump(cfg, open(os.path.join(out, 'model', 'config.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
# 학습 코드 사본 (train.ipynb 대신 스크립트 제출; README에 실행 순서)
wk = os.path.dirname(os.path.abspath(__file__))
for f in ['common.py', 'train.py', 'tune.py', 'make_ens.py', 'select_final.py', 'noise_stress.py', 'sample_eval.py', 'checks.py',
          'make_team.py', 'make_test_set.py']:
    shutil.copy(os.path.join(wk, f), os.path.join(out, 'train'))
if curves:
    json.dump({'note': 'epoch별 train/val 손실·정확도. best_epoch의 가중치가 model.npz에 저장됨', **curves},
              open(os.path.join(out, 'train', 'learning_curves.json'), 'w', encoding='utf-8'), ensure_ascii=False)
vs = os.path.join(C.ROOT, 'varsel')
for f in ['load.py', 'filter2.py', 'imp3.py', 'sets5.py', 'split_v2.csv', 'sets_v2.json']:
    shutil.copy(os.path.join(vs, f), os.path.join(out, 'train'))
size = sum(os.path.getsize(p) for p in glob.glob(os.path.join(out, '**', '*'), recursive=True) if os.path.isfile(p))
print('written', out, f'{size / 1e6:.2f} MB', len(cfg['input']['variables']), 'vars')
