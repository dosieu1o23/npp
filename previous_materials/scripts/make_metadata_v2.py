#!/usr/bin/env python3
"""v2 시나리오 전체를 후처리한다. v1 scripts/make_metadata.py 를 복사해서 v2 에 맞게 고친 것(v1 은 그대로 둠).

v2 실행 방식(scripts/run_batch_v2.py): 시나리오마다 startA → Freeze → (MALF) → Run(KC=0) → ... → Freeze → stopA.
IC 를 불러오지 않는다. 수동 전환(preop)은 계획의 preop_s 초(주입 5초 전)에 보낸다.

입력 (읽기만 함. CNS·설치 폴더는 건드리지 않음)
- raw_v2/<name>.log            : PARAMLOG 원본
- logs/batch_v2_runs.csv       : 실행 기록(run_wall, preop_wall_s, set_wall_s, trip_s, inject_obs_s, files …)
- logs/v2_action/<name>.log    : 시나리오별 action.log 사본
- scenarios_plan_v2.csv        : 계획(label, kind, method, target, value, inject_s, preop, preop_s)

출력
- runs_v2/<name>.csv              : 1초 1행, 기록 변수 984개 전체(KCNTOMS 포함), 값은 로그 문자열 그대로
- contest_format_v2/<name>.csv    : 평가 형식. KCNTOMS 제거, 첫 행 = 0초, 평가 종료 행(end_row)까지
- contest_format_v2/answers.csv   : 정답표 file,label,inject,end (행 번호 기준 초)
- metadata_v2.csv                 : 열 구성은 v1 metadata.csv 와 똑같다
- logs/inject_vs_onset_v2.csv, logs/onset_detail_v2.txt

v1 과 다른 점
- 증상 시각(onset)의 기준 정상 궤적 = v2 NORMAL_r01 (raw_v2/NORMAL_r01.log). v1 test2b 아님.
- NORMAL_r01, NORMAL_r02 모두 시나리오로 포함(inject 비움, end = 마지막 행).
  NORMAL_r02 note 에 NORMAL_r01 대비 벗어난 keep 변수 수를 적는다(결정론 확인용).
- action.log 는 시나리오별 사본(logs/v2_action/<name>.log)만 본다.
- ic_num = 'startA', preop = 'KSWO115=1@145' 처럼 계획 시각까지 적는다. preop 수신은 action.log 로 검증해 note 에 남김.

시간 정의(모두 첫 데이터 행 기준) — v1 과 같음
- *_s   : KCNTOMS 기준 모의 초, t = (KCNTOMS - KCNTOMS_첫행) / 5
- *_row : 행 번호 기준 초(행 i = i초), KCNTOMS 사이 선형 보간

정답 주입 시각 inject_s — v1 과 같음
- Malfunction: action.log 의 MALF delay, 수신 시점 모의 시각(Freeze 중이라 0) → 발동 스텝 KC = 5*delay - 1.
    검증: 고장 직접 변수(WNETCH/WNETLD/URHXUT)가 발동 직후 행에서 튀거나(jump) 추세가 꺾임(trend)
- SET_PID: set_wall_s (Run 기준). 검증: action.log DIRECT CHANGE(값 일치, 모의 시각 ±1.5초, 벽시계 ±3초)
    + 대상 변수가 바뀐 행(기록 정밀도 0.01 밑이면 action.log 로만)

증상 시각(정답 아님) — 기준 궤적만 다르고 계산은 v1 과 같음
- onset_strict_s / onset_noise1_s / onset_obs_s (v1 docstring 참고)

사용: python3 scripts/make_metadata_v2.py
"""
import csv
import datetime as dt
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
AOP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import paramlog_rows as P  # noqa: E402

NAMES = P.var_names(os.path.join(AOP, "lists", "log_vars_v1.dat"))
IX = {n: i for i, n in enumerate(NAMES)}
NV = len(NAMES)
EVAL_AFTER_S = 300
PRECISION = 0.01                       # ParamLogger 실수 기록 정밀도(소수 둘째 자리)
NORMAL_REF = "NORMAL_r01"              # v2 기준 정상 궤적
PLAN = "scenarios_plan_v2.csv"
BATCH = os.path.join("logs", "batch_v2_runs.csv")
ACTDIR = os.path.join(AOP, "logs", "v2_action")
OUT_RUNS, OUT_CONTEST, OUT_META = "runs_v2", "contest_format_v2", "metadata_v2.csv"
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


def load_rows(files):
    out = []
    for f in files:
        out += [v for _, v in P.rows(os.path.join(AOP, f)) if len(v) == NV]
    return out


def candidates():
    """모델 입력 후보 = 기록 변수 중 model_input_exclude_v1.tsv 에 없는 것(keep)."""
    listed = {}
    with open(os.path.join(AOP, "lists", "model_input_exclude_v1.tsv")) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            listed[r["name"]] = r["decision"]
    keep = [n for n in NAMES if n not in listed]
    review = [n for n in NAMES if listed.get(n) == "review"]
    return keep, review


# ---------------------------------------------------------------- action.log (시나리오별 사본)
def action_events(name):
    f = os.path.join(ACTDIR, name + ".log")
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
    """계획 preop('KSWO115=1')이 preop_wall_s 근처에 수신됐는지. 문제 있으면 note 문자열."""
    if not sc["preop"]:
        return ""
    pid, val = sc["preop"].split("=")
    rw = dt.datetime.strptime(br["run_wall"], "%Y-%m-%dT%H:%M:%S")
    pw = float(br["preop_wall_s"] or sc["preop_s"])
    hit = find_direct(ev, rw + dt.timedelta(seconds=pw), pid, float(val), pw)
    return "" if hit else f"preop {sc['preop']} 수신 기록 못 찾음(action.log)"


# ---------------------------------------------------------------- 증상 시각(정상 궤적 대비)
class NormalRef:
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
    plan = {r["name"]: r for r in csv.DictReader(open(os.path.join(AOP, PLAN)))}
    runs = {}
    for r in csv.DictReader(open(os.path.join(AOP, BATCH))):
        if r["status"] == "ok" and r["name"] in plan:
            runs[r["name"]] = r
    missing = [n for n in plan if n not in runs]
    keep, review = candidates()
    for d in (OUT_RUNS, OUT_CONTEST):
        os.makedirs(os.path.join(AOP, d), exist_ok=True)

    nrows = load_rows(runs[NORMAL_REF]["files"].split(";"))
    ref = NormalRef(nrows, keep + review)
    meta, cmp_rows, bad, extra = [], [], [], {}

    order = sorted(runs, key=lambda n: int(plan[n]["order"]))
    for name in order:
        br, sc = runs[name], plan[name]
        ev = action_events(name)
        rows = load_rows(br["files"].split(";"))
        kc = [int(v[IX["KCNTOMS"]]) for v in rows]
        k0 = kc[0]
        dkc = np.diff(kc)
        notes = []
        if not ev:
            notes.append("action.log 사본 없음")
        if (dkc > 6).any() or (dkc <= 0).any():
            notes.append(f"KCNTOMS 간격 이상 gaps={(dkc > 6).sum()} dup={(dkc <= 0).sum()}")
        dur = (kc[-1] - k0) / 5.0
        trip_i = next((i for i, v in enumerate(rows) if num(v[IX["KRXTRIP"]]) >= 0.5), None)
        common = dict(file=name, label=sc["label"], n_rows=len(rows), ic_num="startA",
                      preop=f"{sc['preop']}@{sc['preop_s']}" if sc["preop"] else "",
                      log_vars_version="v1", date=br["run_wall"][:10], raw=br["files"])

        if sc["label"] == "NORMAL":
            if trip_i is not None:
                notes.append(f"정상 운전인데 트립 t={(kc[trip_i] - k0) / 5.0}")
            if name != NORMAL_REF:
                nd = normal_diff(ref, keep, kc, rows)
                notes.append(f"{NORMAL_REF} 대비 max(0.011,1%) 넘는 keep 변수 {len(nd)}개"
                             + (": " + ", ".join(f"{n}@{t:g}" for t, n in nd[:8]) if nd else ""))
            else:
                notes.append("v2 기준 정상 궤적(onset 기준)")
            meta.append(dict(common, end_s=r2(dur), end_row=len(rows) - 1, contest_rows=len(rows),
                             trip="no" if trip_i is None else "yes",
                             trip_s="" if trip_i is None else r2((kc[trip_i] - k0) / 5.0), note="; ".join(notes)))
            write_csv(os.path.join(AOP, OUT_RUNS, name + ".csv"), NAMES, rows)
            write_csv(os.path.join(AOP, OUT_CONTEST, name + ".csv"), NAMES[1:], [v[1:] for v in rows])
            continue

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
            if br["trip_s"] != "" and abs(float(br["trip_s"]) - trip_s) > 0.5:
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
        if sc["kind"] == "LTDN":
            onset, onset_var = st_s, st_v
        if not resolvable:
            onset, onset_var = "", ""
            notes.append(f"목표값 변화가 기록 정밀도({PRECISION}) 밑 → onset_obs_s 비움")

        write_csv(os.path.join(AOP, OUT_RUNS, name + ".csv"), NAMES, rows)
        write_csv(os.path.join(AOP, OUT_CONTEST, name + ".csv"), NAMES[1:], [v[1:] for v in rows[:last + 1]])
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

    mcols = ["file", "label", "severity", "inject_s", "inject_row", "inject_src", "inject_check",
             "onset_obs_s", "onset_obs_var", "onset_strict_s", "onset_strict_var", "onset_noise1_s", "onset_noise1_var",
             "end_s", "end_row", "n_rows", "contest_rows", "trip", "trip_s", "ic_num", "preop", "log_vars_version",
             "date", "raw", "note"]
    with open(os.path.join(AOP, OUT_META), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=mcols, restval="", lineterminator="\n")
        w.writeheader()
        w.writerows(meta)
    write_csv(os.path.join(AOP, OUT_CONTEST, "answers.csv"), ["file", "label", "inject", "end"],
              [[m["file"] + ".csv", m["label"], m.get("inject_row", ""), m["end_row"]] for m in meta])
    with open(os.path.join(AOP, "logs", "inject_vs_onset_v2.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cmp_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(cmp_rows)
    with open(os.path.join(AOP, "logs", "onset_detail_v2.txt"), "w") as f:
        for n, e in extra.items():
            f.write(f"{n}\tstrict({e['n_strict']}개 변수): {e['strict']}\n\tnoise1({e['n_noise1']}개): {e['noise1']}\n")
            if "review" in e:
                f.write(f"\treview 변수 strict: {e['review']}\n")
    n_norm = sum(1 for m in meta if m["label"] == "NORMAL")
    print(f"{OUT_META}: {len(meta)}행 (NORMAL {n_norm} + 고장 {len(cmp_rows)}), 계획에 있으나 실행 기록 없음 {missing}, "
          f"검증 실패 {len(bad)}: {bad}")
    return 1 if bad or missing else 0


if __name__ == "__main__":
    sys.exit(main())
