#!/usr/bin/env python3
"""끝난 시나리오 전체를 후처리한다 (CLAUDE.md 5-2 6, 6장, 7장 "후처리").

출력
- runs/<name>.csv            : 1초 1행, 기록 변수 984개 전체(KCNTOMS 포함), 분할 조각(.partN) 합침, 값은 로그 문자열 그대로
- contest_format/<name>.csv  : 평가 형식. KCNTOMS 제거, 첫 행 = 0초, 평가 종료 행(end_row)까지
- contest_format/answers.csv : 정답표 file,label,inject,end  (행 번호 기준 초. 평가 CSV에는 시간 열이 없으므로)
- metadata.csv               : 시나리오별 기록(아래 열 설명)
- logs/inject_vs_onset.csv   : inject_s 와 onset 들의 비교표

시간 정의(모두 첫 데이터 행 기준)
- *_s   : KCNTOMS 기준 모의 초, t = (KCNTOMS - KCNTOMS_첫행) / 5
- *_row : 행 번호 기준 초(행 i = i초). ParamLogger 주기가 약 1.004초라 *_s 보다 최대 약 2초 작다.
          KCNTOMS 사이를 선형 보간한 소수 행 번호다.

정답 주입 시각 inject_s = 실제 주입 시각 [팀 결정, 2026-11-28]
- Malfunction(AXBD #38 / LTDN #36 / LTHX #37): action.log 의 MALF delay 와 수신 시점 모의 시각(Freeze 중이라 0)
    → 발동 스텝 KC_fire = KC_수신 + 5*delay - 1 (handler.f).  검증: 고장 직접 변수(WNETCH/WNETLD/URHXUT)가
    KC_fire 직후 행에서 튀거나(jump) 추세가 꺾임(trend)
- SET_PID(POSRV BPORV / TCS BHTV): run_batch 가 값을 보낸 시각 set_wall_s (Run 기준, 1배속).
    검증: action.log 의 DIRECT CHANGE 수신 기록(벽시계 = run_wall + set_wall_s ±3초, 값 일치, 모의 시각 ±1.5초).
    대상 변수가 바뀐 행도 참고로 본다(기록 정밀도 0.01 보다 작은 변화는 볼 수 없음)

증상 시각(정답 아님)
- onset_strict_s / _var : 모델 입력 후보(keep 770개) 중 NORMAL_r01 궤적(같은 KCNTOMS로 보간)에서 처음 벗어난 변수.
    변수별 임계값 = max(3 × 주입 전(5초~주입) 최대 차이, 0.011), 3행 연속 초과의 첫 행
- onset_noise1_s / _var : 위 임계값과 정상값의 1%(|y_normal| × 0.01) 중 큰 값 기준. 같은 3행 연속
- onset_obs_s / _var    : 기본은 run_batch QC 의 inject_obs_s. LTDN 은 onset_strict 로 바꿈(2026-11-28 결정).
    SET 에서 목표값 변화가 기록 정밀도(0.01)보다 작으면 비움

사용: python3 scripts/make_metadata.py  (읽기만 함: raw/, logs/, 설치 폴더 action.log. CNS 는 건드리지 않음)
"""
import csv
import datetime as dt
import glob
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
AOP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import paramlog_rows as P  # noqa: E402

SIM = os.path.expanduser("~/FastCNS_RL/cc/ihs/dev/server2/simulator")
NAMES = P.var_names(os.path.join(AOP, "lists", "log_vars_v1.dat"))
IX = {n: i for i, n in enumerate(NAMES)}
NV = len(NAMES)
EVAL_AFTER_S = 300
PRECISION = 0.01                       # ParamLogger 실수 기록 정밀도(소수 둘째 자리)
NORMAL = ("NORMAL_r01", "raw/TEST_normal_fresh-ic2_480s_r01.log", "2026-11-27")   # CLAUDE.md 5-1
DIRECT = {"38": "WNETCH", "37": "WNETLD", "36": "URHXUT"}   # 고장 직접 변수(검증 전용, 모델 입력 아님)
SET_TARGET = {"POSRV": "BPORV", "TCS": "BHTV"}
TIME_RE = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2})$")
SIMT_RE = re.compile(r"(\d+)\s*:\s*(\d+)\s*:\s*(\d+)")
DELAY_RE = re.compile(r"Delay\s*=\s*(\d+)")
NUM_RE = re.compile(r"Malf Num\s*=\s*(\d*)")
DC_RE = re.compile(r"PID=([A-Z0-9_]+?)VALUE=([-0-9.eE+]+)")
PRE_START_KC = 25                      # 주입 전 비교 구간 시작(5초). IC 직후 위상차가 큰 구간 제외(notes 11장)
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


# ---------------------------------------------------------------- action.log
def action_events():
    files = sorted(glob.glob(os.path.join(AOP, "logs", "batch_action_*.log")))
    live = os.path.join(SIM, "action.log")
    if os.path.exists(live):
        files.append(live)
    ev = []
    for f in files:
        with open(f, errors="replace") as fh:
            for i, ln in enumerate(fh):
                parts = ln.rstrip("\n").split("\t")
                if len(parts) < 3 or "REMOTE CLIENT" not in ln:
                    continue
                st = parts[0].strip()
                m = SIMT_RE.search(parts[1])
                sim_s = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else None
                ev.append((f, i, st if TIME_RE.match(st) else "", sim_s, ln))
    return ev


def tod(s):
    h, m, x = map(int, s.split(":"))
    return h * 3600 + m * 60 + x


def tod_dt(d):
    return d.hour * 3600 + d.minute * 60 + d.second


def find_malf(ev, run_wall):
    t = tod_dt(run_wall)
    hits = []
    for k, (f, i, st, sim_s, ln) in enumerate(ev):
        if "FREEZE => RUN" in ln and st and abs(tod(st) - t) <= 3:
            for j in range(k - 1, max(-1, k - 6), -1):
                if ev[j][0] != f or "FREEZE => RUN" in ev[j][4] or "INITIAL_CONDITION" in ev[j][4]:
                    break
                if "MALFUNCTION" in ev[j][4]:
                    md, mn = DELAY_RE.search(ev[j][4]), NUM_RE.search(ev[j][4])
                    hits.append((int(md[1]) if md else None, mn[1] if mn else "", sim_s, os.path.basename(f)))
                    break
    uniq = {h[:3] for h in hits}
    if len(uniq) == 1:
        return hits[0]
    return None if not hits else ("ambiguous", hits)


def find_direct(ev, when, target, value, sw):
    """when(벽시계) ±3초의 DIRECT CHANGE PID=target, 값 일치 → (systime, sim_s, src) 또는 None."""
    t = tod_dt(when)
    for f, i, st, sim_s, ln in ev:
        if "DIRECT CHANGE" not in ln or not st or abs(tod(st) - t) > 3:
            continue
        m = DC_RE.search(ln)
        if m and m[1] == target and abs(float(m[2]) - value) < 1e-4:
            if sim_s is not None and abs(sim_s - sw) <= 1.5:
                return st, sim_s, os.path.basename(f)
    return None


# ---------------------------------------------------------------- 주입 시각
def malf_inject(sc, br, kc, rows, ev):
    hit = find_malf(ev, dt.datetime.strptime(br["run_wall"], "%Y-%m-%dT%H:%M:%S"))
    notes = []
    if hit is None or hit[0] == "ambiguous":
        delay, kc_recv, src = int(sc["inject_s"]), 0, "plan"
        notes.append("action.log 에서 MALF 못 찾음(또는 중복) → 계획 delay 사용")
    else:
        delay, mnum, sim_s, src = hit
        if delay is None:
            delay = int(sc["inject_s"])
            notes.append("action.log Delay 칸 비어 있음 → 계획 delay 사용")
        elif delay != int(sc["inject_s"]):
            notes.append(f"action.log delay {delay} ≠ 계획 {sc['inject_s']}")
        if mnum and mnum != sc["target"]:
            notes.append(f"action.log malf {mnum} ≠ 계획 {sc['target']}")
        kc_recv = 5 * (sim_s or 0)
        if sim_s not in (0, None):
            notes.append(f"Run 시점 모의 시각 {sim_s}s ≠ 0")
    fire = kc_recv + 5 * delay - 1
    var = DIRECT[sc["target"]]
    y = [num(v[IX[var]]) for v in rows]
    nxt = next((i for i, k in enumerate(kc) if k >= fire), None)
    ok, how = False, ""
    if nxt is not None and nxt >= 4:
        d = np.diff(y[nxt - 4: nxt + 1])                 # 마지막이 발동 행으로 들어가는 변화
        jump, drift = abs(d[-1]), abs(d[-2])
        curv = abs(d[-1] - d[-2])                        # 추세 꺾임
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
    small = abs(val - base) < PRECISION + 1e-9   # 기록 정밀도 밑일 수 있는 변화
    rw = dt.datetime.strptime(br["run_wall"], "%Y-%m-%dT%H:%M:%S")
    dc = find_direct(ev, rw + dt.timedelta(seconds=sw), var, val, sw)
    parts, ok = [], dc is not None
    parts.append(f"action.log {dc[0]} 모의 {dc[1]}s ({dc[2]})" if dc else "action.log DIRECT CHANGE 못 찾음")
    ch = next((i for i in range(1, len(y)) if abs(y[i] - base) >= 0.005), None)
    if ch is not None:
        row_ok = (est_kc - 1 <= kc[ch] < est_kc + 6) and abs(y[ch] - val) <= 0.006
        parts.append(f"{var} {y[ch-1]:g}→{y[ch]:g} @KC{kc[ch-1]}→{kc[ch]} (sent KC{est_kc:.1f})"
                     + ("" if row_ok else " 행 불일치"))
        ok = ok and row_ok
    else:
        # 기록에 변화가 안 보임: 목표값 변화가 기록 정밀도(0.01) 밑이면 정상(검증은 action.log 로만), 아니면 실패
        parts.append(f"{var}: 기록 정밀도({PRECISION}) 밑이라 변화 안 보임" if small else f"{var}: 변화 없음")
        ok = ok and small
    return est_kc, ok, "; ".join(parts), "action.log+set_wall_s", ch is not None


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


def first(out, k):
    best = [(v[k], n) for n, v in out.items() if v[k] is not None]
    best.sort()
    return best


# ---------------------------------------------------------------- 시간 환산
def row_time(kc, k):
    """KCNTOMS 값 k 에 해당하는 소수 행 번호(행 i = i초)."""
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
    plan = {}
    for pf in ("scenarios_plan.csv", "scenarios_plan_main.csv"):
        p = os.path.join(AOP, pf)
        if os.path.exists(p):
            for r in csv.DictReader(open(p)):
                plan[r["name"]] = r
    runs = {}
    for r in csv.DictReader(open(os.path.join(AOP, "logs", "batch_runs.csv"))):
        if r["status"] == "ok" and r["name"] in plan:
            runs[r["name"]] = r
    ev = action_events()
    keep, review = candidates()
    for d in ("runs", "contest_format"):
        os.makedirs(os.path.join(AOP, d), exist_ok=True)

    nrows = load_rows([NORMAL[1]])
    ref = NormalRef(nrows, keep + review)
    meta, cmp_rows, bad, extra = [], [], [], {}

    # NORMAL_r01
    kc = [int(v[IX["KCNTOMS"]]) for v in nrows]
    write_csv(os.path.join(AOP, "runs", NORMAL[0] + ".csv"), NAMES, nrows)
    write_csv(os.path.join(AOP, "contest_format", NORMAL[0] + ".csv"), NAMES[1:], [v[1:] for v in nrows])
    meta.append(dict(file=NORMAL[0], label="NORMAL", end_s=(kc[-1] - kc[0]) / 5.0, end_row=len(kc) - 1,
                     n_rows=len(kc), contest_rows=len(kc), trip="no", ic_num=2, log_vars_version="v1",
                     date=NORMAL[2], raw=NORMAL[1], note="테스트 2b 기록(CLAUDE.md 5-1)"))

    for name in sorted(runs, key=lambda n: runs[n]["run_wall"]):
        br, sc = runs[name], plan[name]
        rows = load_rows(br["files"].split(";"))
        kc = [int(v[IX["KCNTOMS"]]) for v in rows]
        k0 = kc[0]
        dkc = np.diff(kc)
        notes = []
        if (dkc > 6).any() or (dkc <= 0).any():
            notes.append(f"KCNTOMS 간격 이상 gaps={(dkc > 6).sum()} dup={(dkc <= 0).sum()}")
        resolvable = True
        if sc["method"] == "MALF":
            inj_kc, ok, chk, src, nn = malf_inject(sc, br, kc, rows, ev)
            notes += nn
        else:
            inj_kc, ok, chk, src, resolvable = set_inject(sc, br, kc, rows, ev)
        if not ok:
            bad.append(name)
        inj = (inj_kc - k0) / 5.0
        trip_s = br["trip_s"]
        dur = (kc[-1] - k0) / 5.0
        if trip_s != "":
            end = float(trip_s)
            end_row = next(i for i, v in enumerate(rows) if int(v[IX["KRXTRIP"]]) == 1)
        else:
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
        if sc["kind"] in ("POSRV",) and float(sc["value"]) <= 0.01:
            orv = onsets(ref, review, kc, rows, inj_kc, end * 5 + k0)
            extra[name]["review"] = [(t(i), n) for i, n in first(orv, 0)[:5]]

        onset, onset_var = br["inject_obs_s"], br["inject_obs_var"]
        if sc["kind"] == "LTDN":
            onset, onset_var = st_s, st_v
        if not resolvable:
            onset, onset_var = "", ""
            notes.append(f"목표값 변화가 기록 정밀도({PRECISION}) 밑 → onset_obs_s 비움")

        write_csv(os.path.join(AOP, "runs", name + ".csv"), NAMES, rows)
        write_csv(os.path.join(AOP, "contest_format", name + ".csv"), NAMES[1:], [v[1:] for v in rows[:last + 1]])
        meta.append(dict(file=name, label=sc["label"], severity=sc["value"], inject_s=r2(inj), inject_row=r2(inj_row),
                         inject_src=src, inject_check=("ok: " if ok else "FAIL: ") + chk,
                         onset_obs_s=r2(onset), onset_obs_var=onset_var,
                         onset_strict_s=r2(st_s), onset_strict_var=st_v, onset_noise1_s=r2(n1_s), onset_noise1_var=n1_v,
                         end_s=r2(end), end_row=r2(end_row), n_rows=len(rows), contest_rows=last + 1,
                         trip="yes" if trip_s != "" else "no", trip_s=trip_s, ic_num=2, preop=sc["preop"],
                         log_vars_version="v1", date=br["run_wall"][:10], raw=br["files"], note="; ".join(notes)))
        dd = lambda a: "" if a == "" else round(float(a) - inj, 2)  # noqa: E731
        cmp_rows.append(dict(file=name, label=sc["label"], method=sc["method"], severity=sc["value"],
                             inject_plan=sc["inject_s"], inject_s=r2(inj), inject_row=r2(inj_row),
                             onset_obs_s=r2(onset), obs_minus_inject=dd(onset), onset_obs_var=onset_var,
                             onset_strict_s=r2(st_s), strict_minus_inject=dd(st_s), onset_strict_var=st_v,
                             onset_noise1_s=r2(n1_s), noise1_minus_inject=dd(n1_s), onset_noise1_var=n1_v,
                             verified="ok" if ok else "FAIL"))

    mcols = ["file", "label", "severity", "inject_s", "inject_row", "inject_src", "inject_check",
             "onset_obs_s", "onset_obs_var", "onset_strict_s", "onset_strict_var", "onset_noise1_s", "onset_noise1_var",
             "end_s", "end_row", "n_rows", "contest_rows", "trip", "trip_s", "ic_num", "preop", "log_vars_version",
             "date", "raw", "note"]
    with open(os.path.join(AOP, "metadata.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=mcols, restval="", lineterminator="\n")
        w.writeheader()
        w.writerows(meta)
    write_csv(os.path.join(AOP, "contest_format", "answers.csv"), ["file", "label", "inject", "end"],
              [[m["file"] + ".csv", m["label"], m.get("inject_row", ""), m["end_row"]] for m in meta])
    with open(os.path.join(AOP, "logs", "inject_vs_onset.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cmp_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(cmp_rows)
    with open(os.path.join(AOP, "logs", "onset_detail.txt"), "w") as f:
        for n, e in extra.items():
            f.write(f"{n}\tstrict({e['n_strict']}개 변수): {e['strict']}\n\tnoise1({e['n_noise1']}개): {e['noise1']}\n")
            if "review" in e:
                f.write(f"\treview 변수 strict: {e['review']}\n")
    print(f"metadata.csv: {len(meta)}행 (NORMAL 1 + 고장 {len(cmp_rows)}), 검증 실패 {len(bad)}: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
