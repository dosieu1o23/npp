# -*- coding: utf-8 -*-
"""AI사고진단 팀 경진대회 점검·로컬 채점 프로그램. 경진대회 평가 프로그램과 같은 채점 기준(공지 5절)과 실행 방식을 쓴다.

  python contest.py check TeamN [--csv 시나리오.csv]                 제출 폴더 점검 (PASS/FAIL)
  python contest.py score TeamN samples/scenarios.csv [--out 결과.csv]   로컬 채점

실행 방식: 조 코드는 별도 프로세스에서 GPU 없이 CPU 스레드 1개로 실행. 작업 폴더는 팀 폴더가 아니므로
파일은 __init__(folder)의 folder 기준 경로로 열 것. step(x)의 x에는 variables()로 요청한 변수만 들어감.
probs()(선택)는 step() 바로 뒤에 부르고 실행 시간을 step()에 합산함. 채점에는 쓰지 않음(경진대회 화면 그래프용).
정답표 열: file(시나리오 CSV 경로, 정답표 기준), label(정답 라벨), inject(고장 주입 시각, 초 = 데이터 행 번호,
첫 데이터 행이 0초, NORMAL이면 비움), end(평가 종료 시각, 선택. 비우면 주입 후 300초 또는 파일 끝)
"""
import argparse
import glob
import math
import multiprocessing as mp
import os
import re
import sys
import tempfile
import time
import traceback

sys.dont_write_bytecode = True

# ---------------------------------------------------------------- 채점 기준 (공지 5절)
LABELS = ['NORMAL', 'POSRV[VO]', 'AXBD[LK]', 'LTDN[LK]', 'LTHX[LK]', 'TCS[VC]']  # 고장 종류가 추가되면 늘어남
NORMAL = 'NORMAL'
NOT_SCORED_S = 30     # 시나리오 시작 후 채점하지 않는 시간 (초)
WINDOW_S = 300        # 고장 주입 후 평가 시간 (초)
SPEED_REF_S = 60      # 속도 포인트 기준 (초)
SPEED_MAX = 5.0
TIME_LIMIT_S = 1.0    # step() 1회 제한 시간 (초)
POINTS = {'정답': 10.0, '오진': 0.0, '오경보': -5.0, '미탐지': -10.0, '정상 유지': 0.0}
MAX_MB = 100


def to_judgment(output, seconds, error=False):
    """step() 반환값 하나를 그 시점의 판정으로 바꾼다. 1초 초과, 오류, 라벨이 아닌 값은 NORMAL."""
    if error or seconds is None or seconds > TIME_LIMIT_S or output not in LABELS:
        return NORMAL
    return output


def eval_end(label, inject, n_rows, end=None):
    """평가 종료 시각. 고장 시나리오는 주입 후 300초, end(트립 시각 등), 파일 끝 중 가장 빠른 시각."""
    last = n_rows if end is None else min(int(end), n_rows)
    return last if label == NORMAL else min(int(inject) + WINDOW_S, last)


def speed_points(delay):
    """속도 포인트 = 5 × (1 − 진단 지연 / 60), 최저 0pt."""
    return SPEED_MAX * max(0.0, 1.0 - delay / SPEED_REF_S)


def score_scenario(label, inject, end, judgments):
    """judgments[t] = t초(t번째 데이터 행)의 판정. 시나리오 하나의 결과와 포인트."""
    first = next((t for t in range(NOT_SCORED_S, end) if judgments[t] != NORMAL), None)
    r = {'first': first, 'first_label': None if first is None else judgments[first], 'delay': None, 'hold': None}
    if label == NORMAL:
        r['result'] = '정상 유지' if first is None else '오경보'
    elif first is None:
        r['result'] = '미탐지'
    elif first < inject:
        r['result'] = '오경보'
    else:
        r['delay'] = first - inject
        if judgments[first] == label:
            r['result'] = '정답'
            span = judgments[first:end]
            r['hold'] = sum(j == label for j in span) / len(span)
        else:
            r['result'] = '오진'
    r['points'] = POINTS[r['result']] + (speed_points(r['delay']) if r['result'] == '정답' else 0.0)
    return r


def round_half_up(x):
    """소수점 첫째 자리에서 반올림."""
    return math.floor(x + 0.5)


def summarize(results, seconds):
    """조 하나의 총 포인트와 동점 처리 값. seconds = 모든 step() 실행 시간 (초)."""
    total = sum(r['points'] for r in results)
    holds = [r['hold'] for r in results if r['result'] == '정답']
    return {'total': total, 'total_rounded': round_half_up(total),
            'hold': sum(holds) / len(holds) if holds else 0.0,
            'mean_seconds': sum(seconds) / len(seconds) if seconds else float('inf'),
            'counts': {k: sum(r['result'] == k for r in results) for k in POINTS}}


def rank_key(summary):
    """순위: 반올림한 총 포인트가 높은 순 → 진단 유지율이 높은 순 → step() 평균 실행 시간이 짧은 순."""
    return (-summary['total_rounded'], -summary['hold'], summary['mean_seconds'])


# ---------------------------------------------------------------- 조 코드 실행
WORKER_ENV = {'CUDA_VISIBLE_DEVICES': '-1', 'TF_CPP_MIN_LOG_LEVEL': '3', 'TF_NUM_INTRAOP_THREADS': '1',
              'TF_NUM_INTEROP_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
              'OPENBLAS_NUM_THREADS': '1', 'PYTHONDONTWRITEBYTECODE': '1'}


class TeamError(RuntimeError):
    """조 코드를 불러오지 못했거나, 실행 중 멈추거나 프로세스가 죽음."""


def clean_probs(p):
    """probs() 반환값 → {라벨: 확률}. None은 None. dict가 아니거나, 라벨이 아닌 키, 0~1 밖의 값이면 ValueError."""
    if p is None:
        return None
    if not isinstance(p, dict):
        raise ValueError(f'dict가 아님 ({type(p).__name__})')
    out = {}
    for k, v in p.items():
        if k not in LABELS:
            raise ValueError(f'라벨이 아닌 키 {k!r}')
        v = float(v)
        if not -1e-6 <= v <= 1 + 1e-6:
            raise ValueError(f'{k}의 값 {v}가 0~1 밖')
        out[str(k)] = min(max(v, 0.0), 1.0)
    return out


def _worker(conn, folder, log_path):
    os.environ.update(WORKER_ENV)
    sys.dont_write_bytecode = True
    log = open(log_path, 'w', encoding='utf-8', buffering=1)
    try:
        os.dup2(log.fileno(), 1)
        os.dup2(log.fileno(), 2)
    except OSError:
        pass
    sys.stdout = sys.stderr = log
    cwd = os.path.join(tempfile.gettempdir(), 'aop_contest_cwd')
    os.makedirs(cwd, exist_ok=True)
    os.chdir(cwd)

    import builtins
    import socket
    watching, touched = [False], []
    real_open, real_connect = builtins.open, socket.socket.connect

    def watched_open(file, *args, **kwargs):
        if watching[0]:
            touched.append(f'open({file!r})')
        return real_open(file, *args, **kwargs)

    def watched_connect(sock, address, *args, **kwargs):
        if watching[0]:
            touched.append(f'connect({address!r})')
        return real_connect(sock, address, *args, **kwargs)

    builtins.open = watched_open
    socket.socket.connect = watched_connect
    try:
        try:
            import tensorflow as tf
            tf.config.threading.set_intra_op_parallelism_threads(1)
            tf.config.threading.set_inter_op_parallelism_threads(1)
        except ImportError:
            pass
        import importlib.util
        sys.path.insert(0, folder)
        spec = importlib.util.spec_from_file_location('diagnoser', os.path.join(folder, 'diagnoser.py'))
        module = importlib.util.module_from_spec(spec)
        sys.modules['diagnoser'] = module
        spec.loader.exec_module(module)
        t = time.perf_counter()
        diag = module.Diagnoser(folder)
        init_s = time.perf_counter() - t
        variables = diag.variables()
        if hasattr(variables, 'tolist'):
            variables = variables.tolist()
        if isinstance(variables, tuple):
            variables = list(variables)
        if not isinstance(variables, list):
            variables = repr(variables)
        has_probs = callable(getattr(diag, 'probs', None))
        conn.send(('ok', {'init_s': init_s, 'variables': variables, 'has_probs': has_probs}))
    except BaseException:
        conn.send(('error', traceback.format_exc()))
        return

    while True:
        try:
            msg = conn.recv()
        except EOFError:
            return
        if msg is None:
            return
        cmd, arg = msg
        t = time.perf_counter()
        try:
            if cmd == 'reset':
                diag.reset()
                conn.send(('ok', time.perf_counter() - t))
            else:
                n_before = len(touched)
                probs, probs_error = None, None
                watching[0] = True
                try:
                    out = diag.step(arg)
                    if has_probs:  # step()과 같은 시간 측정·파일 감시 안에서 부름. 오류는 그래프에서만 빠짐
                        try:
                            probs = clean_probs(diag.probs())
                        except Exception as e:
                            probs_error = f'{type(e).__name__}: {e}'[:200]
                finally:
                    watching[0] = False
                seconds = time.perf_counter() - t
                label = str(out) if isinstance(out, str) else None
                conn.send(('ok', (label, repr(out)[:80], seconds, touched[n_before:], probs, probs_error)))
        except BaseException:
            conn.send(('error', (traceback.format_exc(), time.perf_counter() - t)))


class TeamProcess:
    """team = TeamProcess('Team3') → team.variables, team.has_probs, team.reset(), team.step({...}), team.close()
    reset()·step()은 ('ok', 값) 또는 ('error', (traceback, 실행 시간)).
    step()의 'ok' 값 = (라벨 문자열 또는 None, 반환값 repr, 실행 시간(초, probs() 포함), step()·probs() 안의
    파일·네트워크 접근 목록, probs() 결과 {라벨: 확률} 또는 None, probs() 오류 메시지 또는 None)."""

    def __init__(self, folder, init_timeout=600, step_timeout=30):
        self.folder = os.path.abspath(folder)
        name = os.path.basename(self.folder.rstrip('\\/')) or 'team'
        self.log_path = os.path.join(tempfile.gettempdir(), f'aop_contest_{name}.log')
        ctx = mp.get_context('spawn')
        self.conn, child = ctx.Pipe()
        self.proc = ctx.Process(target=_worker, args=(child, self.folder, self.log_path), daemon=True)
        self.proc.start()
        child.close()
        self.step_timeout = step_timeout
        status, payload = self._recv(init_timeout, 'Diagnoser(folder)')
        if status != 'ok':
            self.close()
            raise TeamError(payload)
        self.init_s = payload['init_s']
        self.variables = payload['variables']
        self.has_probs = bool(payload.get('has_probs'))

    def _recv(self, timeout, what):
        try:
            ready = self.conn.poll(timeout)
        except (EOFError, OSError):
            ready = True
        if not ready:
            self.close()
            raise TeamError(f'{what}이(가) {timeout}초 안에 끝나지 않음 (멈춤)')
        try:
            return self.conn.recv()
        except (EOFError, OSError):
            self.close()
            raise TeamError(f'{what} 실행 중 프로세스가 비정상 종료됨 (로그: {self.log_path})')

    def reset(self):
        self.conn.send(('reset', None))
        return self._recv(self.step_timeout, 'reset()')

    def step(self, row):
        self.conn.send(('step', row))
        return self._recv(self.step_timeout, 'step()')

    def close(self):
        try:
            self.conn.send(None)
        except Exception:
            pass
        self.proc.join(timeout=5)
        if self.proc.is_alive():
            self.proc.kill()
            self.proc.join(timeout=5)


def read_data(path):
    """시나리오 CSV (1행 변수 이름, 1초당 1행). 이름 없는 열(줄 끝 쉼표 등)은 뺀다."""
    import pandas as pd
    data = pd.read_csv(path)
    data.columns = [str(c).strip() for c in data.columns]
    return data[[c for c in data.columns if c and not c.startswith('Unnamed')]]


def last_lines(text, n=6):
    return '\n'.join('    ' + line for line in str(text).strip().splitlines()[-n:])


# ---------------------------------------------------------------- check: 제출 폴더 점검
class Report:
    def __init__(self):
        self.levels = []

    def add(self, level, msg):
        self.levels.append(level)
        print(f'[{level}] {msg}', flush=True)

    def finish(self):
        failed = 'FAIL' in self.levels
        n_warn = self.levels.count('WARN')
        print('-' * 60)
        print(f"결과: {'FAIL' if failed else 'PASS'}" + (f' (경고 {n_warn}개)' if n_warn else ''))
        return 1 if failed else 0


def check_inputs(csv_path, variables, report, n_steps):
    import numpy as np
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [csv_path] if csv_path else sorted(
        p for p in glob.glob(os.path.join(here, 'samples', '*.csv')) if os.path.basename(p) != 'scenarios.csv')
    for path in candidates:
        data = read_data(path)
        missing = [v for v in variables if v not in data.columns]
        if missing:
            report.add('WARN', f'{os.path.basename(path)}에 없는 변수 {len(missing)}개: {", ".join(missing[:8])}'
                       + (' …' if len(missing) > 8 else '') + ' → CNS 변수 이름이 맞는지 확인')
            continue
        values = data[variables].to_numpy(dtype=float)
        report.add('PASS', f'입력 데이터: {os.path.basename(path)} ({len(values)}행 중 앞 {min(len(values), n_steps)}행)')
        return values[:n_steps]
    report.add('WARN', '변수가 모두 들어 있는 CSV가 없어 임의 값으로 실행함 (형식·시간만 확인)')
    return 1.0 + 0.01 * np.random.default_rng(0).standard_normal((n_steps, len(variables)))


def check_run(team, variables, values):
    outs, secs, errors, touched, probs = [], [], [], [], []
    status, payload = team.reset()
    if status != 'ok':
        errors.append(('reset()', payload[0]))
    for t, row in enumerate(values):
        status, payload = team.step({v: float(x) for v, x in zip(variables, row)})
        if status == 'ok':
            label, shown, sec, acc, prob, prob_error = payload
            outs.append(label if label is not None else shown)
            secs.append(sec)
            probs.append((t, prob, prob_error))
            if acc:
                touched.append((t, acc))
        else:
            trace, sec = payload
            outs.append(None)
            secs.append(sec)
            errors.append((f'{t}번째 step()', trace))
    return outs, secs, errors, touched, probs


def cmd_check(args, n_steps=300, skip_first=5):
    import numpy as np
    folder = os.path.abspath(args.team)
    report = Report()
    if not os.path.isdir(folder):
        report.add('FAIL', f'폴더가 없음: {folder}')
        return report.finish()
    name = os.path.basename(folder.rstrip('\\/'))
    report.add('PASS' if re.fullmatch(r'Team[1-9]', name) else 'WARN',
               f'폴더 이름: {name}' if re.fullmatch(r'Team[1-9]', name) else f'폴더 이름 {name!r}: TeamN(N = 조 번호)으로 바꿀 것')
    if not os.path.isfile(os.path.join(folder, 'diagnoser.py')):
        report.add('FAIL', 'diagnoser.py가 없음')
        return report.finish()
    for item, kind in (('model', '폴더가'), ('train.ipynb', '파일이'), ('README.md', '파일이')):
        if not os.path.exists(os.path.join(folder, item)):
            report.add('WARN', f'{item} {kind} 없음 (최종 제출 때 필요)')
    if not glob.glob(os.path.join(folder, '*.pdf')):
        report.add('WARN', '발표 자료(PDF)가 없음 (최종 제출 때 필요)')
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(folder) for f in fs) / 2**20
    report.add('FAIL' if size > MAX_MB else 'PASS', f'폴더 크기 {size:.1f} MB' + (' (100 MB 이하여야 함)' if size > MAX_MB else ''))

    print('불러오는 중 ...', flush=True)
    try:
        team = TeamProcess(folder)
    except TeamError as e:
        report.add('FAIL', 'Diagnoser(folder)를 만들지 못함:\n' + last_lines(e, 12))
        return report.finish()
    try:
        report.add('PASS', f'Diagnoser(folder) 생성 {team.init_s:.1f}초')
        variables = team.variables
        if not isinstance(variables, list) or not all(isinstance(v, str) for v in variables):
            report.add('FAIL', f'variables()는 문자열 리스트를 돌려줘야 함: {str(variables)[:80]}')
            return report.finish()
        if not variables:
            report.add('FAIL', 'variables()가 빈 리스트임')
        elif len(set(variables)) != len(variables):
            report.add('WARN', f'variables()에 중복된 이름이 있음 ({len(variables)}개 중 서로 다른 것 {len(set(variables))}개)')
        else:
            report.add('PASS', f'variables() {len(variables)}개')
        if any(v.upper() == 'KCNTOMS' for v in variables):
            report.add('FAIL', 'KCNTOMS(시간)는 입력으로 쓸 수 없음')
        if 'FAIL' in report.levels:
            return report.finish()

        values = check_inputs(args.csv, variables, report, n_steps)
        print(f'step() {len(values)}번 실행 중 ...', flush=True)
        outs, secs, errors, touched, probs = check_run(team, variables, values)
        where = 'step()·probs()' if team.has_probs else 'step()'
        if errors:
            where, trace = errors[0]
            report.add('FAIL', f'오류 {len(errors)}번 (처음: {where}):\n' + last_lines(trace))
        bad = sorted({o for o in outs if o is not None and o not in LABELS})
        if bad:
            report.add('FAIL', f'라벨이 아닌 반환값: {", ".join(bad[:5])} (가능: {", ".join(LABELS)})')
        elif not errors:
            report.add('PASS', f'반환값이 모두 라벨임 (나온 라벨: {", ".join(sorted(set(outs), key=LABELS.index))})')
        ms = np.array(secs) * 1000
        timing = (f'step() 실행 시간{" (probs() 포함)" if team.has_probs else ""}: 평균 {ms.mean():.1f} ms, '
                  f'상위 1% {np.percentile(ms, 99):.1f} ms, 최대 {ms.max():.1f} ms')
        n_slow = int((ms > TIME_LIMIT_S * 1000).sum())
        if np.percentile(ms, 99) > TIME_LIMIT_S * 1000:
            report.add('FAIL', timing + f' → 1초 초과 {n_slow}번 (넘은 시점은 NORMAL로 처리됨)')
        else:
            report.add('WARN' if n_slow else 'PASS', timing + (f' → 1초 초과 {n_slow}번 (넘은 시점은 NORMAL로 처리됨)' if n_slow else ''))
        late = [(t, acc) for t, acc in touched if t >= skip_first]
        if late:
            report.add('FAIL', f'{where} 안에서 파일·네트워크 접근 {len(late)}번 (처음: {late[0][0]}번째 step(), {late[0][1][0]})')
        elif touched:
            report.add('WARN', f'처음 {skip_first}번의 {where} 안에서 파일 접근: {touched[0][1][0]}')
        else:
            report.add('PASS', f'{where} 안에서 파일·네트워크 접근 없음')
        if not team.has_probs:
            report.add('PASS', 'probs() 없음 (선택: 경진대회 그래프에는 라벨만 나옴)')
        else:
            bad_probs = [(t, e) for t, _, e in probs if e]
            n_probs = sum(1 for _, p, _ in probs if p)
            if bad_probs:
                report.add('WARN', f'probs() 형식 오류·예외 {len(bad_probs)}번 (처음: {bad_probs[0][0]}번째 step() 뒤, '
                                   f'{bad_probs[0][1]}) → 그 시점은 그래프에서 빠짐, 채점과 무관')
            else:
                report.add('PASS', f'probs() 형식 맞음 (확률 {n_probs}번, None {len(probs) - n_probs}번)')
        outs2, _, errors2, _, _ = check_run(team, variables, values)
        if not errors and not errors2:
            if outs2 == outs:
                report.add('PASS', 'reset() 후 같은 입력에 같은 결과')
            else:
                report.add('WARN', f'reset() 후 같은 입력인데 결과가 {sum(a != b for a, b in zip(outs, outs2))}곳 다름')
    except TeamError as e:
        report.add('FAIL', str(e))
    finally:
        team.close()
    return report.finish()


# ---------------------------------------------------------------- score: 로컬 채점
def read_scenarios(path):
    import pandas as pd
    table = pd.read_csv(path, dtype=str, keep_default_na=False)
    table.columns = [str(c).strip() for c in table.columns]
    for col in ('file', 'label', 'inject'):
        if col not in table.columns:
            sys.exit(f'정답표에 {col} 열이 없음: {path}')
    base = os.path.dirname(os.path.abspath(path))
    scenarios = []
    for i, r in table.iterrows():
        label, inject = r['label'].strip(), r['inject'].strip()
        end = r['end'].strip() if 'end' in table.columns else ''
        if label not in LABELS:
            sys.exit(f'정답표 {i + 2}행: 라벨 {label!r}이(가) 없음 (가능: {", ".join(LABELS)})')
        if label != NORMAL and not inject:
            sys.exit(f'정답표 {i + 2}행: 고장 시나리오는 inject(주입 시각)가 필요함')
        scenarios.append({'name': r['file'].strip(), 'file': os.path.join(base, r['file'].strip()), 'label': label,
                          'inject': int(float(inject)) if inject else None, 'end': int(float(end)) if end else None})
    return scenarios


def cmd_score(args):
    import pandas as pd
    scenarios = read_scenarios(args.scenarios)
    if not scenarios:
        sys.exit('정답표에 시나리오가 없음')
    team_name = os.path.basename(os.path.abspath(args.team).rstrip('\\/'))
    print(f'{team_name} 불러오는 중 ...', flush=True)
    try:
        team = TeamProcess(args.team)
    except TeamError as e:
        sys.exit(f'Diagnoser(folder)를 만들지 못함:\n{e}')
    variables = team.variables
    if not isinstance(variables, list) or not all(isinstance(v, str) for v in variables):
        team.close()
        sys.exit(f'variables()는 문자열 리스트를 돌려줘야 함: {str(variables)[:80]}')
    print(f'변수 {len(variables)}개, 불러오기 {team.init_s:.1f}초\n', flush=True)

    rows, results, seconds = [], [], []
    n_slow = n_invalid = n_error = 0
    first_error, alive = None, True
    for sc in scenarios:
        data = read_data(sc['file'])
        missing = [v for v in variables if v not in data.columns]
        if missing:
            team.close()
            sys.exit(f'{sc["name"]}에 없는 변수: {", ".join(missing)}')
        end = eval_end(sc['label'], sc['inject'], len(data), sc['end'])
        values = data[variables].to_numpy(dtype=float)
        judgments = []
        if alive:
            try:
                status, payload = team.reset()
                if status != 'ok':
                    n_error += 1
                    first_error = first_error or payload[0]
            except TeamError as e:
                alive, first_error = False, first_error or str(e)
        for t in range(end):
            if not alive:
                judgments.append(NORMAL)
                continue
            try:
                status, payload = team.step({v: float(x) for v, x in zip(variables, values[t])})
            except TeamError as e:
                alive, first_error = False, first_error or str(e)
                n_error += 1
                judgments.append(NORMAL)
                continue
            if status == 'ok':
                label, sec = payload[0], payload[2]
                n_slow += sec > TIME_LIMIT_S
                n_invalid += label not in LABELS
                judgments.append(to_judgment(label, sec))
            else:
                trace, sec = payload
                n_error += 1
                first_error = first_error or trace
                judgments.append(NORMAL)
            seconds.append(sec)
        r = score_scenario(sc['label'], sc['inject'], end, judgments)
        results.append(r)
        rows.append({'시나리오': sc['name'], '정답': sc['label'],
                     '주입(초)': '' if sc['inject'] is None else sc['inject'], '평가 끝(초)': end,
                     '첫 판정(초)': '' if r['first'] is None else r['first'], '첫 판정 라벨': r['first_label'] or '',
                     '결과': r['result'], '포인트(pt)': round(r['points'], 2),
                     '유지율': '' if r['hold'] is None else round(r['hold'], 3)})
        print(f"{sc['name']}: {r['result']} {r['points']:+.2f}pt", flush=True)
    team.close()

    s = summarize(results, seconds)
    table = pd.DataFrame(rows)
    print('\n' + table.to_string(index=False))
    counts = ', '.join(f'{k} {v}' for k, v in s['counts'].items())
    print(f"\n총 포인트 {s['total']:.2f} → {s['total_rounded']}pt ({counts})")
    print(f"동점 처리: 진단 유지율 {s['hold']:.3f}, step() 평균 실행 시간 {s['mean_seconds'] * 1000:.1f} ms")
    if n_slow or n_invalid or n_error:
        print(f'NORMAL로 처리된 시점: 1초 초과 {n_slow}번, 라벨이 아닌 값 {n_invalid}번, 오류 {n_error}번')
    if first_error:
        print('처음 난 오류:\n' + last_lines(first_error))
    out = args.out or f'{team_name}_local_score.csv'
    table.to_csv(out, index=False, encoding='utf-8-sig')
    print(f'\n시나리오별 결과 저장: {out}')
    return 0


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description='AI사고진단 팀 경진대회 점검·로컬 채점')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('check', help='제출 폴더 점검 (PASS/FAIL)')
    p.add_argument('team', help='팀 폴더 (예: Team3)')
    p.add_argument('--csv', help='step()에 넣을 시나리오 CSV (기본: samples/의 CSV)')
    p = sub.add_parser('score', help='정답표의 시나리오로 로컬 채점')
    p.add_argument('team', help='팀 폴더 (예: Team3)')
    p.add_argument('scenarios', help='정답표 CSV (예: samples/scenarios.csv)')
    p.add_argument('--out', help='시나리오별 결과 CSV (기본: <팀 이름>_local_score.csv)')
    args = ap.parse_args()
    return cmd_check(args) if args.cmd == 'check' else cmd_score(args)


if __name__ == '__main__':
    sys.exit(main())
