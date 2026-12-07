#!/usr/bin/env python3
"""남은 v5 데이터(v5b) 생산 계획 만들기 → plan/scenarios_plan_v5b.csv (형식은 plan/scenarios_plan_v5.csv와 같음)

목적: 모델이 "기록이 늦게 시작한 상태"에서 약한 고장을 놓치는 문제를 보완한다.
- 정상 운전의 가압기 히터 주기(약 950초: startA 후 약 165초에 켜지기 시작, 360초 최대, 600초에 꺼짐, 1060초에 다시 켜짐 …)의
  여러 위상에서 고장을 주입한다. 지금까지는 startA 직후(켜지기 시작), d300(내려가는 중), d900(켜지기 시작), d1350(내려가는 중)뿐이다.
- 새 기록 시작 늦춤(d): 500(꺼진 직후, 충전 유량 오르는 중), 700(꺼진 상태, 충전 유량 최고), 1150(히터 최대 근처),
  1600(꺼진 상태, ZINST4가 더 내려감), 2000(다시 켜지기 시작, 가장 늦은 상태)
- 각 d마다 5종 약한 고장 1개씩. d1150·d1600에는 AXBD·LTDN·LTHX를 강도만 바꿔 하나씩 더.
- startA 직후 약한 AXBD(노이즈에서 놓치고, 노이즈 정상을 AXBD로 오판하는 문제)를 강도 2~5로 2번씩.
- 주입 시각 i(기록 시작 후 초)는 60~180 무작위 정수. 실제 주입 = d + i (모의 초), max_s = 주입 + 300.
- POSRV·TCS는 주입 5초 전에 수동 전환(KSWO115=1 / KSWO228=1). TCS 값 = 0.87 × (1 − s/100).
사용: python add/scripts/make_plan_v5b.py   (같은 seed면 같은 계획)
"""
import csv
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "plan", "scenarios_plan_v5b.csv")   # 저장소 plan/
SEED = 20261206
COLS = ["order", "name", "label", "kind", "method", "target", "severity", "value", "inject_s", "preop", "preop_s",
        "rep", "max_s", "seed", "note"]
LABEL = {"AXBD": "AXBD[LK]", "LTDN": "LTDN[LK]", "LTHX": "LTHX[LK]", "POSRV": "POSRV[VO]", "TCS": "TCS[VC]"}
MALF = {"AXBD": "38", "LTDN": "36", "LTHX": "37"}
USED = set()
PHASE = {500: "히터 꺼진 직후·충전 유량 오르는 중", 700: "히터 꺼짐·충전 유량 최고", 1150: "히터 최대 근처",
         1600: "히터 꺼짐·ZINST4 더 낮음", 2000: "히터 다시 켜지기 시작·가장 늦은 상태", 0: "startA 직후"}


def sev_tag(kind, s):
    return f"s{s:g}" if kind == "POSRV" else f"s{int(s):03d}"


def row(rng, kind, s, d, note):
    # 같은 종류·강도·늦춤이면 주입 시각이 달라야 한다 (CNS는 같은 조건이면 같은 결과)
    while True:
        i = rng.randint(60, 180)
        key = (kind, s, d, i)
        if key not in USED:
            break
    USED.add(key)
    inj = d + i
    name = f"{kind}_{sev_tag(kind, s)}_i{i:03d}_r05" + (f"_d{d}" if d else "")   # r05 = v5b (기존 r01~r03과 겹치지 않게)
    r = dict(name=name, label=LABEL[kind], kind=kind, severity=s, inject_s=inj, rep=1, max_s=inj + 300, seed=SEED,
             note=f"v5b; {PHASE[d]}" + (f"; 앞 {d}초는 우리가 잘라냄" if d else "") + (f"; {note}" if note else ""))
    if kind in MALF:
        r.update(method="MALF", target=MALF[kind], value=s, preop="", preop_s="")
    elif kind == "POSRV":
        r.update(method="SET", target="BPORV", value=s, preop="KSWO115=1", preop_s=inj - 5)
    else:
        r.update(method="SET", target="BHTV", value=round(0.87 * (1 - s / 100), 4), preop="KSWO228=1", preop_s=inj - 5,
                 note=r["note"] + "; BHTV=0.87*(1-s/100)")
    return r


def main():
    rng = random.Random(SEED)
    weak = {"AXBD": [3, 4, 5], "LTDN": [2, 3, 4], "LTHX": [2, 3, 4], "POSRV": [0.01, 0.015, 0.02], "TCS": [2, 3, 4]}
    rows = []
    for k, d in enumerate([500, 700, 1150, 1600, 2000]):         # 위상마다 5종 1개씩, 강도는 약한 3단계를 돌아가며
        for kind in ["AXBD", "LTDN", "LTHX", "POSRV", "TCS"]:
            rows.append(row(rng, kind, weak[kind][(k + len(kind)) % 3], d, "P1 위상"))
    for d in [1150, 1600]:                                      # 같은 위상, 다른 강도
        for kind in ["AXBD", "LTDN", "LTHX"]:
            rows.append(row(rng, kind, rng.choice([5, 6, 8]), d, "P2 같은 위상 다른 강도"))
    for s in [2, 3, 4, 5]:                                      # startA 직후 약한 AXBD × 2
        for _ in range(2):
            rows.append(row(rng, "AXBD", s, 0, "P3 노이즈 속 약한 AXBD"))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        for k, r in enumerate(rows, 1):
            w.writerow(dict(r, order=k))
    tot = sum(r["max_s"] + 60 for r in rows) / 3600            # 시나리오마다 startA·stopA 여유 약 1분
    print(f"{OUT}: {len(rows)}개, 예상 {tot:.1f}시간")


if __name__ == "__main__":
    main()
