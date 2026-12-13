#!/usr/bin/env python3
"""CNS server2 원격 제어 클라이언트 (DCSReadComm, UDP 7002).

근거: server2/include/DCSComm.h (CNSCNTLMSG), server2/src/DCSReadComm.C (processData)
응답(ack)이 없으므로 수신 여부는 simulator/action.log 로 확인한다.

사용 예:
  python3 cns_udp.py freeze
  python3 cns_udp.py run
  python3 cns_udp.py ic 2            # ⚠️ 원격 ic_num=N → snapshot{N-1}.snap 로드 (2 = snapshot1 = 100%)
  python3 cns_udp.py malf 36 15 120  # 번호, 강도(option), delay(초, 수신 시점 기준 상대)
  python3 cns_udp.py set BPORV 0.05  # Direct Change (DB 타입에 따라 ival/fval 사용)
  python3 cns_udp.py --dry-run run   # 보내지 않고 패킷만 출력

SNAPSHOT(3) 은 snaplist/snapshotN.snap 을 덮어쓰므로 의도적으로 구현하지 않는다.
TIME_SCALE(5) 은 TDELTA 를 바꿔 KCNTOMS 와 모의시간이 어긋나므로 구현하지 않는다.
"""
import argparse
import datetime
import os
import socket
import struct
import sys

HOST = "127.0.0.1"
PORT = 7002  # server2 전용 (server1=7004, ...)

OP_RUN_FREEZE, OP_IC, OP_MALF, OP_SET_PID = 1, 2, 4, 7
# opcode, run_freeze, ic_num, snap_num, malf_num, malf_option, malf_delay,
# time_scale, ival, one_step, sig_type, fval, pid[32], snap_desc[32]
FMT = "<11if32s32s"
assert struct.calcsize(FMT) == 112

HERE = os.path.dirname(os.path.abspath(__file__))
CMD_LOG = os.path.join(HERE, "..", "logs", "udp_commands.log")


def build(opcode, run_freeze=0, ic_num=0, malf_num=0, malf_option=0, malf_delay=0,
          ival=0, sig_type=0, fval=0.0, pid=""):
    pidb = pid.encode("ascii")
    if len(pidb) >= 32:
        raise ValueError("pid too long")
    return struct.pack(FMT, opcode, run_freeze, ic_num, 0, malf_num, malf_option,
                       malf_delay, 0, ival, 0, sig_type, fval, pidb, b"")


def send(pkt, desc, dry_run=False):
    stamp = datetime.datetime.now().isoformat(timespec="milliseconds")
    if dry_run:
        print(f"[dry-run] {desc}: {pkt.hex()}")
        return
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.sendto(pkt, (HOST, PORT))
    os.makedirs(os.path.dirname(CMD_LOG), exist_ok=True)
    with open(CMD_LOG, "a") as f:
        f.write(f"{stamp}\t{desc}\n")
    print(f"sent {desc} -> {HOST}:{PORT}")


def run():            return build(OP_RUN_FREEZE, run_freeze=1), "RUN"
def freeze():         return build(OP_RUN_FREEZE, run_freeze=0), "FREEZE"
def ic(n):            return build(OP_IC, ic_num=n), f"IC ic_num={n} (loads snapshot{n-1}.snap)"
def malf(num, opt, delay):
    if not (1 <= num <= 79):
        raise ValueError("malf num 1..79")
    return build(OP_MALF, malf_num=num, malf_option=opt, malf_delay=delay), \
        f"MALF num={num} opt={opt} delay={delay}"
def set_pid(pid, value):
    # DCSReadComm 은 DB 의 sig_type 으로 ival/fval 을 고르므로 둘 다 채운다.
    v = float(value)
    return build(OP_SET_PID, pid=pid, ival=int(round(v)), fval=v, sig_type=0), \
        f"SET {pid}={value}"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    sub = ap.add_subparsers(dest="cmd")  # python3.6: required= 미지원
    sub.add_parser("run"); sub.add_parser("freeze")
    p = sub.add_parser("ic"); p.add_argument("n", type=int)
    p = sub.add_parser("malf"); p.add_argument("num", type=int); p.add_argument("opt", type=int); p.add_argument("delay", type=int)
    p = sub.add_parser("set"); p.add_argument("pid"); p.add_argument("value")
    a = ap.parse_args(argv)
    if a.cmd is None:
        ap.error("command required")
    if a.cmd == "run": pkt, d = run()
    elif a.cmd == "freeze": pkt, d = freeze()
    elif a.cmd == "ic": pkt, d = ic(a.n)
    elif a.cmd == "malf": pkt, d = malf(a.num, a.opt, a.delay)
    else: pkt, d = set_pid(a.pid, a.value)
    send(pkt, d, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
