#!/usr/bin/env python3
"""v3·v4 시나리오 후처리. 서버 v2 후처리(make_metadata_v2.py)를 복사해 v3·v4에 맞게 고친 것.

입력 (읽기만 함. data/는 저장소 맨 위의 data 폴더)
- data/aop_v3_1204/ : raw_v3/, logs/batch_v3_runs.csv, logs/batch_v3_ic_runs.csv, logs/v3_action/
- data/aop_v4/      : raw_v4/, logs/batch_v4_runs.csv, logs/v4_action/
- plan/         : scenarios_plan_v3.csv, scenarios_plan_v3_ic.csv, scenarios_plan_v4.csv
- add/data/lists/   : log_vars_v1.dat(기록 변수 984개 순서), model_input_exclude_v1.tsv(증상 시각 계산 후보)

출력 (다시 돌리면 전부 새로 만듦, 모두 add/data/aop_v3 안. v4 run도 여기에 함께 넣는다)
- runs_v3/<name>.csv            : 1초 1행, 기록 변수 984개 전체(KCNTOMS 포함). 값은 로그 문자열 그대로
- contest_format_v3/<name>.csv  : 평가 형식. KCNTOMS 제거, 첫 행 = 0초, 평가 종료 행(end_row)까지
- contest_format_v3/answers.csv : 정답표 file,label,inject,end (행 기준 초)
- metadata_v3.csv               : 열 구성은 metadata_v2.csv와 같다
- logs_v3/inject_vs_onset_v3.csv, logs_v3/onset_detail_v3.txt

v2와 다른 점
- 기준 정상 궤적 = NORMAL_long1500_r01 (d300 run이 700초를 넘어서 600초짜리 NORMAL_r01로는 비교가 안 됨)
- `_d300` run: 앞 300행(300초)을 잘라 낸다. 주입 시각이 이름의 i 값 근처가 된다.
- NORMAL_long1500_r01: 0~899행(`_a`), 900~1199행(`_b`, 기록이 900초 늦게 시작한 정상), 1200행~끝(`_c`, 1200초 늦게 시작)으로 나눈다.
- NORMAL_long900_r01_ic1: IC(snapshot1)를 불러온 정상. ic_num = 'ic2(snapshot1)'
- NORMAL_r01_snap0: 106.6초 트립이라 정상 데이터로 쓸 수 없어 뺀다.
- preop_s가 빈 run(`_p000`): Run 전에 수동 전환. action.log에서 모의 시각 0초의 DIRECT CHANGE로 확인한다.

시간 정의와 주입 시각·증상 시각 계산은 v2와 같다.
- *_s   : KCNTOMS 기준 모의 초, t = (KCNTOMS − 첫 행 KCNTOMS) / 5
- *_row : 행 번호 기준 초(행 i = i초)
사용: python add/scripts/make_metadata_v3.py
"""
import csv
import datetime as dt
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)                          # add/
DATA = os.path.join(BASE, "data")                     # add/data: 출력(aop_v3, aop_v5 …)과 lists
PLAN = os.path.join(os.path.dirname(BASE), "plan")    # 저장소 plan/: 시나리오 계획
SRC = os.path.join(os.path.dirname(BASE), "data")     # 저장소 data/: 서버에서 받은 aop_v3_1204, aop_v4, aop_v5 (읽기만)
sys.path.insert(0, HERE)
import paramlog_rows as P  # noqa: E402

NAMES = P.var_names(os.path.join(DATA, "lists", "log_vars_v1.dat"))
IX = {n: i for i, n in enumerate(NAMES)}
NV = len(NAMES)
EVAL_AFTER_S = 300
PRECISION = 0.01
NORMAL_REF = "NORMAL_long1500_r01"
CUT_D300 = 300                          # _d300 run에서 잘라 낼 앞 행 수
SPLIT_LONG = (900, 1200)                # NORMAL_long1500_r01을 나누는 행 (_a | _b | _c)
SKIP = {"NORMAL_r01_snap0": "106.6초 트립이라 정상 운전 데이터로 쓸 수 없음"}
OUT = os.path.join(DATA, "aop_v3")
OUT_RUNS = os.path.join(OUT, "runs_v3")
OUT_CONTEST = os.path.join(OUT, "contest_format_v3")
OUT_META = os.path.join(OUT, "metadata_v3.csv")
OUT_LOGS = os.path.join(OUT, "logs_v3")

SOURCES = [   # (data/ 아래 묶음 폴더, 계획(plan 기준 또는 절대 경로), 실행 기록, action.log 사본 폴더, ic_num)
    ("aop_v3_1204", "scenarios_plan_v3.csv", "logs/batch_v3_runs.csv", "logs/v3_action", "startA"),
    ("aop_v3_1204", "scenarios_plan_v3_ic.csv", "logs/batch_v3_ic_runs.csv", None, "ic2(snapshot1)"),
    ("aop_v4", "scenarios_plan_v4.csv", "logs/batch_v4_runs.csv", "logs/v4_action", "startA"),
]
DIRECT = {"38": "WNETCH", "37": "WNETLD", "36": "URHXUT"}   # 고장 직접 변수(검증 전용)
SET_TARGET = {"POSRV": "BPORV", "TCS": "BHTV"}
TIME_RE = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2})$")
SIMT_RE = re.compile(r"(\d+)\s*:\s*(\d+)\s*:\s*(\d+)")
DELAY_RE = re.compile(r"Delay\s*=\s*(\d+)")
NUM_RE = re.compile(r"Malf Num\s*=\s*(\d*)")
DC_RE = re.compile(r"PID=([A-Z0-9_]+?)VALUE=([-0-9.eE+]+)")
PRE_START_KC = 25
CONSEC = 3


def num(v):
    try:
        return float(v)
    except ValueError:
        return float("nan")


def load_rows(root, files):
    out = []
    for f in files:
        out += [v for _, v in P.rows(os.path.join(root, f)) if len(v) == NV]
    return out


def candidates():
    listed = {}
    with open(os.path.join(DATA, "lists", "model_input_exclude_v1.tsv"), encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            listed[r["name"]] = r["decision"]
    keep = [n for n in NAMES if n not in listed]
    review = [n for n in NAMES if listed.get(n) == "review"]
    return keep, review


# ---------------------------------------------------------------- action.log
def action_events(actdir, name):
    ev = []
    if actdir is None:
        return ev
    f = os.path.join(actdir, name + ".log")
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
    """계획 preop('KSWO115=1')이 수신됐는지. 문제 있으면 note 문자열."""
    if not sc.get("preop"):
        return ""
    pid, val = sc["preop"].split("=")
    pw = br.get("preop_wall_s") or sc.get("preop_s")
    if not pw:   # Run 전 전환(_p000): 모의 시각 0초의 DIRECT CHANGE
        hit = find_direct(ev, None, pid, float(val), 0)
        return "" if hit else f"preop {sc['preop']}(Run 전) 수신 기록 못 찾음(action.log)"
    rw = dt.datetime.strptime(br["run_wall"], "%Y-%m-%dT%H:%M:%S")
    hit = find_direct(ev, rw + dt.timedelta(seconds=float(pw)), pid, float(val), float(pw))
    return "" if hit else f"preop {sc['preop']} 수신 기록 못 찾음(action.log)"


# ---------------------------------------------------------------- 증상 시각(정상 궤적 대비)
class NormalRef:
    def __init__(self, rows, names):
        self.kc = np.array([int(v[IX["KCNTOMS"]]) for v in rows], float)
        self.y = {n: np.array([num(v[IX[n]]) for v in rows]) for n in names}

    def interp(self, n, kc):
        return np.interp(kc, self.kc, self.y[n], left=np.nan, right=np.nan)


def onsets(ref, names, kc, rows, inj_kc, end_kc):
    kca = np.array(kc, float)
    pre = (kca >= kca[0] + PRE_START_KC) & (kca < inj_kc)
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
    kca = np.array(kc, float)
    ok = kca >= kca[0] + PRE_START_KC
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
def gather():
    """[(name, plan_row, batch_row, root, actdir, ic_num)] 계획 순서대로."""
    items = []
    for folder, plan_f, batch_f, act, ic in SOURCES:
        root = os.path.join(SRC, folder)
        plan = list(csv.DictReader(open(os.path.join(PLAN, plan_f), encoding="utf-8")))
        runs = {r["name"]: r for r in csv.DictReader(open(os.path.join(root, batch_f), encoding="utf-8"))
                if r["status"] == "ok"}
        for sc in plan:
            if sc["name"] not in runs:
                print("실행 기록 없음(ok 아님):", sc["name"])
                continue
            items.append((sc["name"], sc, runs[sc["name"]], root, os.path.join(root, act) if act else None, ic))
    return items


def main():
    items = gather()
    keep, review = candidates()
    for d in (OUT_RUNS, OUT_CONTEST, OUT_LOGS):
        os.makedirs(d, exist_ok=True)
    ref_item = next(i for i in items if i[0] == NORMAL_REF)
    ref = NormalRef(load_rows(ref_item[3], ref_item[2]["files"].split(";")), keep + review)
    meta, cmp_rows, bad, extra = [], [], [], {}

    for name, sc, br, root, actdir, ic in items:
        if name in SKIP:
            print(f"뺌: {name} ({SKIP[name]})")
            continue
        ev = action_events(actdir, name)
        rows = load_rows(root, br["files"].split(";"))
        notes = []
        if name.endswith("_d300"):
            rows = rows[CUT_D300:]
            notes.append(f"원본 앞 {CUT_D300}행 잘라 냄(기록 시작이 늦은 평가 흉내)")
        kc = [int(v[IX["KCNTOMS"]]) for v in rows]
        k0 = kc[0]
        dkc = np.diff(kc)
        if actdir and not ev:
            notes.append("action.log 사본 없음")
        if (dkc > 6).any() or (dkc <= 0).any():
            notes.append(f"KCNTOMS 간격 이상 gaps={(dkc > 6).sum()} dup={(dkc <= 0).sum()}")
        trip_i = next((i for i, v in enumerate(rows) if num(v[IX["KRXTRIP"]]) >= 0.5), None)
        preop = (f"{sc['preop']}@{sc.get('preop_s') or 'Run전'}" if sc.get("preop") else "")
        common = dict(label=sc["label"], ic_num=ic, preop=preop, log_vars_version="v1",
                      date=br["run_wall"][:10], raw=os.path.relpath(os.path.join(root, br["files"]), SRC).replace("\\", "/"))

        if sc["label"] == "NORMAL":
            if trip_i is not None:
                notes.append(f"정상 운전인데 트립 t={(kc[trip_i] - k0) / 5.0}")
            pn = preop_check(sc, br, ev) if actdir else ""
            if pn:
                notes.append(pn)
                bad.append(name)
            parts = [(name, rows, kc)]
            if name == NORMAL_REF:
                cuts = [0, *SPLIT_LONG, len(rows)]
                parts = [(name + "_" + "abc"[i], rows[a:b], kc[a:b]) for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:]))]
            for pname, prow, pkc in parts:
                pnotes = list(notes)
                if name == NORMAL_REF:
                    a = [0, *SPLIT_LONG]["abc".index(pname[-1])]
                    pnotes.append("v3 기준 정상 궤적(onset 기준). " + ("0~899행" if a == 0
                                  else f"{a}행부터 {len(prow)}행: 기록이 {a}초 늦게 시작한 정상"))
                else:
                    nd = normal_diff(ref, keep, pkc, prow)
                    pnotes.append(f"{NORMAL_REF} 대비 max(0.011,1%) 넘는 keep 변수 {len(nd)}개"
                                  + (": " + ", ".join(f"{n}@{t:g}" for t, n in nd[:8]) if nd else ""))
                dur = (pkc[-1] - pkc[0]) / 5.0
                meta.append(dict(common, file=pname, end_s=r2(dur), end_row=len(prow) - 1, n_rows=len(prow),
                                 contest_rows=len(prow), trip="no" if trip_i is None else "yes",
                                 trip_s="" if trip_i is None else r2((kc[trip_i] - k0) / 5.0), note="; ".join(pnotes)))
                write_csv(os.path.join(OUT_RUNS, pname + ".csv"), NAMES, prow)
                write_csv(os.path.join(OUT_CONTEST, pname + ".csv"), NAMES[1:], [v[1:] for v in prow])
            continue

        dur = (kc[-1] - k0) / 5.0
        resolvable = True
        if sc["method"] == "MALF":
            inj_kc, ok, chk, src, nn = malf_inject(sc, kc, rows, ev)
            notes += nn
        else:
            inj_kc, ok, chk, src, resolvable = set_inject(sc, br, kc, rows, ev)
        pn = preop_check(sc, br, ev)
        if pn:
            notes.append(pn)
            ok = False
        if not ok:
            bad.append(name)
        inj = (inj_kc - k0) / 5.0
        if trip_i is not None:
            trip_s = (kc[trip_i] - k0) / 5.0
            end, end_row = trip_s, trip_i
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

        onset, onset_var = br["inject_obs_s"], br["inject_obs_var"]
        if name.endswith("_d300"):   # 실행 기록의 inject_obs_s는 잘라 내기 전 시간축이라 strict로 바꾼다
            onset, onset_var = st_s, st_v
        if sc["kind"] == "LTDN":
            onset, onset_var = st_s, st_v
        if not resolvable:
            onset, onset_var = "", ""
            notes.append(f"목표값 변화가 기록 정밀도({PRECISION}) 밑 → onset_obs_s 비움")

        write_csv(os.path.join(OUT_RUNS, name + ".csv"), NAMES, rows)
        write_csv(os.path.join(OUT_CONTEST, name + ".csv"), NAMES[1:], [v[1:] for v in rows[:last + 1]])
        meta.append(dict(common, file=name, severity=sc["value"], inject_s=r2(inj), inject_row=r2(inj_row),
                         inject_src=src, inject_check=("ok: " if ok else "FAIL: ") + chk,
                         onset_obs_s=r2(onset), onset_obs_var=onset_var,
                         onset_strict_s=r2(st_s), onset_strict_var=st_v, onset_noise1_s=r2(n1_s), onset_noise1_var=n1_v,
                         end_s=r2(end), end_row=r2(end_row), n_rows=len(rows), contest_rows=last + 1,
                         trip="yes" if trip_s != "" else "no", trip_s=r2(trip_s), note="; ".join(notes)))
        dd = lambda a: "" if a == "" else round(float(a) - inj, 2)  # noqa: E731
        cmp_rows.append(dict(file=name, label=sc["label"], method=sc["method"], severity=sc["value"],
                             inject_plan=sc["inject_s"], inject_s=r2(inj), inject_row=r2(inj_row),
                             onset_obs_s=r2(onset), obs_minus_inject=dd(onset), onset_obs_var=onset_var,
                             onset_strict_s=r2(st_s), strict_minus_inject=dd(st_s), onset_strict_var=st_v,
                             onset_noise1_s=r2(n1_s), noise1_minus_inject=dd(n1_s), onset_noise1_var=n1_v,
                             trip_s=r2(trip_s), verified="ok" if ok else "FAIL"))

    mcols = ["file", "label", "severity", "inject_s", "inject_row", "inject_src", "inject_check",
             "onset_obs_s", "onset_obs_var", "onset_strict_s", "onset_strict_var", "onset_noise1_s", "onset_noise1_var",
             "end_s", "end_row", "n_rows", "contest_rows", "trip", "trip_s", "ic_num", "preop", "log_vars_version",
             "date", "raw", "note"]
    with open(OUT_META, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=mcols, restval="", lineterminator="\n")
        w.writeheader()
        w.writerows(meta)
    write_csv(os.path.join(OUT_CONTEST, "answers.csv"), ["file", "label", "inject", "end"],
              [[m["file"] + ".csv", m["label"], m.get("inject_row", ""), m["end_row"]] for m in meta])
    with open(os.path.join(OUT_LOGS, "inject_vs_onset_v3.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cmp_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(cmp_rows)
    with open(os.path.join(OUT_LOGS, "onset_detail_v3.txt"), "w", encoding="utf-8") as f:
        for n, e in extra.items():
            f.write(f"{n}\tstrict({e['n_strict']}개 변수): {e['strict']}\n\tnoise1({e['n_noise1']}개): {e['noise1']}\n")
    n_norm = sum(1 for m in meta if m["label"] == "NORMAL")
    print(f"metadata_v3.csv: {len(meta)}행 (NORMAL {n_norm} + 고장 {len(cmp_rows)}), 검증 실패 {len(bad)}: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
