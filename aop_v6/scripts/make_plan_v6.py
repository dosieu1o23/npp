#!/usr/bin/env python3
"""v6 계획: 실제 평가처럼 한 번만 채점할 새 시험 데이터. → scenarios_plan_v6.csv

학습·선택에 쓰지 않는다(채점 전까지 열어 보지 않는다). seed 20261212로 고정이라 다시 돌려도 같은 계획이 나온다.

구성
- A. startA 직후 고장 10개 (5종 × 2)
- B. startA에서 d초 늦게 시작하는 고장 10개 (5종 × 2). 공지가 공개하지 않은 "시작 시점". d는 60~1200초를 10칸으로 나눠 한 칸에 하나
- C. ic1(snapshot1) 고장 5개 (5종 × 1). 이 중 2개는 100~600초 늦게 시작
- D. 정상 3개: startA에서 늦게 시작하며 수동 전환만 하는 정상 2개 + ic1 정상 2400초(후처리에서 900초 이후를 3조각으로 나눔) → 정상 시나리오 5개

무작위로 정하는 것
- 강도: 강의 범위(AXBD·LTDN·LTHX·TCS 1~100, POSRV 0~1 중 0.01~1)를 로그 눈금 5칸으로 나눠, 고장 종류마다 약한 것부터 강한 것까지 한 칸에 하나
- 주입: 기록 시작 후 60~180초. 같은 강도·같은 시작 상태의 기존 run과 10초 안으로 겹치면 다시 뽑음
- 수동 전환(POSRV KSWO115, TCS KSWO228): 기록 시작 ~ 주입 5초 전 (공지가 공개하지 않은 "전환 시점")
"""
import csv
import glob
import os
import random
import re

HERE = os.path.dirname(os.path.abspath(__file__))
AOP = os.path.dirname(HERE)
REPO = os.path.dirname(AOP)
SEED, REP = 20261212, 7
KINDS = {"AXBD": ("AXBD[LK]", "MALF", "38"), "LTDN": ("LTDN[LK]", "MALF", "36"), "LTHX": ("LTHX[LK]", "MALF", "37"),
         "POSRV": ("POSRV[VO]", "SET", "BPORV"), "TCS": ("TCS[VC]", "SET", "BHTV")}
PREOP = {"POSRV": "KSWO115=1", "TCS": "KSWO228=1"}
COLS = ["order", "name", "label", "kind", "method", "target", "severity", "value", "inject_s", "preop", "preop_s",
        "rep", "max_s", "seed", "ic_udp", "start_d", "note"]
rng = random.Random(SEED)


def used():
    """기존 run의 (종류, 강도, ic1 여부, d) → 주입 시각들."""
    out = {}
    for f in glob.glob(os.path.join(REPO, "data", "metadata_*.csv")) + glob.glob(os.path.join(REPO, "add", "data", "aop_v5", "metadata_*.csv")):
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            m = re.match(r"([A-Z]+)_s([\d.]+)_i(\d+)_", r["file"])
            if m:
                out.setdefault((m[1], float(m[2]), r["file"].endswith("_ic1"), "_d" in r["file"]), []).append(int(m[3]))
    return out


def severity(kind, k):
    lo, hi = k / 5, (k + 1) / 5
    u = 10 ** (2 * rng.uniform(lo, hi))          # 1~100 로그 눈금
    if kind == "POSRV":
        return float("%.2g" % (u / 100))         # 0.01~1
    return max(1, min(100, int(round(u))))


def main():
    old = used()
    strata = {k: rng.sample(range(5), 5) for k in KINDS}                       # 종류별 강도 칸 → A, A, B, B, C
    ds = [rng.randint(60 + 114 * i, 60 + 114 * (i + 1) - 1) for i in range(10)]  # B의 d
    rng.shuffle(ds)
    late_c = dict(zip(rng.sample(list(KINDS), 2), [rng.randint(100, 350), rng.randint(351, 600)]))
    groups = {"A": [], "B": [], "C": [], "D": []}
    for kind, (label, method, target) in KINDS.items():
        for slot, g in enumerate("AABBC"):
            d = ds.pop() if g == "B" else late_c.get(kind, 0) if g == "C" else 0
            s = severity(kind, strata[kind][slot])
            while True:
                i = rng.randint(60, 180)
                if all(abs(i - x) > 10 for x in old.get((kind, float(s), g == "C", d > 0), [])):
                    break
            old.setdefault((kind, float(s), g == "C", d > 0), []).append(i)
            stag = "s%g" % s if kind == "POSRV" else "s%03d" % s
            name = "%s_%s_i%03d_r%02d%s%s" % (kind, stag, i, REP, "_ic1" if g == "C" else "", "_d%d" % d if d else "")
            value = "%g" % s if kind != "TCS" else "%.4f" % (0.87 * (1 - s / 100))
            groups[g].append(dict(name=name, label=label, kind=kind, method=method, target=target, severity=("%g" % s), value=value,
                                  inject_s=d + i, preop=PREOP.get(kind, ""), preop_s=d + rng.randint(0, i - 5) if kind in PREOP else "",
                                  max_s=d + i + 300, ic_udp=2 if g == "C" else "", start_d=d, note="v6 %s" % g))
    for tag, sw in (("pPORV", "KSWO115=1"), ("pTBN", "KSWO228=1")):
        d, u = rng.randint(60, 1200), rng.randint(60, 300)
        groups["D"].append(dict(name="NORMAL_%s%03d_r%02d_d%d" % (tag, u, REP, d), label="NORMAL", kind="NORMAL", method="NONE", inject_s=0,
                                preop=sw, preop_s=d + u, max_s=d + 480, start_d=d, note="v6 D"))
    groups["D"].insert(0, dict(name="NORMAL_long2400_r%02d_ic1" % REP, label="NORMAL", kind="NORMAL", method="NONE", inject_s=0, max_s=2400,
                               ic_udp=2, start_d=0, note="v6 D; 900초 이후를 3조각으로 나눔"))
    for g in "ABC":
        rng.shuffle(groups[g])
    # 중간에 멈춰도 쓸 수 있게 섞는다: A·B를 번갈아 → C → D
    order = [x for p in zip(groups["A"], groups["B"]) for x in p]
    half = len(order) // 2
    order = order[:half] + groups["C"][:3] + groups["D"][:1] + order[half:] + groups["C"][3:] + groups["D"][1:]
    path = os.path.join(AOP, "scenarios_plan_v6.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS, restval="", lineterminator="\n")
        w.writeheader()
        for n, r in enumerate(order, 1):
            w.writerow(dict(r, order=n, rep=1, seed=SEED))
    assert len({r["name"] for r in order}) == len(order)
    print("%d개, 약 %.1f시간 → %s" % (len(order), sum(int(r["max_s"]) + 45 for r in order) / 3600, path))


if __name__ == "__main__":
    main()
