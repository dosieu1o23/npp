# 센서 하나 고장 점검: 정상 운전에서 센서 1개만 이상해지면 진단기가 오경보를 내는가
#
# 사용 (github 폴더에서):
#   python add/scripts/sensor_fault_check.py [진단기 폴더=v3/TeamN]
#
# - 학습이 끝난 진단기(diagnoser.py + model/)를 그대로 불러와 대회와 같은 방식(1초씩 step)으로 돌린다.
# - 정상 시나리오: val 정상 4개 + robust(ic1) + 공식 sample_NORMAL. 앞 480초만 쓴다(평가 최대 길이).
# - 센서 고장은 FAULT_START초부터 끝까지, 요청 변수(46개) 중 하나에만 넣는다. 파생 변수(D_CHG_NET)는
#   진단기가 고장 난 원값으로 다시 계산하므로 WCHGNO·WNETCH 고장이 그대로 전해진다.
# - 학습에는 쓰지 않는다. 점검 결과만 v3/outputs/sensor_fault_check*.csv로 남긴다.
import sys, time, importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]            # github/
TEAM = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'v3' / 'TeamN'
OUT = ROOT / 'v3' / 'outputs'
MAX_ROWS = 480
FAULT_START = 120

NORMALS = {
    'NORMAL_r02': ROOT / 'data/contest_format_v2/NORMAL_r02.csv',
    'NORMAL_long1500_r01_b': ROOT / 'add/data/aop_v3/contest_format_v3/NORMAL_long1500_r01_b.csv',
    'NORMAL_pPORV150_r01': ROOT / 'add/data/aop_v3/contest_format_v3/NORMAL_pPORV150_r01.csv',
    'NORMAL_pTBN150_r01': ROOT / 'add/data/aop_v3/contest_format_v3/NORMAL_pTBN150_r01.csv',
    'NORMAL_long900_r01_ic1': ROOT / 'add/data/aop_v3/contest_format_v3/NORMAL_long900_r01_ic1.csv',
    'sample_NORMAL': ROOT / 'kit/aop_contest_kit/samples/sample_NORMAL.csv',
}


def fault_stuck(v, t0):            # t0초 값에서 멈춤
    v = v.copy(); v[t0:] = v[t0]; return v

def fault_offset(r):               # t0초부터 값 × (1 + r)
    def f(v, t0):
        v = v.copy(); v[t0:] = v[t0:] * (1 + r); return v
    return f

def fault_spike(r):                # t0초 한 번만 값 × (1 + r)
    def f(v, t0):
        v = v.copy(); v[t0] = v[t0] * (1 + r); return v
    return f

def fault_zero(v, t0):             # t0초부터 0 (신호 끊김)
    v = v.copy(); v[t0:] = 0.0; return v

FAULTS = {
    'stuck': fault_stuck,
    'offset+5%': fault_offset(0.05), 'offset-5%': fault_offset(-0.05),
    'offset+10%': fault_offset(0.10), 'offset-10%': fault_offset(-0.10),
    'spike+10%': fault_spike(0.10),
    'zero': fault_zero,
}


def load_diagnoser(folder):
    spec = importlib.util.spec_from_file_location('team_diagnoser', folder / 'diagnoser.py')
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod.Diagnoser(str(folder))


def first_alarm(diag, cols, arr):
    """처음 NORMAL이 아닌 판정 (행 번호, 라벨). 없으면 (None, None)."""
    diag.reset()
    for t in range(len(arr)):
        lab = diag.step(dict(zip(cols, arr[t])))
        if lab != 'NORMAL':
            return t, lab
    return None, None


def main():
    diag = load_diagnoser(TEAM)
    var = diag.variables()
    rows = []
    t_all = time.time()
    for run, path in NORMALS.items():
        df = pd.read_csv(path)[var].iloc[:MAX_ROWS]
        base = df.to_numpy(dtype=float)
        t, lab = first_alarm(diag, var, base)
        rows.append(dict(run=run, fault='none', variable='', alarm=t is not None, alarm_s=t, label=lab))
        if t is not None:
            print(f'[주의] {run}: 고장 없이도 {t}초에 {lab} → 이 run의 센서 고장 결과는 해석 주의')
        for fname, ffun in FAULTS.items():
            for j, v in enumerate(var):
                arr = base.copy()
                arr[:, j] = ffun(arr[:, j], FAULT_START)
                t, lab = first_alarm(diag, var, arr)
                rows.append(dict(run=run, fault=fname, variable=v, alarm=t is not None, alarm_s=t, label=lab))
        print(f'{run} 끝 ({time.time() - t_all:.0f}초)', flush=True)

    res = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    res.to_csv(OUT / 'sensor_fault_check.csv', index=False)

    # 고장 없이도 오경보가 나는 run은 센서 고장 탓인지 구분할 수 없으므로 요약에서 뺀다
    bad = res[(res.fault == 'none') & res.alarm].run.tolist()
    f = res[(res.fault != 'none') & ~res.run.isin(bad)]
    print(f'\n정상 {len(NORMALS) - len(bad)}개 × 고장 {len(FAULTS)}종 × 변수 {len(var)}개, 고장 시작 {FAULT_START}초')
    if bad:
        print(f'요약에서 뺀 run (고장 없이도 오경보): {bad}')
    print('\n고장 종류별 오경보 (run×변수 조합 중)')
    by_fault = f.groupby('fault', sort=False).agg(오경보=('alarm', 'sum'), 전체=('alarm', 'size'))
    by_fault['비율'] = (by_fault['오경보'] / by_fault['전체']).round(3)
    print(by_fault.to_string())

    by_var = (f[f.alarm].groupby('variable')
              .agg(오경보=('alarm', 'size'),
                   고장종류=('fault', lambda s: ','.join(sorted(set(s)))),
                   라벨=('label', lambda s: ','.join(sorted(set(s)))))
              .sort_values('오경보', ascending=False))
    by_var.to_csv(OUT / 'sensor_fault_check_by_variable.csv')
    print('\n오경보를 낸 변수 (많은 순, 최대 20개)')
    print(by_var.head(20).to_string() if len(by_var) else '없음')
    print(f'\n저장: {OUT / "sensor_fault_check.csv"}, sensor_fault_check_by_variable.csv')


if __name__ == '__main__':
    main()
