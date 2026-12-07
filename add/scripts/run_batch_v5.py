#!/usr/bin/env python3
"""v2 일괄 실행: 시나리오마다 startA 직후 상태(평가 초기 상태, 2026-11-30 IC 비교로 확인)에서 시작한다.

v1(run_batch.py)과 다른 점
  - IC를 불러오지 않는다. startA 직후 상태는 IC로 되돌릴 수 없으므로 **시나리오마다 startA → ... → stopA** 한다.
  - POSRV·TCS의 수동 전환(preop)은 처음이 아니라 계획의 preop_s 초에 보낸다(기본: 주입 5초 전).
  - 결과: raw_v2/<name>.log, logs/batch_v2_runs.csv, logs/batch_v2_<stamp>.log, logs/v2_action/<name>.log
흐름(시나리오마다)
  사전 점검(CNS 없음, PARAMLOG 없음) → startA → 15초 → Freeze → (MALF: delay=inject_s) → Run
  → (preop_s에 preop SET) → (SET 고장: inject_s에 SET) → 주입 후 300초(max_s) 또는 트립 후 15초 → Freeze
  → action.log 복사 → stopA → PARAMLOG.log를 raw_v2/로 mv → QC
안전
  - startA 전에 CNS 프로세스가 있으면(팀원 사용 가능성) 그 자리에서 멈춘다.
  - 실행 중이나 stopA 직전에 CNS 프로세스 구성이 startA 직후와 다르면 stopA 하지 않고 멈춘다.
  - 이어서 하기: raw_v2/<name>.log가 있으면 건너뛴다. 실패는 raw_v2/failed/로 옮기고 다음으로 간다.
  - 멈추기: logs/STOP_BATCH 파일을 만들면 지금 시나리오를 끝내고(stopA까지) 멈춘다.
사용
  python3 scripts/run_batch_v2.py --dry-run                         # 명령 순서만 출력
  python3 scripts/run_batch_v2.py --limit 2                          # 처음 2개(정상 600초 + AXBD)로 검증
  nohup python3 scripts/run_batch_v2.py > logs/nohup_batch_v2.out 2>&1 &   # 전체
"""
import argparse
import csv
import datetime as dt
import glob
import os
import shutil
import subprocess
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
AOP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cns_udp as U  # noqa: E402
import paramlog_rows as P  # noqa: E402

SIM = os.path.expanduser("~/FastCNS_RL/cc/ihs/dev/server2/simulator")
PLOG = os.path.join(SIM, "PARAMLOG.log")
V1 = os.path.join(AOP, "lists", "log_vars_v1.dat")
RAW = os.path.join(AOP, "raw_v5")
FAILED = os.path.join(RAW, "failed")
LOGS = os.path.join(AOP, "logs")
ACTDIR = os.path.join(LOGS, "v5_action")
STOPFILE = os.path.join(LOGS, "STOP_BATCH")
RUNS_CSV = os.path.join(LOGS, "batch_v5_runs.csv")
PAT = ["bihs_main", "RtScheduler", "ParamLogger", "HSIL", "AlarmList", "DCSSendComm", "DCSReadComm", "MMI"]
POST_TRIP_S = 15
WALL_MARGIN_S = 90
STARTA_WAIT_S = 15
STAMP = dt.datetime.now().strftime("%Y%m%d_%H%M")
LOGF = os.path.join(LOGS, "batch_v5_%s.log" % STAMP)
NAMES = P.var_names(V1)
NV = len(NAMES)
IX = {n: i for i, n in enumerate(NAMES)}
DRY = False


class Abort(Exception):
    """배치 전체를 멈춰야 하는 상황(stopA 하지 않음, 사용자 확인 필요)."""


def say(msg):
    line = "[%s] %s" % (dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    with open(LOGF, "a") as f:
        f.write(line + "\n")


def udp(fn, *args):
    pkt, desc = fn(*args)
    if DRY:
        say("  (dry) UDP %s" % desc)
        return
    U.send(pkt, desc)
    say("  UDP %s" % desc)


def nap(s):
    if not DRY:
        time.sleep(s)


def cns_pids():
    out = subprocess.run(["ps", "-u", os.environ.get("USER", "runtime"), "-o", "pid=,cmd="],
                         stdout=subprocess.PIPE, universal_newlines=True).stdout
    pids = []
    for ln in out.splitlines():
        if any(p in ln for p in PAT) and "xterm" not in ln and "grep" not in ln and "run_batch" not in ln:
            pids.append(ln.split()[0])
    return sorted(pids)


def port_open():
    out = subprocess.run(["ss", "-lun"], stdout=subprocess.PIPE, universal_newlines=True).stdout
    return ":7002 " in out


def splits():
    return sorted(glob.glob(os.path.join(SIM, "PARAMLOG.2*")))


def num(v):
    try:
        return float(v)
    except ValueError:
        return float("nan")


def start_cns(name):
    if DRY:
        say("  (dry) startA")
        return []
    if cns_pids():
        raise Abort("startA 전에 CNS 프로세스가 이미 있음 (팀원 사용 가능성)")
    with open(os.path.join(LOGS, "v2_startA.log"), "a") as lf:
        lf.write("\n### %s %s\n" % (dt.datetime.now().isoformat(timespec="seconds"), name))
        lf.flush()
        subprocess.run(["bash", "./startA"], cwd=SIM, stdout=lf, stderr=subprocess.STDOUT)
    time.sleep(STARTA_WAIT_S)
    started = cns_pids()
    if not port_open():
        raise Abort("startA 뒤 UDP 7002가 열리지 않음 (CNS는 켜둔 상태, 수동 확인 필요)")
    say("  startA → CNS 프로세스 %d개" % len(started))
    return started


def stop_cns(name, started):
    if DRY:
        say("  (dry) stopA")
        return
    if cns_pids() != started:
        raise Abort("stopA 직전 CNS 프로세스 구성이 startA 직후와 다름 → stopA 하지 않음")
    try:
        shutil.copy(os.path.join(SIM, "action.log"), os.path.join(ACTDIR, "%s.log" % name))
    except OSError as e:
        say("  주의: action.log 복사 실패: %s" % e)
    with open(os.path.join(LOGS, "v2_stopA.log"), "a") as lf:
        lf.write("\n### %s %s\n" % (dt.datetime.now().isoformat(timespec="seconds"), name))
        lf.flush()
        subprocess.run(["bash", "./stopA"], cwd=SIM, stdout=lf, stderr=subprocess.STDOUT)
    time.sleep(3)
    left = cns_pids()
    if left:
        raise Abort("stopA 뒤에도 CNS 프로세스 %d개가 남음" % len(left))
    say("  stopA")


# ---------------------------------------------------------------- 한 시나리오
def run_one(sc, started):
    name = sc["name"]
    inject = int(sc["inject_s"])
    max_s = int(sc["max_s"])
    method = sc["method"]
    preops = [p.split("=") for p in filter(None, sc["preop"].split(";"))]
    preop_s = int(sc["preop_s"]) if sc.get("preop_s") else None
    rec = dict(name=name, label=sc["label"], severity=sc["severity"], value=sc["value"], inject_plan=inject,
               preop=sc["preop"], preop_plan=sc.get("preop_s", ""), start=dt.datetime.now().isoformat(timespec="seconds"))

    udp(U.freeze); nap(2)
    if preops and preop_s is None:      # preop_s가 비어 있으면 v1처럼 Run 전에
        for k, v in preops:
            udp(U.set_pid, k.strip(), v.strip())
        preops = []
        nap(1)
    if method == "MALF":
        udp(U.malf, int(sc["target"]), int(float(sc["value"])), inject); nap(1)
    udp(U.run)
    t_run = time.monotonic()
    rec["run_wall"] = dt.datetime.now().isoformat(timespec="seconds")
    set_done = method != "SET"
    pre_done = not preops
    if DRY:
        if not pre_done:
            say("  (dry) t=%ds 에 preop %s" % (preop_s, sc["preop"]))
        if not set_done:
            say("  (dry) t=%ds 에 SET %s=%s" % (inject, sc["target"], sc["value"]))
        say("  (dry) 종료: t=%ds 또는 트립+%ds" % (max_s, POST_TRIP_S))
        udp(U.freeze)
        return rec
    kc0, trip_s, last_t = None, None, -1.0
    while True:
        el = time.monotonic() - t_run
        if not pre_done and el >= preop_s:
            for k, v in preops:
                udp(U.set_pid, k.strip(), v.strip())
            rec["preop_wall_s"] = round(el, 2)
            pre_done = True
        if not set_done and el >= inject:
            udp(U.set_pid, sc["target"], sc["value"])
            rec["set_wall_s"] = round(el, 2)
            set_done = True
        if kc0 is None:
            fr = P.first_complete_row(PLOG, NV)
            if fr:
                kc0 = int(fr[1][IX["KCNTOMS"]])
        lr = P.last_complete_row(PLOG, NV) if kc0 is not None else None
        if lr:
            vals = lr[1]
            last_t = (int(vals[IX["KCNTOMS"]]) - kc0) / 5.0
            if trip_s is None and int(vals[IX["KRXTRIP"]]) == 1:
                trip_s = last_t
                say("  트립 감지: t≈%.0fs" % trip_s)
            if trip_s is not None and last_t >= trip_s + POST_TRIP_S:
                break
            if last_t >= max_s:
                break
        if el > max_s + WALL_MARGIN_S:
            udp(U.freeze)
            raise RuntimeError("timeout: 벽시계 %.0fs 지났는데 모의 t=%.0fs" % (el, last_t))
        if int(el) % 60 == 0 and int(el) > 0 and cns_pids() != started:
            udp(U.freeze)
            raise Abort("실행 중 CNS 프로세스 구성이 바뀜")
        nxt = [x for x in ((None if pre_done else preop_s), (None if set_done else inject)) if x is not None]
        time.sleep(0.1 if nxt and min(nxt) - el <= 1.5 else 1.0)
    udp(U.freeze); nap(3)
    rec["end_wall"] = dt.datetime.now().isoformat(timespec="seconds")
    rec["trip_s_live"] = "" if trip_s is None else trip_s
    rec["kc_live0"] = kc0
    return rec


def move_logs(name, dest_dir):
    moved = []
    for k, sp in enumerate(splits(), 1):
        dst = os.path.join(dest_dir, "%s.part%d.log" % (name, k))
        shutil.move(sp, dst)
        moved.append(dst)
    if os.path.exists(PLOG):
        dst = os.path.join(dest_dir, "%s.log" % name)
        shutil.move(PLOG, dst)
        moved.append(dst)
    return moved


def qc(paths, sc):
    allrows = []
    for p in paths:
        allrows += P.rows(p)
    good = [v for _, v in allrows if len(v) == NV]
    bad = len(allrows) - len(good)
    kc = [int(v[IX["KCNTOMS"]]) for v in good]
    d = [b - a for a, b in zip(kc, kc[1:])]
    k0 = kc[0] if kc else 0
    t = [(k - k0) / 5.0 for k in kc]
    trip = next((t[i] for i, v in enumerate(good) if int(v[IX["KRXTRIP"]]) == 1), "")
    obs, var = "", ""
    if sc["method"] == "SET":
        tgt, val = sc["target"], float(sc["value"])
        var = tgt
        for i, v in enumerate(good):
            if abs(num(v[IX[tgt]]) - val) <= 0.006:
                obs = t[i]
                break
    elif sc["method"] == "MALF":
        cand = {"38": ["WCHGNO", "WCHARGT", "ZINST39", "PPRZ"], "37": ["UNRHXUT", "ZINST41", "WLETDNO"],
                "36": ["URHXUT", "ZINST44", "UCHGUT"]}.get(sc["target"], [])
        var = "/".join(cand)
        ip = int(sc["inject_s"])
        for nm in cand:
            if nm not in IX:
                continue
            y = [num(v[IX[nm]]) for v in good]
            base = [y[i] for i in range(len(t)) if ip - 10 <= t[i] < ip - 1]
            if len(base) < 3:
                continue
            slope = (base[-1] - base[0]) / max(1, len(base) - 1)
            ref, iref = base[-1], max(i for i in range(len(t)) if t[i] < ip - 1)
            scale = max(abs(ref) * 0.01, 0.05)
            for i in range(iref + 1, len(t)):
                if abs(y[i] - (ref + slope * (i - iref))) > scale:
                    if obs == "" or t[i] < obs:
                        obs, var = t[i], nm
                    break
    sw = [int(num(v[IX["KSWO115"]])) for v in good] if "KSWO115" in IX else []
    sw_on = next((t[i] for i, x in enumerate(sw) if x == 1), "")
    return dict(rows=len(allrows), bad_rows=bad, gaps=sum(1 for x in d if x > 6), dup=sum(1 for x in d if x <= 0),
                dur_s=t[-1] if t else 0, trip_s=trip, inject_obs_s=obs, inject_obs_var=var, kc_first=k0,
                kswo115_on_s=sw_on, files=";".join(os.path.relpath(p, AOP) for p in paths))


def append_run(rec):
    cols = ["name", "label", "severity", "value", "inject_plan", "preop", "preop_plan", "status", "start", "run_wall",
            "preop_wall_s", "set_wall_s", "end_wall", "rows", "bad_rows", "gaps", "dup", "dur_s", "trip_s_live",
            "trip_s", "inject_obs_s", "inject_obs_var", "kswo115_on_s", "kc_first", "kc_live0", "files", "error"]
    new = not os.path.exists(RUNS_CSV)
    with open(RUNS_CSV, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow(rec)


def wait_midnight(max_s):
    now = dt.datetime.now()
    end_est = now + dt.timedelta(seconds=max_s + 120)
    if end_est.date() != now.date():
        wake = dt.datetime.combine(end_est.date(), dt.time(0, 1, 0))
        say("자정을 넘김 → %s 까지 대기 (CNS 꺼진 상태)" % wake.strftime("%H:%M:%S"))
        if not DRY:
            time.sleep((wake - now).total_seconds())


# ---------------------------------------------------------------- 메인
def main():
    global DRY
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=os.path.join(AOP, "scenarios_plan_v5.csv"))
    ap.add_argument("--only", default="", help="쉼표로 구분한 시나리오 이름")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    DRY = a.dry_run
    for d in (RAW, FAILED, LOGS, ACTDIR):
        os.makedirs(d, exist_ok=True)

    with open(a.plan) as f:
        plan = sorted(csv.DictReader(f), key=lambda r: int(r["order"]))
    if a.only:
        want = set(a.only.split(","))
        plan = [r for r in plan if r["name"] in want]
        missing = want - {r["name"] for r in plan}
        if missing:
            sys.exit("계획에 없는 이름: %s" % missing)
    todo = [r for r in plan if not os.path.exists(os.path.join(RAW, r["name"] + ".log"))]
    if a.limit:
        todo = todo[:a.limit]
    say("v2 배치 시작: 계획 %d개 중 남은 %d개 (dry=%s) 로그 %s" % (len(plan), len(todo), DRY, os.path.relpath(LOGF, AOP)))
    if not todo:
        return 0

    if cns_pids():
        say("ABORT: CNS 프로세스가 이미 돌고 있음 (팀원 사용 가능성). 사용자 확인 필요")
        return 1
    if DRY:
        for sc in todo:
            say("=== %s (%s, %s %s=%s, inject %ss, preop '%s' @%s) ===" % (
                sc["name"], sc["label"], sc["method"], sc["target"], sc["value"], sc["inject_s"], sc["preop"],
                sc.get("preop_s", "")))
            start_cns(sc["name"])
            run_one(sc, [])
            stop_cns(sc["name"], [])
        tot = sum(int(r["max_s"]) + 45 for r in todo)
        say("(dry) %d개, 예상 %.1f시간" % (len(todo), tot / 3600.0))
        return 0
    if os.path.exists(PLOG) or splits():
        say("ABORT: 설치 폴더에 PARAMLOG.log 또는 분할 파일이 남아 있음")
        return 1
    with open(os.path.join(SIM, "ParameterLogGroupList.dat"), "rb") as f1, open(V1, "rb") as f2:
        if f1.read() != f2.read():
            say("ABORT: ParameterLogGroupList.dat 가 log_vars_v1 과 다름")
            return 1
    if os.path.exists(STOPFILE):
        say("ABORT: %s 가 있음(지우고 다시 실행)" % os.path.relpath(STOPFILE, AOP))
        return 1

    done = fail = 0
    try:
        for sc in todo:
            if os.path.exists(STOPFILE):
                say("STOP_BATCH 파일 발견 → 여기서 멈춤")
                break
            wait_midnight(int(sc["max_s"]))
            say("=== %s (%s, %s %s=%s, inject %ss, preop '%s' @%s) ===" % (
                sc["name"], sc["label"], sc["method"], sc["target"], sc["value"], sc["inject_s"], sc["preop"],
                sc.get("preop_s", "")))
            if not DRY and (os.path.exists(PLOG) or splits()):
                moved = move_logs("straggler_before_%s_%s" % (sc["name"], dt.datetime.now().strftime("%H%M%S")), LOGS)
                say("  주의: 시작 전에 PARAMLOG 파일이 있어 logs/로 옮김: %s" % moved)
            started = start_cns(sc["name"])
            try:
                rec = run_one(sc, started)
                stop_cns(sc["name"], started)
                if not DRY:
                    paths = move_logs(sc["name"], RAW)
                    if not paths:
                        raise RuntimeError("stopA 뒤 PARAMLOG.log 가 없음")
                    rec.update(qc(paths, sc))
                    say("  QC: " + ", ".join("%s=%s" % (k, rec.get(k, "")) for k in (
                        "rows", "bad_rows", "gaps", "dup", "dur_s", "trip_s", "inject_obs_s", "inject_obs_var",
                        "kswo115_on_s")))
                rec["status"] = "ok"
                done += 1
            except Abort:
                raise
            except Exception as e:
                fail += 1
                say("  ERROR %s: %s\n%s" % (sc["name"], e, traceback.format_exc()))
                if not DRY:
                    try:
                        U.send(*U.freeze()); time.sleep(3)
                    except Exception:
                        pass
                    if cns_pids():
                        stop_cns(sc["name"], started)   # 구성이 바뀌었으면 여기서 Abort
                    moved = move_logs("%s_%s" % (sc["name"], dt.datetime.now().strftime("%H%M%S")), FAILED)
                else:
                    moved = []
                rec = dict(name=sc["name"], label=sc["label"], status="failed", error=str(e),
                           files=";".join(os.path.relpath(p, AOP) for p in moved))
            if not DRY:
                append_run(rec)
    except Abort as e:
        say("ABORT: %s → 멈춤. 사용자 확인 필요 (CNS가 켜져 있을 수 있음: ps로 확인)" % e)
        return 3
    say("v2 배치 끝: 성공 %d, 실패 %d" % (done, fail))
    return 0


if __name__ == "__main__":
    sys.exit(main())
