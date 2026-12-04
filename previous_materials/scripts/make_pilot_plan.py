#!/usr/bin/env python3
"""파일럿 scenarios_plan.csv 생성 (CLAUDE.md 5-3).

주입 시각: 60~180초를 시나리오 수(N)만큼 같은 폭의 구간으로 나누고, 구간마다 정수 1개를 무작위로 뽑은 뒤
섞어서 시나리오에 배정한다(층화 + 섞기). 시드는 csv 의 seed 열과 이 스크립트 출력에 남긴다.

사용: python3 scripts/make_pilot_plan.py [--seed 20261127] [--out scenarios_plan.csv]
"""
import argparse
import csv
import math
import os
import random

AOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INJ_LO, INJ_HI = 60, 180
POST_S = 300  # 주입 후 기록 길이

# (kind, label, method, target, preop, [severity...])
MALF = [("AXBD", "AXBD[LK]", 38), ("LTDN", "LTDN[LK]", 36), ("LTHX", "LTHX[LK]", 37)]
MALF_SEV = [3, 10, 20, 50, 100]
POSRV_SEV = [0.02, 0.05, 0.1, 0.3, 1.0]
TCS_SEV = [1, 3, 10, 30, 90]           # s = 닫힌 정도(%), BHTV = 0.87*(1-s/100)
EXTRA = [("AXBD", 10), ("AXBD", 20)]   # 반복(r02): #38 은 주입 시각이 늦을수록 누설량이 작아서 시각 의존성 확인용


def sev_tag(kind, s):
    return f"s{s:g}" if kind == "POSRV" else f"s{int(s):03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261127)
    ap.add_argument("--out", default=os.path.join(AOP, "scenarios_plan.csv"))
    a = ap.parse_args()

    base = []
    for kind, label, num in MALF:
        for s in MALF_SEV:
            base.append(dict(kind=kind, label=label, method="MALF", target=str(num), severity=s, value=s, preop=""))
    for s in POSRV_SEV:
        base.append(dict(kind="POSRV", label="POSRV[VO]", method="SET", target="BPORV", severity=s, value=s,
                         preop="KSWO115=1"))
    for s in TCS_SEV:
        base.append(dict(kind="TCS", label="TCS[VC]", method="SET", target="BHTV", severity=s,
                         value=round(0.87 * (1 - s / 100), 4), preop="KSWO228=1"))
    rows = [dict(r, rep=1) for r in base]
    for kind, s in EXTRA:
        r = next(x for x in base if x["kind"] == kind and x["severity"] == s)
        rows.append(dict(r, rep=2))

    n = len(rows)
    rng = random.Random(a.seed)
    w = (INJ_HI - INJ_LO + 1) / n
    times = []
    for k in range(n):
        lo = INJ_LO + math.ceil(k * w)
        hi = INJ_LO + math.ceil((k + 1) * w) - 1
        times.append(rng.randint(lo, max(lo, min(hi, INJ_HI))))
    rng.shuffle(times)
    # 반복(r02)은 같은 강도 r01 과 주입 시각이 MIN_GAP 이상 떨어지게 한다(다른 시나리오와 시각을 맞바꿈)
    MIN_GAP = 60
    first = {(r["kind"], r["severity"]): i for i, r in enumerate(rows) if r["rep"] == 1}
    for i, r in enumerate(rows):
        if r["rep"] != 2:
            continue
        j0 = first[(r["kind"], r["severity"])]
        if abs(times[i] - times[j0]) >= MIN_GAP:
            continue
        for j in range(n):
            if j in (i, j0) or rows[j]["rep"] == 2:
                continue
            if abs(times[j] - times[j0]) >= MIN_GAP:
                times[i], times[j] = times[j], times[i]
                break
    order = list(range(n))
    rng.shuffle(order)  # 실행 순서도 섞는다(AOP 가 몰리지 않게)

    cols = ["order", "name", "label", "kind", "method", "target", "severity", "value", "inject_s", "preop",
            "rep", "max_s", "seed", "note"]
    out = []
    for i, r in enumerate(rows):
        t = times[i]
        name = f"{r['kind']}_{sev_tag(r['kind'], r['severity'])}_i{t:03d}_r{r['rep']:02d}"
        note = "BHTV=0.87*(1-s/100)" if r["kind"] == "TCS" else ""
        if r["rep"] == 2:
            note = "repeat: inject-time dependence (#38 leak ∝ WCHGNO)"
        out.append(dict(order=order[i] + 1, name=name, label=r["label"], kind=r["kind"], method=r["method"],
                        target=r["target"], severity=r["severity"], value=r["value"], inject_s=t,
                        preop=r["preop"], rep=r["rep"], max_s=t + POST_S, seed=a.seed, note=note))
    out.sort(key=lambda x: x["order"])
    with open(a.out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        wr.writeheader()
        wr.writerows(out)
    tot = sum(x["max_s"] + 25 for x in out)
    print(f"{n}개, seed={a.seed}, 주입 시각 {min(times)}~{max(times)}s, 예상 {tot/3600:.1f}시간(트립 없을 때) → {a.out}")


if __name__ == "__main__":
    main()
