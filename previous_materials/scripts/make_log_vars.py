#!/usr/bin/env python3
"""기록 변수 목록(log_vars_vN.dat) 생성. 근거: server2/src/initDb.C(이름·타입), simulator/db.txt(설명·계통).

사용: python3 make_log_vars.py v1   → lists/log_vars_v1.dat + lists/log_vars_v1_info.tsv
"""
import re, sys, os
from collections import OrderedDict

SRV = os.path.expanduser("~/FastCNS_RL/cc/ihs/dev/server2")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "lists")
MAXPOINTS = 1000

def load_db():
    src = open(f"{SRV}/src/initDb.C", errors="replace").read()
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    db = OrderedDict()
    for line in src.splitlines():
        m = re.match(r'\s*\{\s*"([^"]*)"\s*,\s*([^,]+),\s*([^,]+),', line)
        if m and m.group(1).strip() not in db:
            nm = m.group(1).strip()
            db[nm] = {"type": "INT" if m.group(2).strip() != "0" else "REAL"}
    for row in open(f"{SRV}/simulator/db.txt", errors="replace").read().splitlines()[1:]:
        f = row.split("\t")
        if f and f[0].strip() in db:
            d = db[f[0].strip()]
            d["desc"] = f[2].strip().strip('"') if len(f) > 2 else ""
            d["sys"] = f[5].strip() if len(f) > 5 else ""
    return db

# ---- v1 선정 규칙 -------------------------------------------------------
# 맨 앞: 시간·상태·사전조작 후보 (모델 입력 제외용)
HEAD = ["KCNTOMS", "KFZRUN", "KRXTRIP", "KTBTRIP", "KMALFU", "KTIMSC", "TDELTA",
        "KPORVM", "KLJ13", "KSWO115", "KLDM", "KLJ38", "BPORV", "BHTV"]
# 공정 계통(V*): 실수·정수 전부 포함 (아래 제외 제외)
PROC_SYS = ["VPRZSY", "VPRTEC", "VCVCSY", "VAUXSY", "VREACT", "VSTGRC", "VSTEAM",
            "VTURBS", "VELSYS", "VCONDV", "VCDTFW", "VMIXED"]
EXCLUDE_RE = [
    r"^KZROD\d+$",          # 개별 제어봉 52개 → 뱅크 위치 KZBANK1~8 로 대체
    r"^UFUEL\d+$",          # 노심 구역별 연료온도 → 평균 UFUELM 으로 대체
    r"^KCONTS\d+[AB]?$", r"^KPERMS\d+$",   # 연동(interlock) 신호: 100% 정상에서 거의 고정
    r"^KMAN(SI|CIA|CIB|FW|MS|RX)$", r"^K(SIBPS|SRTBS|IRTBS|PRTBS)$",  # 수동 작동/차단 스위치 상태
    r"^(KSTART|KTSCOLD|KTIME|KCTS|KPRINT|KSMAWR|KAXIAL|KTVINF|KMALSC)$",  # 시뮬레이터 내부 설정
    r"^KBACKUP$",           # NOT USED
    r"^(KMOSTP|KMOREV|KPHASE|KD15AF|KD15BF)$",  # 동기화 표시
    r"^[HE](LP|HP)",        # 급수가열기 엔탈피·질량 (온도·수위·유량은 유지)
]
# 계측기 지시값 ZINST 전부, 경보등 KLAMPO250~345 (NOT USED 제외) + 일부 상태등
EXTRA_LAMPS = [9, 95, 110, 111, 112, 117, 118, 119, 194, 195]

def select(db):
    out = OrderedDict()
    def add(n, why):
        if n in db and n not in out:
            out[n] = why
    for n in HEAD: add(n, "status")
    for n, d in db.items():
        if n.startswith("ZINST") and "NOT USED" not in d.get("desc", ""): add(n, "ZINST")
    for n, d in db.items():
        if d.get("sys") in PROC_SYS and not any(re.match(p, n) for p in EXCLUDE_RE):
            add(n, d["sys"])
    for k in EXTRA_LAMPS: add(f"KLAMPO{k}", "lamp")
    for n, d in db.items():
        m = re.match(r"^KLAMPO(\d+)$", n)
        if m and 250 <= int(m.group(1)) <= 345 and d.get("desc") and "NOT USED" not in d["desc"]:
            add(n, "alarm")
    return out

def main():
    ver = sys.argv[1] if len(sys.argv) > 1 else "v1"
    db = load_db()
    sel = select(db)
    missing = [n for n in HEAD if n not in db]
    assert not missing, f"HEAD 이름이 DB에 없음: {missing}"
    assert len(sel) <= MAXPOINTS, len(sel)
    assert all(len(n) <= 11 for n in sel)
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/log_vars_{ver}.dat", "w") as f:
        f.write("\n".join(sel) + "\n")
    with open(f"{OUT}/log_vars_{ver}_info.tsv", "w") as f:
        f.write("idx\tname\ttype\tgroup\tdesc\n")
        for i, (n, why) in enumerate(sel.items()):
            d = db[n]
            f.write(f"{i}\t{n}\t{d['type']}\t{why}\t{d.get('desc','')}\n")
    from collections import Counter
    print(f"{ver}: {len(sel)}개 (DB {len(db)}개 중)")
    for g, c in Counter(sel.values()).most_common(): print(f"  {g:8s} {c}")

if __name__ == "__main__":
    main()
