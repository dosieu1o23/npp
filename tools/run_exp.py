"""train.ipynb(또는 analyze.ipynb)를 실험 설정으로 바꾼 사본을 만들어 끝까지 실행한다. 루트 노트북은 건드리지 않는다(E8_N12 그대로).
실행이 끝난 사본(출력 포함)은 outputs/<EXP>/에 저장된다.

사용 (저장소 맨 위에서)
  .venv/bin/python tools/run_exp.py E13_lr              # 학습 + 채점
  .venv/bin/python tools/run_exp.py E13_lr --analyze    # 강건성 분석 (analyze.ipynb)
"""
import json, re, sys, time
from pathlib import Path
from queue import Empty
from jupyter_client.manager import start_new_kernel

REPO = Path(__file__).resolve().parents[1]
LR = "{'factor': 0.5, 'patience': 8, 'min_lr': 1e-4}"
NOTE = {'E13_lr': '학습률을 val 손실이 8 epoch 안 낮아지면 절반으로(0.001 → 최저 0.0001)', 'E14_dropout': 'Dense(20) 뒤에 Dropout 0.2'}
EXPS = {}
for base, change in [('E13_lr', {'LR_PLATEAU': LR}), ('E14_dropout', {'DROPOUT': '0.2'})]:
    for suffix, seeds in [('', '[0, 1, 2]'), ('_s345', '[3, 4, 5]')]:
        EXPS[base + suffix] = {'EXP': repr(base + suffix), 'LOAD_FROM': 'None', 'SEEDS': seeds, **change,
                               'EXP_NOTE': repr(f"E8_N12 설정(시드 {'·'.join(re.findall(r'[0-9]', seeds))})에서 {NOTE[base]} (계획 10-11)")}

# 최종 제출(계획 12): E8_N12를 처음부터 다시 학습해, 학습 과정이 들어 있는 노트북과 모델을 함께 만든다. check가 PASS면 Team5/model/에 복사된다
EXPS['E8_N12_final'] = {'EXP': "'E8_N12_final'", 'LOAD_FROM': 'None', 'SEEDS': '[0, 1, 2]', 'SUBMIT': 'True',
                        'EXP_NOTE': repr('최종 제출: E8_N12 설정 그대로 처음부터 학습 (계획 12)')}

# 변수 실험(계획 10-3): VARS는 여러 줄이라 set_values 대신 '_vars_add'로 목록 끝에 더한다
G3 = ['HPORV', 'WPORV', 'BPORV', 'CAUTRDC', 'XSEBAL', 'BHTV', 'QNET', 'WHPT', 'URHXUT']
for suffix, seeds in [('', '[0, 1, 2]'), ('_s345', '[3, 4, 5]')]:
    EXPS['G3_vars_opt' + suffix] = {'EXP': repr('G3_vars_opt' + suffix), 'LOAD_FROM': 'None', 'SEEDS': seeds, '_vars_add': G3,
                                    'EXP_NOTE': repr(f"E8_N12 설정(시드 {'·'.join(re.findall(r'[0-9]', seeds))})에서 입력 변수 33 → 42개(팀원 G3 9개 추가) (계획 10-3)")}
    EXPS['G3b_bhtv' + suffix] = {'EXP': repr('G3b_bhtv' + suffix), 'LOAD_FROM': 'None', 'SEEDS': seeds, '_vars_add': ['BHTV'],
                                 'EXP_NOTE': repr(f"E8_N12 설정(시드 {'·'.join(re.findall(r'[0-9]', seeds))})에서 입력 변수 33 → 34개(BHTV 추가) (계획 10-3)")}
    EXPS['G2_vars_add' + suffix] = {'EXP': repr('G2_vars_add' + suffix), 'LOAD_FROM': 'None', 'SEEDS': seeds,
                                    '_vars_add': ['WNETLD', 'ZINST38', 'PLETDB', 'BPV145'],
                                    'EXP_NOTE': repr(f"E8_N12 설정(시드 {'·'.join(re.findall(r'[0-9]', seeds))})에서 입력 변수 33 → 37개(팀원 G2 4개 추가) (계획 10-3)")}
    # 같은 머신(Windows WSL) 비교용 기준: E8_N12 설정 그대로 다시 학습 (E8_N12는 Mac에서 학습했다)
    EXPS['E8_N12_wsl' + suffix] = {'EXP': repr('E8_N12_wsl' + suffix), 'LOAD_FROM': 'None', 'SEEDS': seeds,
                                   'EXP_NOTE': repr(f"E8_N12 설정(시드 {'·'.join(re.findall(r'[0-9]', seeds))}) 그대로 WSL에서 다시 학습 — G 실험의 같은 머신 기준 (계획 10-3)")}
# 최종 제출(G2 채택 후): G2_vars_add 설정을 처음부터 다시 학습. check가 PASS면 Team5/model/에 복사된다
EXPS['G2_final'] = {'EXP': "'G2_final'", 'LOAD_FROM': 'None', 'SEEDS': '[0, 1, 2]', 'SUBMIT': 'True',
                    '_vars_add': ['WNETLD', 'ZINST38', 'PLETDB', 'BPV145'],
                    'EXP_NOTE': repr('최종 제출: G2_vars_add 설정(입력 변수 37개) 그대로 처음부터 학습')}

# 10-5 F2: train 정상 NORMAL_long1500_r01을 300·600행부터 잘라 '기록이 늦게 시작한 정상'으로 train에 더한다 (G2 위에서)
G2 = ['WNETLD', 'ZINST38', 'PLETDB', 'BPV145']
F2_PATCH = [("samples = {n: contest.read_data(KIT / 'samples'",
             "LATE_CROPS = {'NORMAL_long1500_r01': [300, 600]}   # F2(계획 10-5): train 정상을 이 행부터 잘라 train에 더함\n"
             "for b, offs in LATE_CROPS.items():\n"
             "    assert meta.loc[b, 'split'] == 'train' and meta.loc[b, 'label'] == 'NORMAL', b\n"
             "    for off in offs:\n"
             "        nm = f'{b}@{off}'\n"
             "        runs[nm] = runs[b][off:]\n"
             "        meta.loc[nm] = meta.loc[b]\n"
             "        meta.loc[nm, 'end_row'] = len(runs[nm]) - 1\n"
             "print('늦게 시작한 정상 조각 (train):', [n for n in meta.index if '@' in n])\n\n"
             "samples = {n: contest.read_data(KIT / 'samples'")]
# 10-4 H: 증상 시작 라벨 = min(기존 onset_noise1, 입력 변수 중 기준 정상 궤적에서 처음 벗어난 시각). 팀원 2장의 식, 시각은 행 번호로 셈
H_PATCH = [("usecols=VARS)", "usecols=VARS + ['KCNTOMS'])"),
           ("    runs[name] = d[VARS].iloc[:end + 1].to_numpy(dtype=np.float64)\n",
            "    runs[name] = d[VARS].iloc[:end + 1].to_numpy(dtype=np.float64)\n"
            "    kcs[name] = d['KCNTOMS'].iloc[:end + 1].to_numpy(dtype=np.float64)\n"),
           ("runs = {}\n", "runs, kcs = {}, {}\n"),
           ("samples = {n: contest.read_data(KIT / 'samples'",
            "# H_onset(계획 10-4): 기준 정상 궤적(KCNTOMS로 맞춤)과의 차이가 문턱을 3초 연속 넘은 첫 행. v1(ic1)은 시작 상태가 달라 기존 라벨 유지\n"
            "REF_PARTS = {'v3': ['NORMAL_long1500_r01'], 'v5': [f'NORMAL_long3000_r01_{k}' for k in 'abcde'], 'v1': list(meta.index[meta.split == 'extra'])}   # v1 = ic1 정상 900초\n"
            "ONSET_REF = {'v2': 'v3', 'v3': 'v3', 'v4': 'v3', 'v5': 'v5', 'v5b': 'v5', 'v1': 'v1'}\n"
            "REFS = {k: (np.concatenate([runs[n] for n in v]), np.concatenate([kcs[n] for n in v])) for k, v in REF_PARTS.items()}\n"
            "def input_onset(name, consec=3):\n"
            "    m, x, kc = meta.loc[name], runs[name], kcs[name]\n"
            "    ref_x, ref_kc = REFS[ONSET_REF[m.ver]]\n"
            "    yref = np.stack([np.interp(kc, ref_kc, ref_x[:, j], left=np.nan, right=np.nan) for j in range(len(VARS))], 1)\n"
            "    d, t = np.abs(x - yref), np.arange(len(x))\n"
            "    pre, post = (t >= 5) & (t < m.inject_row), t >= m.inject_row\n"
            "    pre_max = np.array([np.nanmax(c) if np.any(~np.isnan(c)) else np.nan for c in d[pre].T])\n"
            "    with np.errstate(invalid='ignore'):\n"
            "        thr = np.maximum(np.maximum(3 * np.nan_to_num(pre_max, nan=np.inf), 0.011), 0.01 * np.abs(yref))\n"
            "        over = post[:, None] & (d > thr)\n"
            "    best = (np.inf, '')\n"
            "    for j in range(len(VARS)):\n"
            "        hit = np.nonzero(np.convolve(over[:, j], np.ones(consec), 'valid') >= consec)[0]\n"
            "        if len(hit) and hit[0] < best[0]:\n"
            "            best = (int(hit[0]), VARS[j])\n"
            "    return best\n"
            "meta['onset_row_meta'] = meta['onset_row']\n"
            "H_FAULT = [n for n in meta.index if meta.loc[n, 'label'] != 'NORMAL' and meta.loc[n, 'ver'] in ONSET_REF]\n"
            "io = {n: input_onset(n) for n in H_FAULT}\n"
            "for n, (r, v) in io.items():\n"
            "    if np.isfinite(r):\n"
            "        meta.loc[n, 'onset_row'] = max(meta.loc[n, 'inject_row'], min(meta.loc[n, 'onset_row'], r))\n"
            "_f = meta.loc[H_FAULT]\n"
            "_sh = _f.onset_row_meta - _f.onset_row\n"
            "print('증상 시작 라벨 변화(입력 변수 기준으로 앞당김, 초):')\n"
            "print(pd.DataFrame({'run': _f.groupby('label').size(), '앞당긴 run': (_sh > 0.5).groupby(_f.label).sum(),\n"
            "                    '기존 지연 평균': (_f.onset_row_meta - _f.inject_row).groupby(_f.label).mean(),\n"
            "                    '새 지연 평균': (_f.onset_row - _f.inject_row).groupby(_f.label).mean(),\n"
            "                    '앞당긴 초 최대': _sh.groupby(_f.label).max()}).round(1))\n"
            "print('먼저 반응한 입력 변수:', pd.Series({n: v for n, (r, v) in io.items() if np.isfinite(r)}).value_counts().head(8).to_dict())\n"
            "RESULTS['onset_shift'] = {n: float(s) for n, s in _sh.items()}\n\n"
            "samples = {n: contest.read_data(KIT / 'samples'")]
for suffix, seeds in [('', '[0, 1, 2]'), ('_s345', '[3, 4, 5]')]:
    sd = '·'.join(re.findall(r'[0-9]', seeds))
    EXPS['F2_late_crops' + suffix] = {'EXP': repr('F2_late_crops' + suffix), 'LOAD_FROM': 'None', 'SEEDS': seeds, '_vars_add': G2, '_patch': F2_PATCH,
                                      'EXP_NOTE': repr(f'G2_vars_add 설정(시드 {sd})에서 train 정상 NORMAL_long1500_r01의 @300·@600 조각 추가 (계획 10-5)')}
    EXPS['H_onset' + suffix] = {'EXP': repr('H_onset' + suffix), 'LOAD_FROM': 'None', 'SEEDS': seeds, '_vars_add': G2, '_patch': H_PATCH,
                                'EXP_NOTE': repr(f'G2_vars_add 설정(시드 {sd})에서 증상 시작 라벨을 입력 변수 기준으로 앞당김 (계획 10-4)')}
# 10-2 G1: 파생 변수 D_CHG_NET = WCHGNO − WNETCH를 입력에 더한다(진단기가 계산). runs에는 원 변수(RAW_VARS)를 두고,
# 노이즈는 원값에 넣은 뒤 to_inputs로 입력 변수(파생 포함)를 만든다. 정규화·노이즈 판별 문턱은 입력 변수 기준(진단기와 같음)
G1_PATCH = [("# E4_noZ15(계획 8-5)",
             "DERIVED = {'D_CHG_NET': ('WCHGNO', 'WNETCH')}   # G1(계획 10-2): 파생 변수 = a − b (진단기가 계산)\n"
             "RAW_VARS = list(dict.fromkeys([v for v in VARS if v not in DERIVED] + [x for ab in DERIVED.values() for x in ab]))   # 대회에 요청할 CNS 변수\n"
             "RIX = {v: i for i, v in enumerate(RAW_VARS)}\n"
             "def to_inputs(raw):\n"
             "    # (T, RAW_VARS) 원값 → (T, VARS) 모델 입력 변수 (파생 변수 계산)\n"
             "    return np.stack([raw[:, RIX[DERIVED[v][0]]] - raw[:, RIX[DERIVED[v][1]]] if v in DERIVED else raw[:, RIX[v]] for v in VARS], 1)\n"
             "# E4_noZ15(계획 8-5)"),
            ("usecols=VARS)", "usecols=RAW_VARS)"),
            ("runs[name] = d[VARS].iloc", "runs[name] = d[RAW_VARS].iloc"),
            ("allv = np.concatenate(list(runs.values()))", "allv = np.concatenate([to_inputs(a) for a in runs.values()])"),
            ("all(v in s.columns for v in VARS)", "all(v in s.columns for v in RAW_VARS)"),
            ("    # (T, F) 원값 → (T, W, 2F)\n", "    # (T, F) 원값 → (T, W, 2F)\n    a = to_inputs(a)                     # G1: 원값(RAW_VARS) → 입력 변수(파생 포함)\n"),
            ("lo, den = fit_norm(runs[r] for r in tr_runs)", "lo, den = fit_norm(to_inputs(runs[r]) for r in tr_runs)"),
            ("raw_tr = np.concatenate([runs[r] for r in tr_runs])", "raw_tr = np.concatenate([to_inputs(runs[r]) for r in tr_runs])"),
            ("noise_sigma(runs[r]) for r in tr_runs + va_runs", "noise_sigma(to_inputs(runs[r])) for r in tr_runs + va_runs"),
            ("P.clean = is_clean(a)", "P.clean = is_clean(to_inputs(a))"),
            ("[VARS].to_numpy(float)", "[RAW_VARS].to_numpy(float)", 8),
            ("dict(zip(VARS, row.tolist()))", "dict(zip(RAW_VARS, row.tolist()))"),
            ("'input': {'variables': VARS, 'window_sec'",
             "'input': {'variables': VARS, 'raw_variables': RAW_VARS, 'derived': {k: list(v) for k, v in DERIVED.items()}, 'window_sec'")]
for suffix, seeds in [('', '[0, 1, 2]'), ('_s345', '[3, 4, 5]')]:
    sd = '·'.join(re.findall(r'[0-9]', seeds))
    EXPS['G1_dchgnet' + suffix] = {'EXP': repr('G1_dchgnet' + suffix), 'LOAD_FROM': 'None', 'SEEDS': seeds, '_vars_add': G2 + ['D_CHG_NET'], '_patch': G1_PATCH,
                                   'EXP_NOTE': repr(f'G2_vars_add 설정(시드 {sd})에서 파생 변수 D_CHG_NET = WCHGNO − WNETCH 추가 (입력 38개, 요청 37개) (계획 10-2)')}
# 계획 11 약점 6: POSRV 빠른 확정 0.99 × 3초 → 2초. G2 모델을 그대로 불러온다(재학습 없음)
for suffix, seeds in [('', '[0, 1, 2]'), ('_s345', '[3, 4, 5]')]:
    sd = '·'.join(re.findall(r'[0-9]', seeds))
    EXPS['P2_posrv2' + suffix] = {'EXP': repr('P2_posrv2' + suffix), 'LOAD_FROM': repr('G2_vars_add' + suffix), 'SEEDS': seeds, '_vars_add': G2,
                                  'RULE_FAST': "{'POSRV[VO]': (0.99, 2)}",
                                  'EXP_NOTE': repr(f'G2_vars_add 모델(시드 {sd}) 그대로, POSRV 빠른 확정만 0.99 × 3초 → 2초 (계획 11 약점 6, 재학습 없음)')}
# 계획 11 E15_v7: G2 설정에서 데이터만 v7을 더한다(train = v7 A·B·C 29 + v6 ic1 정상 900~1790행 조각 1).
# 어려운 val(val_hard)·봉인 시험(sealed)은 노트북이 읽지 않는다. 어려운 val은 tools/score_hard.py로 따로 채점
V7_PATCH = [("meta = meta[meta.split != 'exclude'].set_index('file')",
             "meta = meta[~meta.split.isin(['exclude', 'val_hard', 'sealed'])].set_index('file')   # E15_v7: 어려운 val·봉인 시험은 읽지 않음")]
for suffix, seeds in [('', '[0, 1, 2]'), ('_s345', '[3, 4, 5]')]:
    sd = '·'.join(re.findall(r'[0-9]', seeds))
    EXPS['E15_v7' + suffix] = {'EXP': repr('E15_v7' + suffix), 'LOAD_FROM': 'None', 'SEEDS': seeds, '_vars_add': G2, '_patch': V7_PATCH,
                               'DATA_VERS': "['v2', 'v3', 'v4', 'v5', 'v5b', 'v1', 'v7']",
                               'EXP_NOTE': repr(f'G2_vars_add 설정(시드 {sd})에서 데이터만 v7 train 29개 + v6 ic1 정상 900~1790행 조각 추가 (계획 11)')}
# E15_v7 모델(시드 0·1·2) 그대로 POSRV 빠른 확정만 2초(P2와 같은 변경). 봉인 시험은 이것과 P2_posrv2(= G2_final 가중치 + 2초)로 한 번씩
EXPS['E15_v7_P2'] = {'EXP': "'E15_v7_P2'", 'LOAD_FROM': "'E15_v7'", 'SEEDS': '[0, 1, 2]', '_vars_add': G2, '_patch': V7_PATCH,
                     'DATA_VERS': "['v2', 'v3', 'v4', 'v5', 'v5b', 'v1', 'v7']", 'RULE_FAST': "{'POSRV[VO]': (0.99, 2)}",
                     'EXP_NOTE': repr('E15_v7 모델(시드 0·1·2) 그대로, POSRV 빠른 확정만 0.99 × 3초 → 2초 (계획 11, 재학습 없음)')}
VARS_END = "'WCHGNO', 'WNETCH']"


def set_values(src, values):
    # 맨 앞 칸에서 시작하는 `이름 = 값` 줄의 값만 바꾼다 (뒤의 주석은 남김). 정확히 한 줄이어야 한다
    values = dict(values)
    add = values.pop('_vars_add', None)
    if add:
        assert src.count(VARS_END) == 1, 'VARS 끝을 찾지 못함'
        src = src.replace(VARS_END, VARS_END[:-1] + ', ' + ', '.join(repr(v) for v in add) + ']')
    for k, v in values.items():
        src, n = re.subn(rf"^{k} = ('[^'\n]*'|\[[^\]\n]*\]|\{{[^}}\n]*\}}|[^\s#]+)", lambda m: f'{k} = {v}', src, flags=re.M)
        assert n == 1, f'{k} 줄이 {n}개'
    return src


def lines(t):
    ls = t.split('\n')
    return [l + '\n' for l in ls[:-1]] + ([ls[-1]] if ls[-1] else [])


def save(nb, path):
    path.write_text(json.dumps(nb, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def run_cell(kc, c, i):
    msg_id, outs, err, t0 = kc.execute(''.join(c['source']), store_history=True), [], None, time.time()
    while True:
        try:
            msg = kc.get_iopub_msg(timeout=900)
        except Empty:
            raise RuntimeError(f'cell {i}: 15분 동안 출력 없음')
        if msg['parent_header'].get('msg_id') != msg_id:
            continue
        t, ct = msg['msg_type'], msg['content']
        if t == 'status' and ct['execution_state'] == 'idle':
            break
        if t == 'execute_input':
            c['execution_count'] = ct['execution_count']
        elif t == 'stream':
            if outs and outs[-1]['output_type'] == 'stream' and outs[-1]['name'] == ct['name']:
                outs[-1]['text'] = lines(''.join(outs[-1]['text']) + ct['text'])
            else:
                outs.append({'output_type': 'stream', 'name': ct['name'], 'text': lines(ct['text'])})
        elif t in ('display_data', 'execute_result'):
            o = {'output_type': t, 'data': {k: (lines(v) if isinstance(v, str) and not k.startswith('image/') else v) for k, v in ct['data'].items()},
                 'metadata': ct.get('metadata', {})}
            if t == 'execute_result':
                o['execution_count'] = ct['execution_count']
            outs.append(o)
        elif t == 'error':
            outs.append({'output_type': 'error', 'ename': ct['ename'], 'evalue': ct['evalue'], 'traceback': ct['traceback']}); err = ct
    c['outputs'] = outs
    print(f'cell {i:2d} {time.time() - t0:6.1f}s', f"ERROR {err['ename']}: {err['evalue']}" if err else '', flush=True)
    return err is None


def main(exp, analyze):
    name = 'analyze.ipynb' if analyze else 'train.ipynb'
    nb = json.loads((REPO / name).read_text(encoding='utf-8'))
    code = [i for i, c in enumerate(nb['cells']) if c['cell_type'] == 'code']
    for i in code:
        nb['cells'][i].update(outputs=[], execution_count=None)
    hit = [i for i in code if re.search(r"^EXP = '", ''.join(nb['cells'][i]['source']), flags=re.M)]
    assert len(hit) == 1, hit
    c = nb['cells'][hit[0]]
    values = {'EXP': repr(exp)} if analyze else dict(EXPS[exp])
    for p in values.pop('_patch', []):   # 설정 칸 밖의 코드 바꾸기: old가 코드 셀 전체에서 정확히 n번(기본 1) 나와야 한다
        old, new, n = (*p, 1) if len(p) == 2 else p
        got = sum(''.join(nb['cells'][i]['source']).count(old) for i in code)
        assert got == n, f'패치 위치가 {got}곳(예상 {n}): {old[:40]!r}'
        for i in code:
            cc = nb['cells'][i]
            if old in ''.join(cc['source']):
                cc['source'] = ''.join(cc['source']).replace(old, new).splitlines(keepends=True)
    c['source'] = set_values(''.join(c['source']), values).splitlines(keepends=True)
    out = REPO / 'outputs' / exp
    if not analyze and (out / 'results.json').exists():
        sys.exit(f'outputs/{exp}/에 이미 결과가 있음')
    km, kc = start_new_kernel(kernel_name='python3', cwd=str(REPO))
    try:
        ok = all(run_cell(kc, nb['cells'][i], i) for i in code[:-1])   # 마지막 셀(루트 노트북을 복사)은 건너뛰고 아래에서 사본을 직접 저장
    finally:
        kc.stop_channels(); km.shutdown_kernel(now=True)
    out.mkdir(parents=True, exist_ok=True)
    save(nb, out / (name if ok else name.replace('.ipynb', '_error.ipynb')))
    print('끝' if ok else '실패', exp, name, flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], '--analyze' in sys.argv))
