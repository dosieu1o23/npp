#!/usr/bin/env python3
"""본 생산 scenarios_plan_main.csv 생성 (CLAUDE.md 5-3 2차, 강도는 사용자 지정 2026-11-28).

주입 시각: AOP마다 60~180초를 그 AOP 시나리오 수만큼 같은 폭 구간으로 나누고, 구간마다 정수 1개를 뽑아
섞어서 배정한다(AOP별 층화 + 섞기). 반복은 같은 AOP·강도의 기존 실행(파일럿 포함)과 주입 시각이
MIN_GAP 이상 떨어지게 같은 AOP 안에서 시각을 맞바꾼다. 실행 순서는 전체를 섞는다.
반복번호는 기존 실행(파일럿 계획)의 다음 번호(AXBD 10·20 은 파일럿에 r01·r02 가 있어 r03).
사전 조작은 파일럿과 같다(POSRV KSWO115=1, TCS KSWO228=1, Malfunction 없음). NORMAL 없음.

사용: python3 scripts/make_main_plan.py [--seed 20261128] [--out scenarios_plan_main.csv]
"""
import argparse
import csv
import math
import os
import random

AOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INJ_LO, INJ_HI = 60, 180
POST_S = 300
MIN_GAP = 20  # AXBD 10·20 은 기존 실행이 2개라 30이면 자리가 거의 없음

SPEC = {  # kind: (새 강도, 반복 강도)
    "AXBD": ([1, 2, 4, 5, 6, 7, 8, 12, 15, 30, 70], [3, 10, 20]),
    "LTDN": ([1, 2, 4, 6, 8, 15, 30, 40, 70, 85], [3, 10, 20]),
    "LTHX": ([1, 2, 4, 6, 8, 15, 30, 40, 70, 85], [3, 10, 20]),
    "POSRV": ([0.005, 0.01, 0.015, 0.03, 0.04, 0.07, 0.15, 0.2, 0.5], [0.02, 0.05]),
    "TCS": ([2, 4, 5, 7, 15, 20, 40, 60, 75], [1, 3]),
}
MALF = {"AXBD": ("AXBD[LK]", 38), "LTDN": ("LTDN[LK]", 36), "LTHX": ("LTHX[LK]", 37)}


def sev_tag(kind, s):
    return f"s{s:g}" if kind == "POSRV" else f"s{int(s):03d}"


def make(kind, s):
    if kind in MALF:
        label, num = MALF[kind]
        return dict(kind=kind, label=label, method="MALF", target=str(num), severity=s, value=s, preop="")
    if kind == "POSRV":
        return dict(kind=kind, label="POSRV[VO]", method="SET", target="BPORV", severity=s, value=s, preop="KSWO115=1")
    return dict(kind=kind, label="TCS[VC]", method="SET", target="BHTV", severity=s,
                value=round(0.87 * (1 - s / 100), 4), preop="KSWO228=1")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261128)
    ap.add_argument("--out", default=os.path.join(AOP, "scenarios_plan_main.csv"))
    a = ap.parse_args()
    rng = random.Random(a.seed)

    prev = {}  # (kind, severity) -> [(rep, inject)]
    with open(os.path.join(AOP, "scenarios_plan.csv")) as f:
        for r in csv.DictReader(f):
            prev.setdefault((r["kind"], float(r["severity"])), []).append((int(r["rep"]), int(r["inject_s"])))

    out = []
    for kind, (new, rep) in SPEC.items():
        rows = [dict(make(kind, s), rep=1) for s in new]
        for s in rep:
            old = prev.get((kind, float(s)), [])
            assert old, f"반복 대상인데 기존 실행 없음: {kind} {s}"
            rows.append(dict(make(kind, s), rep=max(r for r, _ in old) + 1))
        n = len(rows)
        w = (INJ_HI - INJ_LO + 1) / n
        times = [rng.randint(INJ_LO + math.ceil(k * w), min(INJ_HI, INJ_LO + math.ceil((k + 1) * w) - 1)) for k in range(n)]
        rng.shuffle(times)

        def bad(i, t):
            return any(abs(t - t0) < MIN_GAP for _, t0 in prev.get((kind, float(rows[i]["severity"])), []))
        for i in range(n):
            if not bad(i, times[i]):
                continue
            for j in rng.sample(range(n), n):
                if j != i and not bad(i, times[j]) and not bad(j, times[i]):
                    times[i], times[j] = times[j], times[i]
                    break
            else:
                raise SystemExit(f"주입 시각 배정 실패: {kind} {rows[i]['severity']}")
        for r, t in zip(rows, times):
            out.append(dict(r, inject_s=t))

    order = list(range(len(out)))
    rng.shuffle(order)
    cols = ["order", "name", "label", "kind", "method", "target", "severity", "value", "inject_s", "preop",
            "rep", "max_s", "seed", "note"]
    final = []
    names = set()
    for k, r in zip(order, out):
        name = f"{r['kind']}_{sev_tag(r['kind'], r['severity'])}_i{r['inject_s']:03d}_r{r['rep']:02d}"
        assert name not in names and not os.path.exists(os.path.join(AOP, "raw", name + ".log")), name
        names.add(name)
        note = "BHTV=0.87*(1-s/100)" if r["kind"] == "TCS" else ""
        if r["rep"] > 1:
            note = (note + "; " if note else "") + "repeat (inject time differs from earlier runs)"
        final.append(dict(order=k + 1, name=name, label=r["label"], kind=r["kind"], method=r["method"],
                          target=r["target"], severity=r["severity"], value=r["value"], inject_s=r["inject_s"],
                          preop=r["preop"], rep=r["rep"], max_s=r["inject_s"] + POST_S, seed=a.seed, note=note))
    final.sort(key=lambda x: x["order"])
    with open(a.out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        wr.writeheader()
        wr.writerows(final)
    tot = sum(x["max_s"] + 25 for x in final)
    print(f"{len(final)}개, seed={a.seed}, 예상 최대 {tot / 3600:.1f}시간(트립 없을 때) → {a.out}")


if __name__ == "__main__":
    main()
