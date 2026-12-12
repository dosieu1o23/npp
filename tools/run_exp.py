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


def set_values(src, values):
    # 맨 앞 칸에서 시작하는 `이름 = 값` 줄의 값만 바꾼다 (뒤의 주석은 남김). 정확히 한 줄이어야 한다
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
    c['source'] = set_values(''.join(c['source']), {'EXP': repr(exp)} if analyze else EXPS[exp]).splitlines(keepends=True)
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
