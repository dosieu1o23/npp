#!/usr/bin/env python3
"""scenarios_plan.csv 의 시나리오를 차례로 실행한다 (CLAUDE.md 5-2, 5-3).

흐름: 사전 점검 → startA → [시나리오마다: Freeze → ic 2 → 사전 조작 → (MALF) → Run → (SET at inject_s)
      → 주입 후 300초 또는 트립 후 15초 → Freeze → PARAMLOG.log 를 raw/<name>.log 로 mv → QC] → stopA

- 이어서 하기: raw/<name>.log 가 이미 있으면 건너뛴다. 실패한 시나리오는 raw/failed/ 로 옮기고 다음으로 간다.
- 멈추기: logs/STOP_BATCH 파일을 만들면 지금 시나리오가 끝난 뒤 정상 종료(stopA)한다.
- CNS 프로세스 구성이 startA 직후와 달라지면(팀원 사용 가능성) 즉시 멈추고 stopA 하지 않는다.
- 결과 기록: logs/batch_runs.csv (시나리오별 QC), logs/batch_<stamp>.log (진행 로그)

사용:
  python3 scripts/run_batch.py --dry-run                     # 명령 순서만 출력(CNS 안 건드림)
  python3 scripts/run_batch.py --only POSRV_s0.1_i120_r01 --check-recreate   # 1개 검증
  nohup python3 scripts/run_batch.py > logs/nohup_batch.out 2>&1 &              # 전체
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
RAW = os.path.join(AOP, "raw_v3")
FAILED = os.path.join(RAW, "failed")
LOGS = os.path.join(AOP, "logs")
STOPFILE = os.path.join(LOGS, "STOP_BATCH")
RUNS_CSV = os.path.join(LOGS, "batch_v3_ic_runs.csv")
PAT = ["bihs_main", "RtScheduler", "ParamLogger", "HSIL", "AlarmList", "DCSSendComm", "DCSReadComm", "MMI"]
POST_TRIP_S = 15
WALL_MARGIN_S = 90   # 모의 시간 기준 종료가 벽시계로 이만큼 늦어지면 timeout
STAMP = dt.datetime.now().strftime("%Y%m%d_%H%M")
LOGF = os.path.join(LOGS, f"batch_v3_ic_{STAMP}.log")
NAMES = P.var_names(V1)
NV = len(NAMES)
IX = {n: i for i, n in enumerate(NAMES)}
DRY = False


class Abort(Exception):
    """배치 전체를 멈춰야 하는 상황(stopA 하지 않음)."""


def say(msg):
    line = f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    with open(LOGF, "a") as f:
        f.write(line + "\n")


def udp(fn, *args):
    pkt, desc = fn(*args)
    if DRY:
        say(f"  (dry) UDP {desc}")
        return
    U.send(pkt, desc)
    say(f"  UDP {desc}")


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


# ---------------------------------------------------------------- 한 시나리오
def run_one(sc, started):
    name = sc["name"]
    inject = int(sc["inject_s"])
    max_s = int(sc["max_s"])
    say(f"=== {name} ({sc['label']}, {sc['method']} {sc['target']}={sc['value']}, inject {inject}s, preop '{sc['preop']}') ===")
    if not DRY and os.path.exists(PLOG):  # 이전 시나리오 mv 뒤 늦게 쓰인 행 → 따로 보관하고 계속
        dst = os.path.join(LOGS, f"straggler_before_{name}_{dt.datetime.now():%H%M%S}.log")
        shutil.move(PLOG, dst)
        say(f"  주의: 시작 전에 PARAMLOG.log 가 있어 {os.path.relpath(dst, AOP)} 로 옮김")
    rec = dict(name=name, label=sc["label"], severity=sc["severity"], value=sc["value"], inject_plan=inject,
               preop=sc["preop"], start=dt.datetime.now().isoformat(timespec="seconds"))

    udp(U.freeze); nap(2)
    udp(U.ic, int(sc["ic_udp"])); nap(3)
    for p in filter(None, sc["preop"].split(";")):
        k, v = p.split("=")
        udp(U.set_pid, k.strip(), v.strip())
    nap(1)
    if sc["method"] == "MALF":
        udp(U.malf, int(sc["target"]), int(float(sc["value"])), inject); nap(1)
    udp(U.run)
    t_run = time.monotonic()
    rec["run_wall"] = dt.datetime.now().isoformat(timespec="seconds")
    set_done = sc["method"] != "SET"
    kc0, trip_s, last_t = None, None, -1.0
    if DRY:
        if not set_done:
            say(f"  (dry) t={inject}s 에 SET {sc['target']}={sc['value']}")
        say(f"  (dry) 종료: t={max_s}s 또는 트립+{POST_TRIP_S}s")
        udp(U.freeze)
        return rec
    while True:
        el = time.monotonic() - t_run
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
                say(f"  트립 감지: t≈{trip_s:.0f}s")
            if trip_s is not None and last_t >= trip_s + POST_TRIP_S:
                break
            if last_t >= max_s:
                break
        if el > max_s + WALL_MARGIN_S:
            udp(U.freeze)
            raise RuntimeError(f"timeout: 벽시계 {el:.0f}s 지났는데 모의 t={last_t:.0f}s")
        if int(el) % 60 == 0 and int(el) > 0:
            if cns_pids() != started:
                udp(U.freeze)
                raise Abort("실행 중 CNS 프로세스 구성이 바뀜")
        time.sleep(1.0 if set_done or inject - el > 1.5 else 0.1)
    udp(U.freeze); nap(3)
    rec["end_wall"] = dt.datetime.now().isoformat(timespec="seconds")
    rec["trip_s_live"] = "" if trip_s is None else trip_s

    # 파일 옮기기: 분할 조각이 있으면 먼저(앞부분), 그다음 PARAMLOG.log
    parts = []
    for k, sp in enumerate(splits(), 1):
        dst = os.path.join(RAW, f"{name}.part{k}.log")
        shutil.move(sp, dst)
        parts.append(dst)
    dst = os.path.join(RAW, f"{name}.log")
    shutil.move(PLOG, dst)
    say(f"  PARAMLOG.log → raw/{os.path.basename(dst)}" + (f" (+분할 조각 {len(parts)}개)" if parts else ""))
    rec.update(qc(parts + [dst], sc, kc0))
    say("  QC: " + ", ".join(f"{k}={rec[k]}" for k in ("rows", "bad_rows", "gaps", "dup", "dur_s", "trip_s", "inject_obs_s", "inject_obs_var")))
    return rec


def qc(paths, sc, kc0):
    allrows = []
    for p in paths:
        allrows += P.rows(p)
    good = [v for _, v in allrows if len(v) == NV]
    bad = len(allrows) - len(good)
    kc = [int(v[IX["KCNTOMS"]]) for v in good]
    d = [b - a for a, b in zip(kc, kc[1:])]
    gaps = sum(1 for x in d if x > 6)
    dup = sum(1 for x in d if x <= 0)
    k0 = kc[0] if kc else 0
    t = [(k - k0) / 5.0 for k in kc]
    trip = next((t[i] for i, v in enumerate(good) if int(v[IX["KRXTRIP"]]) == 1), "")
    # 실제 주입 확인: SET 은 대상 변수가 값에 도달한 첫 행, MALF 는 주입 예정 전후로 처음 바뀐 증상 변수 행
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
                "36": ["URHXUT", "ZINST44", "UCHGUT"]}[sc["target"]]
        var = "/".join(cand)
        # 주입 예정 15초 전 값 대비 기울기 변화는 다음 단계 분석에서. 여기서는 예정 시각 이후 첫 '눈에 띄는 변화'
        ip = int(sc["inject_s"])
        for name in cand:
            if name not in IX:
                continue
            y = [num(v[IX[name]]) for v in good]
            base = [y[i] for i in range(len(t)) if ip - 10 <= t[i] < ip - 1]
            if len(base) < 3:
                continue
            slope = (base[-1] - base[0]) / max(1, len(base) - 1)
            ref, iref = base[-1], max(i for i in range(len(t)) if t[i] < ip - 1)
            scale = max(abs(ref) * 0.01, 0.05)
            for i in range(iref + 1, len(t)):
                pred = ref + slope * (i - iref)
                if abs(y[i] - pred) > scale:
                    if obs == "" or t[i] < obs:
                        obs, var = t[i], name
                    break
    return dict(rows=len(allrows), bad_rows=bad, gaps=gaps, dup=dup, dur_s=t[-1] if t else 0,
                trip_s=trip, inject_obs_s=obs, inject_obs_var=var, kc_first=k0, kc_live0=kc0,
                files=";".join(os.path.relpath(p, AOP) for p in paths))


def append_run(rec):
    cols = ["name", "label", "severity", "value", "inject_plan", "preop", "status", "start", "run_wall", "set_wall_s",
            "end_wall", "rows", "bad_rows", "gaps", "dup", "dur_s", "trip_s_live", "trip_s", "inject_obs_s",
            "inject_obs_var", "kc_first", "kc_live0", "files", "error"]
    new = not os.path.exists(RUNS_CSV)
    with open(RUNS_CSV, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow(rec)


def check_recreate(started):
    """옮긴 뒤 ParamLogger 가 새 PARAMLOG.log 를 만드는지 확인(짧게 Run 5초). 결과 파일은 logs/ 로."""
    say("=== 확인: mv 후 PARAMLOG.log 재생성 ===")
    udp(U.freeze); nap(2); udp(U.ic, 2); nap(3); udp(U.run); nap(6); udp(U.freeze); nap(3)
    if os.path.exists(PLOG):
        rs = P.rows(PLOG)
        with open(PLOG, errors="replace") as f:
            head = f.readline().strip()
        dst = os.path.join(LOGS, f"recreate_check_{STAMP}.log")
        shutil.move(PLOG, dst)
        say(f"  새 PARAMLOG.log 생성됨: {len(rs)}행, 완전한 행 {sum(len(v) == NV for _, v in rs)}, "
            f"첫 줄 '{head[:40]}' → {os.path.relpath(dst, AOP)}")
    else:
        say("  ⚠️ PARAMLOG.log 가 다시 생기지 않음 → 시나리오별 mv 방식 사용 불가")


# ---------------------------------------------------------------- 메인
def main():
    global DRY
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=os.path.join(AOP, "scenarios_plan_v3_ic.csv"))
    ap.add_argument("--only", default="", help="쉼표로 구분한 시나리오 이름")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check-recreate", action="store_true", help="마지막에 mv 후 로그 재생성 확인")
    a = ap.parse_args()
    DRY = a.dry_run
    os.makedirs(FAILED, exist_ok=True)

    with open(a.plan) as f:
        plan = sorted(csv.DictReader(f), key=lambda r: int(r["order"]))
    if a.only:
        want = set(a.only.split(","))
        plan = [r for r in plan if r["name"] in want]
        missing = want - {r["name"] for r in plan}
        if missing:
            sys.exit(f"계획에 없는 이름: {missing}")
    todo = [r for r in plan if not os.path.exists(os.path.join(RAW, r["name"] + ".log"))]
    if a.limit:
        todo = todo[:a.limit]
    say(f"배치 시작: 계획 {len(plan)}개 중 남은 {len(todo)}개 (dry={DRY}) 로그 {os.path.relpath(LOGF, AOP)}")
    if not todo:
        return 0

    # 사전 점검
    if cns_pids():
        say("ABORT: CNS 프로세스가 이미 돌고 있음 (팀원 사용 가능성). 사용자 확인 필요")
        return 1
    if os.path.exists(PLOG) or splits():
        say("ABORT: 설치 폴더에 PARAMLOG.log 또는 분할 파일이 남아 있음")
        return 1
    with open(os.path.join(SIM, "ParameterLogGroupList.dat"), "rb") as f1, open(V1, "rb") as f2:
        if f1.read() != f2.read():
            say("ABORT: ParameterLogGroupList.dat 가 log_vars_v1 과 다름")
            return 1
    if os.path.exists(STOPFILE):
        say(f"ABORT: {os.path.relpath(STOPFILE, AOP)} 가 있음(지우고 다시 실행)")
        return 1

    if DRY:
        for sc in todo:
            run_one(sc, [])
        return 0

    say("startA")
    with open(os.path.join(LOGS, f"startA_batch_{STAMP}.log"), "w") as lf:
        subprocess.run(["bash", "./startA"], cwd=SIM, stdout=lf, stderr=subprocess.STDOUT)
    time.sleep(15)
    started = cns_pids()
    say(f"CNS 프로세스 {len(started)}개")
    if not port_open():
        say("ABORT: UDP 7002 가 열리지 않음 (CNS 는 켜둔 상태. 수동 확인 필요)")
        return 2

    rc, done, fail = 0, 0, 0
    try:
        for sc in todo:
            if os.path.exists(STOPFILE):
                say("STOP_BATCH 파일 발견 → 여기서 멈춤")
                break
            now = dt.datetime.now()
            end_est = now + dt.timedelta(seconds=int(sc["max_s"]) + 60)
            if end_est.date() != now.date():
                wake = dt.datetime.combine(end_est.date(), dt.time(0, 0, 30))
                say(f"자정을 넘김 → {wake:%H:%M:%S} 까지 대기(Freeze)")
                time.sleep((wake - now).total_seconds())
            try:
                rec = run_one(sc, started)
                rec["status"] = "ok"
                done += 1
            except Abort:
                raise
            except Exception as e:  # 시나리오 하나 실패 → 기록하고 다음으로
                fail += 1
                say(f"  ERROR {sc['name']}: {e}\n{traceback.format_exc()}")
                try:
                    U.send(*U.freeze()); time.sleep(3)
                except Exception:
                    pass
                moved = []
                for p in splits() + ([PLOG] if os.path.exists(PLOG) else []):
                    dst = os.path.join(FAILED, f"{sc['name']}_{dt.datetime.now():%H%M%S}_{os.path.basename(p)}")
                    shutil.move(p, dst)
                    moved.append(os.path.relpath(dst, AOP))
                rec = dict(name=sc["name"], label=sc["label"], status="failed", error=str(e), files=";".join(moved))
            append_run(rec)
            if cns_pids() != started or not port_open():
                raise Abort("CNS 프로세스 구성이 바뀌었거나 7002 가 닫힘")
        if a.check_recreate:
            check_recreate(started)
    except Abort as e:
        say(f"ABORT: {e} → stopA 하지 않고 멈춤. 사용자 확인 필요")
        return 3

    if cns_pids() != started:
        say("ABORT: startA 이후 CNS 프로세스 구성이 바뀜. stopA 하지 않음")
        return 3
    shutil.copy(os.path.join(SIM, "action.log"), os.path.join(LOGS, f"batch_action_{STAMP}.log"))
    say("stopA")
    with open(os.path.join(LOGS, f"stopA_batch_{STAMP}.log"), "w") as lf:
        subprocess.run(["bash", "./stopA"], cwd=SIM, stdout=lf, stderr=subprocess.STDOUT)
    time.sleep(2)
    say(f"stopA 후 CNS 프로세스 {len(cns_pids())}개")
    if os.path.exists(PLOG) or splits():
        say("주의: stopA 후 PARAMLOG 파일이 남아 있음(Freeze 뒤 1행 기록 가능성) → 확인 필요")
    say(f"배치 끝: 성공 {done}, 실패 {fail}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
