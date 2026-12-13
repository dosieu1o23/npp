#!/usr/bin/env python3
"""CNS 원본 로그(PARAMLOG) → 학습용 데이터. 서버 scripts/make_metadata_v2.py 를 복사해서 v3·v4 도 처리하게 고친 것.

주입 시각 검증, 증상 시각(onset), 평가 종료 계산은 v2 와 같다(v2 docstring 참고). 달라진 점:
- 버전별 입력 위치를 SRC 에 모았다. 원본은 읽기만 한다.
    v2: previous_materials/                회귀 확인용. data/ 의 v2 와 바이트까지 같게 나와야 한다
    v3: psh_1204_shared/aop_v3_1204/        startA 27개 + 다른 IC 2개(계획·실행 기록이 따로 한 벌씩 더 있음)
    v4: psh_1204_shared/aop_v4/             4개
- 증상 시각의 기준 정상 궤적: v3·v4 는 v3 NORMAL_long1500_r01. _d300 run 은 700초를 넘어서
  600초짜리 v2 NORMAL_r01 로는 비교가 안 된다.
- 이름이 _d300 으로 끝나는 run: 앞 300초(모의 시각, KCNTOMS 기준)를 잘라낸다. 주입 시각이 이름의 i 값 근처가 된다
  ("기록 시작이 startA 보다 늦은 고장"). 주입 검증은 자르기 전 전체 행으로 하고, 나머지 시각은 모두 자른 첫 행 기준이다.
- NORMAL_long1500_r01 은 전체 run 과 함께, 150·300·450·600·750·896행에서 시작하는 600행 조각 6개를
  NORMAL_long1500_r01_o150 … _o896 으로 따로 만든다("기록 시작이 늦은 정상"). 같은 run 의 조각이므로
  train/val/test 를 나눌 때는 전체 run 과 함께 한 묶음으로 둔다.
- preop_s 가 빈 run(_p000)은 Run 전에 수동 전환한 것이다. preop 열에 '@run전' 으로 적고, action.log 에서 모의 0초 수신을 확인한다.
- 수동 전환만 있는 NORMAL(NORMAL_pPORV060 등)도 preop 수신을 확인한다.
- ic_num: 계획에 ic_udp 가 있으면 'ic2(snapshot1)' / 'ic1(snapshot0)', 없으면 'startA'.
- 정상 운전인데 트립한 run 은 note 에 '학습 제외 권장' 을 붙인다.

출력 (--out, 기본 data/)
- runs_<ver>/<name>.csv            : 1초 1행, 기록 변수 984개 전체(KCNTOMS 포함), 값은 로그 문자열 그대로
- contest_format_<ver>/<name>.csv  : 평가 형식. KCNTOMS 제거, 첫 행 = 0초, 평가 종료 행(end_row)까지
- contest_format_<ver>/answers.csv : 정답표 file,label,inject,end (행 번호 기준 초)
- metadata_<ver>.csv               : 열 구성은 v2 metadata_v2.csv 와 같다
- logs/inject_vs_onset_<ver>.csv, logs/onset_detail_<ver>.txt

사용 (저장소 맨 위에서, numpy 만 필요)
  python preprocess/make_metadata_v3.py v3
  python preprocess/make_metadata_v3.py v4
  python preprocess/make_metadata_v3.py v2 --out <임시 폴더>   # 회귀 확인. v2 는 data/ 를 덮어쓰지 않도록 --out 필수
"""
import argparse
import csv
import datetime as dt
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import paramlog_rows as P  # noqa: E402

LISTS = os.path.join(ROOT, "previous_materials", "lists")
NAMES = P.var_names(os.path.join(LISTS, "log_vars_v1.dat"))
IX = {n: i for i, n in enumerate(NAMES)}
NV = len(NAMES)
EVAL_AFTER_S = 300
PRECISION = 0.01                       # ParamLogger 실수 기록 정밀도(소수 둘째 자리)

# 버전별 입력: base 아래의 (계획, 실행 기록, 시나리오별 action.log 폴더 또는 None) 묶음들
SRC = {
    "v2": dict(base="previous_materials", ref=("v2", "NORMAL_r01"),
               parts=[("scenarios_plan_v2.csv", "logs/batch_v2_runs.csv", "logs/v2_action")]),
    "v3": dict(base="psh_1204_shared/aop_v3_1204", ref=("v3", "NORMAL_long1500_r01"),
               parts=[("scenarios_plan_v3.csv", "logs/batch_v3_runs.csv", "logs/v3_action"),
                      ("scenarios_plan_v3_ic.csv", "logs/batch_v3_ic_runs.csv", None)],
               slices={"NORMAL_long1500_r01": [150, 300, 450, 600, 750, 896]}),
    "v4": dict(base="psh_1204_shared/aop_v4", ref=("v3", "NORMAL_long1500_r01"),
               parts=[("scenarios_plan_v4.csv", "logs/batch_v4_runs.csv", "logs/v4_action")]),
    "v6": dict(base="aop_v6", ref=("v3", "NORMAL_long1500_r01"),      # 한 번만 채점할 새 시험 데이터 (aop_v6/실행_지침.md)
               parts=[("scenarios_plan_v6.csv", "logs/batch_v6_runs.csv", "logs/v6_action")],
               slices={"NORMAL_long2400_r07_ic1": [900, 1350, 1791]}),   # 기록이 2391행이라 마지막 조각은 1800이 아니라 1791행부터
    # v7(계획 11): 원본은 aop_v7/aop_v7_result/raw_v7 (서버 aop_v7_result.tar.gz를 푼 것). 기준 정상 궤적은 시작 상태별로 다르다:
    # ic1(ic_udp 있음) = v6 NORMAL_long2400_r07_ic1, startA = v5 NORMAL_long3000_r01(a~e 조각을 이어 붙임). 둘 다 원본 로그가 없어 runs csv에서 읽는다
    "v7": dict(base="aop_v7/aop_v7_result", ref=("v7", "-"),
               ref_csv={"ic": ["data/runs_v6/NORMAL_long2400_r07_ic1.csv"],
                        "startA": [f"add/data/aop_v5/runs_v5/NORMAL_long3000_r01_{k}.csv" for k in "abcde"]},
               parts=[("../scenarios_plan_v7.csv", "logs/batch_v7_runs.csv", "logs/v7_action")],
               # 계획 11 약점 2: v6 ic1 정상의 900~1790행을 v7 폴더에 새 조각으로(학습용). 1791행부터(_o1791)는 v6 그대로 두고 오경보를 잰다
               copy_slices=[("data/runs_v6/NORMAL_long2400_r07_ic1.csv", 900, 1791, "NORMAL_long2400_r07_ic1_t900")]),
}
SLICE_ROWS = 600
CUT_RE = re.compile(r"_d(\d+)$")      # _d300 = 앞 300초를 잘라낼 run
IC_NAME = {"1": "ic1(snapshot0)", "2": "ic2(snapshot1)"}

DIRECT = {"38": "WNETCH", "37": "WNETLD", "36": "URHXUT"}   # 고장 직접 변수(검증 전용, 모델 입력 아님)
SET_TARGET = {"POSRV": "BPORV", "TCS": "BHTV"}
TIME_RE = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2})$")
SIMT_RE = re.compile(r"(\d+)\s*:\s*(\d+)\s*:\s*(\d+)")
DELAY_RE = re.compile(r"Delay\s*=\s*(\d+)")
NUM_RE = re.compile(r"Malf Num\s*=\s*(\d*)")
DC_RE = re.compile(r"PID=([A-Z0-9_]+?)VALUE=([-0-9.eE+]+)")
PRE_START_KC = 25                      # 주입 전 비교 구간 시작(5초)
CONSEC = 3


def num(v):
    try:
        return float(v)
    except ValueError:
        return float("nan")


def load_rows(base, files):
    out = []
    for f in files:
        out += [v for _, v in P.rows(os.path.join(base, f)) if len(v) == NV]
    return out


def load_runs(ver):
    """→ (base 경로, [(묶음 번호, order, name, 계획 행, 실행 기록 행, action 폴더)], 실행 기록 없는 계획 이름)."""
    s = SRC[ver]
    base = os.path.join(ROOT, s["base"])
    runs, missing = [], []
    for k, (plan_f, batch_f, act) in enumerate(s["parts"]):
        plan = {r["name"]: r for r in csv.DictReader(open(os.path.join(base, plan_f)))}
        done = {}
        for r in csv.DictReader(open(os.path.join(base, batch_f))):
            if r["status"] == "ok" and r["name"] in plan:
                done[r["name"]] = r
        missing += [n for n in plan if n not in done]
        actdir = os.path.join(base, act) if act else None
        runs += [(k, int(plan[n]["order"]), n, plan[n], done[n], actdir) for n in done]
    runs.sort(key=lambda r: r[:2])
    return base, runs, missing


def candidates():
    """모델 입력 후보 = 기록 변수 중 model_input_exclude_v1.tsv 에 없는 것(keep)."""
    listed = {}
    with open(os.path.join(LISTS, "model_input_exclude_v1.tsv")) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            listed[r["name"]] = r["decision"]
    keep = [n for n in NAMES if n not in listed]
    review = [n for n in NAMES if listed.get(n) == "review"]
    return keep, review


# ---------------------------------------------------------------- action.log (시나리오별 사본)
def action_events(actdir, name):
    if actdir is None:
        return []
    f = os.path.join(actdir, name + ".log")
    ev = []
    if not os.path.exists(f):
        return ev
    with open(f, errors="replace") as fh:
        for ln in fh:
            parts = ln.rstrip("\n").split("\t")
            if len(parts) < 3 or "REMOTE CLIENT" not in ln:
                continue
            st = parts[0].strip()
            m = SIMT_RE.search(parts[1])
            sim_s = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else None
            ev.append((st if TIME_RE.match(st) else "", sim_s, ln))
    return ev


def tod(s):
    h, m, x = map(int, s.split(":"))
    return h * 3600 + m * 60 + x


def tod_dt(d):
    return d.hour * 3600 + d.minute * 60 + d.second


def find_malf(ev):
    """첫 FREEZE => RUN 직전의 MALFUNCTION → (delay, num, sim_s). 없거나 여러 개면 None/'ambiguous'."""
    hits = []
    for k, (st, sim_s, ln) in enumerate(ev):
        if "FREEZE => RUN" in ln:
            for j in range(k - 1, -1, -1):
                if "FREEZE => RUN" in ev[j][2]:
                    break
                if "MALFUNCTION" in ev[j][2]:
                    md, mn = DELAY_RE.search(ev[j][2]), NUM_RE.search(ev[j][2])
                    hits.append((int(md[1]) if md else None, mn[1] if mn else "", ev[j][1]))
            break
    if len(hits) == 1:
        return hits[0]
    return None if not hits else "ambiguous"


def find_direct(ev, when, target, value, sw):
    """DIRECT CHANGE PID=target 값 일치, 모의 시각 sw±1.5초, 벽시계 when±3초 → (systime, sim_s) 또는 None."""
    t = tod_dt(when) if when else None
    for st, sim_s, ln in ev:
        if "DIRECT CHANGE" not in ln:
            continue
        m = DC_RE.search(ln)
        if not (m and m[1] == target and abs(float(m[2]) - value) < 1e-4):
            continue
        if sim_s is None or abs(sim_s - sw) > 1.5:
            continue
        if t is not None and st and abs(tod(st) - t) > 3:
            continue
        return st, sim_s
    return None


# ---------------------------------------------------------------- 주입 시각
def malf_inject(sc, kc, rows, ev):
    hit = find_malf(ev)
    notes = []
    if hit is None or hit == "ambiguous":
        delay, kc_recv, src = int(sc["inject_s"]), 0, "plan"
        notes.append("action.log 에서 MALF 못 찾음(또는 중복) → 계획 delay 사용")
    else:
        delay, mnum, sim_s = hit
        src = "action.log"
        if delay is None:
            delay = int(sc["inject_s"])
            notes.append("action.log Delay 칸 비어 있음 → 계획 delay 사용")
        elif delay != int(sc["inject_s"]):
            notes.append(f"action.log delay {delay} ≠ 계획 {sc['inject_s']}")
        if mnum and mnum != sc["target"]:
            notes.append(f"action.log malf {mnum} ≠ 계획 {sc['target']}")
        kc_recv = 5 * (sim_s or 0)
        if sim_s not in (0, None):
            notes.append(f"MALF 수신 모의 시각 {sim_s}s ≠ 0")
    fire = kc_recv + 5 * delay - 1
    var = DIRECT[sc["target"]]
    y = [num(v[IX[var]]) for v in rows]
    nxt = next((i for i, k in enumerate(kc) if k >= fire), None)
    ok, how = False, ""
    if nxt is not None and nxt >= 4:
        d = np.diff(y[nxt - 4: nxt + 1])
        jump, drift = abs(d[-1]), abs(d[-2])
        curv = abs(d[-1] - d[-2])
        pre_curv = max(abs(d[1] - d[0]), abs(d[2] - d[1]))
        if jump > max(3 * drift, 0.02):
            ok, how = True, "jump"
        elif curv >= max(3 * pre_curv, 0.05):
            ok, how = True, "trend"
        chk = f"{var} {y[nxt-1]:g}→{y[nxt]:g} @KC{kc[nxt-1]}→{kc[nxt]} (fire KC{fire})"
    else:
        chk = f"{var}: 발동 스텝 전후 행 없음"
    return fire, ok, (how + " " if how else "") + chk, src, notes


def set_inject(sc, br, kc, rows, ev):
    sw = float(br["set_wall_s"])
    est_kc = 5 * sw
    var, val = SET_TARGET[sc["kind"]], float(sc["value"])
    y = [num(v[IX[var]]) for v in rows]
    base = y[0]
    small = abs(val - base) < PRECISION + 1e-9
    rw = dt.datetime.strptime(br["run_wall"], "%Y-%m-%dT%H:%M:%S")
    dc = find_direct(ev, rw + dt.timedelta(seconds=sw), var, val, sw)
    parts, ok = [], dc is not None
    parts.append(f"action.log {dc[0]} 모의 {dc[1]}s" if dc else "action.log DIRECT CHANGE 못 찾음")
    ch = next((i for i in range(1, len(y)) if abs(y[i] - base) >= 0.005), None)
    if ch is not None:
        row_ok = (est_kc - 1 <= kc[ch] < est_kc + 6) and abs(y[ch] - val) <= 0.006
        parts.append(f"{var} {y[ch-1]:g}→{y[ch]:g} @KC{kc[ch-1]}→{kc[ch]} (sent KC{est_kc:.1f})"
                     + ("" if row_ok else " 행 불일치"))
        ok = ok and row_ok
    else:
        parts.append(f"{var}: 기록 정밀도({PRECISION}) 밑이라 변화 안 보임" if small else f"{var}: 변화 없음")
        ok = ok and small
    return est_kc, ok, "; ".join(parts), "action.log+set_wall_s", ch is not None


def preop_check(sc, br, ev):
    """계획 preop('KSWO115=1')이 preop_wall_s 근처에 수신됐는지. 문제 있으면 note 문자열.
    preop_s 가 비어 있으면 Run 전 전환(모의 0초, 벽시계 run_wall 근처)."""
    if not sc.get("preop"):
        return ""
    pid, val = sc["preop"].split("=")
    rw = dt.datetime.strptime(br["run_wall"], "%Y-%m-%dT%H:%M:%S")
    pw = float(br.get("preop_wall_s") or sc.get("preop_s") or 0)
    hit = find_direct(ev, rw + dt.timedelta(seconds=pw), pid, float(val), pw)
    return "" if hit else f"preop {sc['preop']} 수신 기록 못 찾음(action.log)"


def preop_text(sc, cut):
    """metadata preop 열: 'KSWO115=1@145'. 시각은 (잘라낸 뒤) 첫 행 기준 계획 초, Run 전 전환은 '@run전'."""
    if not sc.get("preop"):
        return ""
    t = sc.get("preop_s", "")
    if t == "":
        return f"{sc['preop']}@run전"
    return f"{sc['preop']}@{t if not cut else f'{float(t) - cut:g}'}"


# ---------------------------------------------------------------- 증상 시각(정상 궤적 대비)
class NormalRef:
    @classmethod
    def from_csv(cls, paths, names):
        rows = []
        for p in paths:
            with open(os.path.join(ROOT, p)) as f:
                r = csv.reader(f)
                assert next(r) == NAMES, p
                rows += [v for v in r if len(v) == NV]
        return cls(rows, names)

    def __init__(self, rows, names):
        self.kc = np.array([int(v[IX["KCNTOMS"]]) for v in rows], float)
        self.y = {n: np.array([num(v[IX[n]]) for v in rows]) for n in names}

    def interp(self, n, kc):
        return np.interp(kc, self.kc, self.y[n], left=np.nan, right=np.nan)


def onsets(ref, names, kc, rows, inj_kc, end_kc):
    """변수별 (strict 첫 행 idx, noise1 첫 행 idx). 없으면 None."""
    kca = np.array(kc, float)
    pre = (kca >= PRE_START_KC) & (kca < inj_kc)
    post = (kca >= inj_kc) & (kca <= end_kc)
    out = {}
    for n in names:
        y = np.array([num(v[IX[n]]) for v in rows])
        yn = ref.interp(n, kca)
        d = np.abs(y - yn)
        if not np.any(pre & ~np.isnan(d)):
            continue
        thr = max(3 * np.nanmax(d[pre]), 0.011)
        thr1 = np.maximum(thr, 0.01 * np.abs(yn))
        res = []
        for t in (thr, thr1):
            over = post & (d > t)
            idx = None
            for i in np.nonzero(over)[0]:
                if i + CONSEC <= len(over) and over[i:i + CONSEC].all():
                    idx = int(i)
                    break
            res.append(idx)
        out[n] = res
    return out


def normal_diff(ref, names, kc, rows):
    """정상 실행끼리 비교: max(0.011, 1%) 를 3행 연속 넘는 keep 변수 [(첫 시각, 이름)]."""
    kca = np.array(kc, float)
    ok = kca >= PRE_START_KC
    res = []
    for n in names:
        y = np.array([num(v[IX[n]]) for v in rows])
        yn = ref.interp(n, kca)
        over = ok & (np.abs(y - yn) > np.maximum(0.011, 0.01 * np.abs(yn)))
        for i in np.nonzero(over)[0]:
            if i + CONSEC <= len(over) and over[i:i + CONSEC].all():
                res.append(((kc[i] - kc[0]) / 5.0, n))
                break
    return sorted(res)


def first(out, k):
    best = [(v[k], n) for n, v in out.items() if v[k] is not None]
    best.sort()
    return best


# ---------------------------------------------------------------- 시간 환산
def row_time(kc, k):
    return float(np.interp(k, np.array(kc, float), np.arange(len(kc), dtype=float)))


def write_csv(path, header, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def r2(x):
    return "" if x is None or x == "" else round(float(x), 2)


# ---------------------------------------------------------------- 메인
def main():
    ap = argparse.ArgumentParser(description="CNS 원본 로그 → runs_<ver>/, contest_format_<ver>/, metadata_<ver>.csv")
    ap.add_argument("ver", choices=sorted(SRC))
    ap.add_argument("--out", default=os.path.join(ROOT, "data"), help="출력 폴더 (기본 data/)")
    a = ap.parse_args()
    ver, out_dir = a.ver, os.path.abspath(a.out)
    if ver == "v2" and out_dir == os.path.join(ROOT, "data"):
        sys.exit("v2 는 회귀 확인용이다. data/ 의 v2 를 덮어쓰지 않도록 --out 으로 다른 폴더를 준다.")
    out_runs = os.path.join(out_dir, f"runs_{ver}")
    out_contest = os.path.join(out_dir, f"contest_format_{ver}")
    out_meta = os.path.join(out_dir, f"metadata_{ver}.csv")
    log_dir = os.path.join(out_dir, "logs")
    for d in (out_runs, out_contest, log_dir):
        os.makedirs(d, exist_ok=True)

    base, runs, missing = load_runs(ver)
    keep, review = candidates()
    ref_ver, ref_name = SRC[ver]["ref"]
    if "ref_csv" in SRC[ver]:
        refs = {k: NormalRef.from_csv(v, keep + review) for k, v in SRC[ver]["ref_csv"].items()}
    else:
        ref_base, ref_runs, _ = load_runs(ref_ver)
        ref_br = next(r[4] for r in ref_runs if r[2] == ref_name)
        refs = {"one": NormalRef(load_rows(ref_base, ref_br["files"].split(";")), keep + review)}
    slices = SRC[ver].get("slices", {})
    meta, cmp_rows, bad, extra = [], [], [], {}

    for _, _, name, sc, br, actdir in runs:
        ref = refs["one"] if "one" in refs else refs["ic" if sc.get("ic_udp") else "startA"]
        ev = action_events(actdir, name)
        rows = load_rows(base, br["files"].split(";"))
        kc = [int(v[IX["KCNTOMS"]]) for v in rows]
        k0 = kc[0]
        dkc = np.diff(kc)
        notes = []
        if not ev:
            notes.append("action.log 사본 없음" + ("" if actdir else "(IC 실행기는 시나리오별 사본을 남기지 않음)"))
        if (dkc > 6).any() or (dkc <= 0).any():
            notes.append(f"KCNTOMS 간격 이상 gaps={(dkc > 6).sum()} dup={(dkc <= 0).sum()}")
        is_normal = sc["label"] == "NORMAL"

        # 주입 검증은 자르기 전 전체 행으로 한다(KCNTOMS 는 Run 기준 절대값이라 자른 뒤에도 그대로 쓴다)
        if not is_normal:
            resolvable = True
            if sc["method"] == "MALF":
                inj_kc, ok, chk, src, nn = malf_inject(sc, kc, rows, ev)
                notes += nn
            else:
                inj_kc, ok, chk, src, resolvable = set_inject(sc, br, kc, rows, ev)
        pn = preop_check(sc, br, ev)
        if pn:
            notes.append(pn)
            if is_normal:
                bad.append(name)
            else:
                ok = False
        if not is_normal and not ok:
            bad.append(name)

        # _d300: 앞 300초(모의 시각)를 잘라낸다. shift = 잘라낸 길이(원본 첫 행 기준 초)
        m = CUT_RE.search(name)
        cut = int(m[1]) if m else 0
        shift = 0.0
        if cut:
            c = next(i for i, k in enumerate(kc) if k >= k0 + 5 * cut)
            shift = (kc[c] - k0) / 5.0
            notes.append(f"앞 {cut}초 잘라냄: 원본 {c}행 버림, 이 파일 0초 = 원본 {shift:g}초")
            rows, kc = rows[c:], kc[c:]
            k0 = kc[0]

        dur = (kc[-1] - k0) / 5.0
        trip_i = next((i for i, v in enumerate(rows) if num(v[IX["KRXTRIP"]]) >= 0.5), None)
        common = dict(file=name, label=sc["label"], n_rows=len(rows), ic_num=IC_NAME.get(sc.get("ic_udp", ""), "startA"),
                      preop=preop_text(sc, cut), log_vars_version="v1", date=br["run_wall"][:10], raw=br["files"])

        if is_normal:
            if trip_i is not None:
                notes.append(f"정상 운전인데 트립 t={(kc[trip_i] - k0) / 5.0}")
                notes.append("학습 제외 권장")
            if name != ref_name:
                nd = normal_diff(ref, keep, kc, rows)
                notes.append(f"{ref_name} 대비 max(0.011,1%) 넘는 keep 변수 {len(nd)}개"
                             + (": " + ", ".join(f"{n}@{t:g}" for t, n in nd[:8]) if nd else ""))
            else:
                notes.append(f"{ver} 기준 정상 궤적(onset 기준)")
            meta.append(dict(common, end_s=r2(dur), end_row=len(rows) - 1, contest_rows=len(rows),
                             trip="no" if trip_i is None else "yes",
                             trip_s="" if trip_i is None else r2((kc[trip_i] - k0) / 5.0), note="; ".join(notes)))
            write_csv(os.path.join(out_runs, name + ".csv"), NAMES, rows)
            write_csv(os.path.join(out_contest, name + ".csv"), NAMES[1:], [v[1:] for v in rows])
            # 기록 시작이 늦은 정상: 같은 run 의 600행 조각
            for off in slices.get(name, []):
                srows, skc = rows[off:off + SLICE_ROWS], kc[off:off + SLICE_ROWS]
                if len(srows) < SLICE_ROWS:
                    sys.exit(f"{name}: {off}행부터 {SLICE_ROWS}행을 자를 수 없음(전체 {len(rows)}행)")
                sname = f"{name}_o{off:03d}"
                meta.append(dict(common, file=sname, n_rows=SLICE_ROWS, end_s=r2((skc[-1] - skc[0]) / 5.0),
                                 end_row=SLICE_ROWS - 1, contest_rows=SLICE_ROWS, trip="no", trip_s="",
                                 note=f"{name} 의 {off}~{off + SLICE_ROWS - 1}행 조각(원본 {(skc[0] - kc[0]) / 5.0:g}초부터). "
                                      "기록 시작이 늦은 정상. 분할할 때 원본 run 과 한 묶음"))
                write_csv(os.path.join(out_runs, sname + ".csv"), NAMES, srows)
                write_csv(os.path.join(out_contest, sname + ".csv"), NAMES[1:], [v[1:] for v in srows])
            continue

        inj = (inj_kc - k0) / 5.0
        if trip_i is not None:
            trip_s = (kc[trip_i] - k0) / 5.0
            end, end_row = trip_s, trip_i
            if br["trip_s"] != "" and abs(float(br["trip_s"]) - shift - trip_s) > 0.5:
                notes.append(f"batch trip_s {br['trip_s']} ≠ 행 기준 {trip_s}")
        else:
            trip_s = ""
            end = min(inj + EVAL_AFTER_S, dur)
            end_row = row_time(kc, end * 5 + k0)
        inj_row = row_time(kc, inj_kc)
        last = int(np.floor(end_row + 1e-9))

        out = onsets(ref, keep, kc, rows, inj_kc, end * 5 + k0)
        fs, fn = first(out, 0), first(out, 1)
        t = lambda i: (kc[i] - k0) / 5.0  # noqa: E731
        st_s, st_v = (t(fs[0][0]), fs[0][1]) if fs else ("", "")
        n1_s, n1_v = (t(fn[0][0]), fn[0][1]) if fn else ("", "")
        extra[name] = dict(strict=[(t(i), n) for i, n in fs[:8]], noise1=[(t(i), n) for i, n in fn[:5]],
                           n_strict=len(fs), n_noise1=len(fn))
        if sc["kind"] == "POSRV" and float(sc["value"]) <= 0.01:
            orv = onsets(ref, review, kc, rows, inj_kc, end * 5 + k0)
            extra[name]["review"] = [(t(i), n) for i, n in first(orv, 0)[:5]]

        onset, onset_var = br["inject_obs_s"], br["inject_obs_var"]
        if onset != "" and shift:
            onset = float(onset) - shift          # 실행 기록은 원본 첫 행 기준
        if sc["kind"] == "LTDN":
            onset, onset_var = st_s, st_v
        if not resolvable:
            onset, onset_var = "", ""
            notes.append(f"목표값 변화가 기록 정밀도({PRECISION}) 밑 → onset_obs_s 비움")

        write_csv(os.path.join(out_runs, name + ".csv"), NAMES, rows)
        write_csv(os.path.join(out_contest, name + ".csv"), NAMES[1:], [v[1:] for v in rows[:last + 1]])
        meta.append(dict(common, severity=sc["value"], inject_s=r2(inj), inject_row=r2(inj_row),
                         inject_src=src, inject_check=("ok: " if ok else "FAIL: ") + chk,
                         onset_obs_s=r2(onset), onset_obs_var=onset_var,
                         onset_strict_s=r2(st_s), onset_strict_var=st_v, onset_noise1_s=r2(n1_s), onset_noise1_var=n1_v,
                         end_s=r2(end), end_row=r2(end_row), contest_rows=last + 1,
                         trip="yes" if trip_s != "" else "no", trip_s=r2(trip_s), note="; ".join(notes)))
        dd = lambda a: "" if a == "" else round(float(a) - inj, 2)  # noqa: E731
        cmp_rows.append(dict(file=name, label=sc["label"], method=sc["method"], severity=sc["value"],
                             inject_plan=sc["inject_s"], inject_s=r2(inj), inject_row=r2(inj_row),
                             onset_obs_s=r2(onset), obs_minus_inject=dd(onset), onset_obs_var=onset_var,
                             onset_strict_s=r2(st_s), strict_minus_inject=dd(st_s), onset_strict_var=st_v,
                             onset_noise1_s=r2(n1_s), noise1_minus_inject=dd(n1_s), onset_noise1_var=n1_v,
                             trip_s=r2(trip_s), verified="ok" if ok else "FAIL"))

    for src, a0, a1, sname in SRC[ver].get("copy_slices", []):
        with open(os.path.join(ROOT, src)) as f:
            r = csv.reader(f)
            assert next(r) == NAMES, src
            srows = [v for v in r][a0:a1]
        skc = [int(v[IX["KCNTOMS"]]) for v in srows]
        meta.append(dict(file=sname, label="NORMAL", n_rows=len(srows), ic_num="ic2(snapshot1)", preop="", log_vars_version="v1",
                         date="", raw=src, end_s=r2((skc[-1] - skc[0]) / 5.0), end_row=len(srows) - 1, contest_rows=len(srows),
                         trip="no", trip_s="", note=f"{src} 의 {a0}~{a1 - 1}행 조각(학습용, 계획 11). 그 뒤 {a1}행부터는 v6 _o{a1}로 채점"))
        write_csv(os.path.join(out_runs, sname + ".csv"), NAMES, srows)
        write_csv(os.path.join(out_contest, sname + ".csv"), NAMES[1:], [v[1:] for v in srows])

    mcols = ["file", "label", "severity", "inject_s", "inject_row", "inject_src", "inject_check",
             "onset_obs_s", "onset_obs_var", "onset_strict_s", "onset_strict_var", "onset_noise1_s", "onset_noise1_var",
             "end_s", "end_row", "n_rows", "contest_rows", "trip", "trip_s", "ic_num", "preop", "log_vars_version",
             "date", "raw", "note"]
    with open(out_meta, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=mcols, restval="", lineterminator="\n")
        w.writeheader()
        w.writerows(meta)
    write_csv(os.path.join(out_contest, "answers.csv"), ["file", "label", "inject", "end"],
              [[m["file"] + ".csv", m["label"], m.get("inject_row", ""), m["end_row"]] for m in meta])
    with open(os.path.join(log_dir, f"inject_vs_onset_{ver}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cmp_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(cmp_rows)
    with open(os.path.join(log_dir, f"onset_detail_{ver}.txt"), "w") as f:
        for n, e in extra.items():
            f.write(f"{n}\tstrict({e['n_strict']}개 변수): {e['strict']}\n\tnoise1({e['n_noise1']}개): {e['noise1']}\n")
            if "review" in e:
                f.write(f"\treview 변수 strict: {e['review']}\n")
    n_norm = sum(1 for m in meta if m["label"] == "NORMAL")
    print(f"{os.path.basename(out_meta)}: {len(meta)}행 (NORMAL {n_norm} + 고장 {len(cmp_rows)}), "
          f"계획에 있으나 실행 기록 없음 {missing}, 검증 실패 {len(bad)}: {bad}")
    return 1 if bad or missing else 0


if __name__ == "__main__":
    sys.exit(main())
