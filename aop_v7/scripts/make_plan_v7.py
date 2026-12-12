#!/usr/bin/env python3
"""v7 계획: val·v6에서 드러난 약점을 채우는 학습 데이터 + 어려운 val + 봉인 시험. → scenarios_plan_v7.csv  (근거와 쓰는 법: memo.md 계획 11)

seed 20261213으로 고정이라 다시 돌려도 같은 계획이 나온다. 이름 끝 r08 = v7.

묶음
- A. 학습, ic1에서 늦게(약 500~1400초) 넣은 고장 15개: AXBD·LTHX·TCS × 4, LTDN × 3. 충전 유량 한 주기(약 920초)를 6곳으로 나눠 고르게 둔다.
     ic1 정상만 학습하면 "ic1의 늦은 상태 = 정상"으로 외워 고장을 놓친다(E7 → E8). 그래서 정상(v6의 ic1 기록)과 고장을 짝으로 넣는다
- B. 학습, startA에서 늦게 넣은 고장 8개: 충전 유량이 낮은 때의 약한 AXBD 4, LTHX가 비어 있는 178~568초 2, LTDN이 잘 안 보이는 조건 2
- C. 학습, ic1 시작 직후(60~180초) 고장 6개: LTDN이 잘 안 보이는 조건 3, 약한 LTHX 2, 약한 AXBD 1
- V. 어려운 val 12개: 학습과 같은 약점을 겨누되 강도·시각이 다른 조건. 모델을 고를 때 쓰고 학습을 멈출 때는 쓰지 않는다(기존 val이 쉬워 모델 차이를 못 가림)
- T. 봉인 시험 8개: 학습·선택에 쓰지 않고 마지막에 한 번만 채점. ic1 늦은 고장 5종, startA 늦은 고장 2, ic1 늦은 정상 + 터빈 수동 1

LTDN이 잘 안 보이는 조건: LTDN은 재생열교환기 출구 온도(ZINST44)를 강도로 정해지는 값(강도 1: 138.5도, 5: 135, 10: 130, 18: 123)으로 바꾼다.
원래 온도가 그 값과 비슷하면 거의 변하지 않는다. 그래서 강도를 그때의 온도에 맞춰 골랐다.
"""
import csv
import glob
import os
import random
import re

HERE = os.path.dirname(os.path.abspath(__file__))
AOP = os.path.dirname(HERE)
REPO = os.path.dirname(AOP)
SEED, REP, GAP = 20261213, 8, 10        # GAP: 같은 종류·강도·시작 상태의 기존 run과 주입 시각이 이보다 가까우면 다시 뽑는다(초)
KINDS = {"AXBD": ("AXBD[LK]", "MALF", "38"), "LTDN": ("LTDN[LK]", "MALF", "36"), "LTHX": ("LTHX[LK]", "MALF", "37"),
         "POSRV": ("POSRV[VO]", "SET", "BPORV"), "TCS": ("TCS[VC]", "SET", "BHTV")}
SEP, SEP_EARLY = 30, 10                 # 쓰임(train·val·시험)이 다르면 강도가 2배 안인 run과도 주입 시각을 이만큼 띄운다(초). EARLY는 시작 직후(60~180초)에 넣는 것
ROLE = {"A": "train", "B": "train", "C": "train", "V": "val", "T": "sealed"}
PREOP = {"POSRV": "KSWO115=1", "TCS": "KSWO228=1"}
COLS = ["order", "name", "label", "kind", "method", "target", "severity", "value", "inject_s", "preop", "preop_s",
        "rep", "max_s", "seed", "ic_udp", "start_d", "note"]
OVERHEAD_S = 45                         # 시나리오마다 startA·stopA에 드는 시간(v6 실측)

# (종류, 강도, 주입 시각 범위: 시뮬레이터 시작 후 초)
A = [("AXBD", 8, 540, 580), ("AXBD", 5, 740, 780), ("AXBD", 4, 1040, 1080), ("AXBD", 10, 1350, 1390),
     ("LTDN", 5, 745, 765), ("LTDN", 18, 885, 915), ("LTDN", 10, 1045, 1065),
     ("LTHX", 4, 580, 620), ("LTHX", 6, 870, 910), ("LTHX", 10, 1060, 1100), ("LTHX", 3, 1220, 1260),
     ("TCS", 4, 760, 800), ("TCS", 2, 910, 950), ("TCS", 3, 1180, 1220), ("TCS", 2, 1380, 1420)]
B = [("AXBD", 3, 990, 1020), ("AXBD", 2, 1035, 1065), ("AXBD", 4, 1100, 1140), ("AXBD", 3, 1180, 1220),
     ("LTHX", 2, 320, 350), ("LTHX", 3, 460, 490),
     ("LTDN", 4, 580, 600), ("LTDN", 2, 880, 900)]
C = [("LTDN", 13, 80, 90), ("LTDN", 11, 105, 120), ("LTDN", 5, 145, 155), ("LTHX", 1, 125, 140), ("LTHX", 2, 145, 160), ("AXBD", 3, 145, 160)]
V_IC1 = [("AXBD", 6, 650, 690), ("LTDN", 8, 1065, 1080), ("LTHX", 5, 730, 780), ("LTHX", 8, 1300, 1340), ("TCS", 3, 840, 880), ("TCS", 2, 1060, 1100)]   # 늦은 주입
V_IC1_EARLY = [("LTDN", 8, 132, 142), ("AXBD", 2, 110, 140)]                                          # 시작 직후
V_STARTA = [("AXBD", 2, 450, 490), ("AXBD", 3, 1080, 1110), ("LTDN", 10, 690, 720), ("LTHX", 2, 640, 700)]   # 늦은 주입


def used():
    """기존 run 목록 [(종류, 강도, ic1 여부, 시뮬레이터 시작 후 주입 초 d + i, 쓰임)]. v6는 어려운 val로 친다."""
    sp = {r["file"]: r["split"].replace("_ic1", "") for r in csv.DictReader(open(os.path.join(REPO, "data", "split_all.csv"), encoding="utf-8-sig"))}
    out = []
    for f in glob.glob(os.path.join(REPO, "data", "metadata_v[1-6].csv")) + glob.glob(os.path.join(REPO, "add", "data", "aop_v5", "metadata_*.csv")):
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            m = re.match(r"([A-Z]+)_s([\d.]+)_i(\d+)_", r["file"])
            if m:
                d = re.search(r"_d(\d+)$", r["file"])
                role = "val" if os.path.basename(f) == "metadata_v6.csv" else sp.get(r["file"], "?")
                out.append((m[1], float(m[2]), "_ic1" in r["file"], int(m[3]) + (int(d[1]) if d else 0), role))
    return out


def fault(rng, old, g, kind, s, lo, hi, ic1, late=True):
    role, sep, s_ = ROLE[g], SEP if late else SEP_EARLY, float(s)
    near = [(t, GAP if x == s_ else 0, sep if r != role else 0) for k, x, c, t, r in old if k == kind and c == ic1 and max(x, s_) <= 2 * min(x, s_)]
    for _ in range(10000):
        t = rng.randint(lo, hi)
        if all(abs(t - x) > same and abs(t - x) >= cross for x, same, cross in near):
            break
    else:
        raise SystemExit("빈 주입 시각이 없음: %s" % ((g, kind, s, lo, hi, ic1),))
    old.append((kind, s_, ic1, t, role))
    i = rng.randint(60, 180) if late else t           # 기록 시작 후 주입 초. 앞 d초는 후처리에서 잘라낸다
    d = t - i
    label, method, target = KINDS[kind]
    name = "%s_%s_i%03d_r%02d%s%s" % (kind, "s%g" % s if kind == "POSRV" else "s%03d" % s, i, REP, "_ic1" if ic1 else "", "_d%d" % d if d else "")
    return dict(name=name, label=label, kind=kind, method=method, target=target, severity="%g" % s,
                value="%g" % s if kind != "TCS" else "%.4f" % (0.87 * (1 - s / 100)), inject_s=t, preop=PREOP.get(kind, ""),
                preop_s=d + rng.randint(0, i - 5) if kind in PREOP else "", max_s=t + 300, ic_udp=2 if ic1 else "", start_d=d, note="v7 %s" % g)


def test_set(old):
    """봉인 시험. 학습 묶음과 다른 난수로, 강도는 강의 범위의 로그 눈금 5칸을 종류마다 하나씩(v6와 같은 방식)."""
    rng = random.Random(SEED + 1)
    sev = lambda kind, k: (lambda u: float("%.2g" % (u / 100)) if kind == "POSRV" else max(1, min(100, int(round(u)))))(10 ** (2 * rng.uniform(k / 5, (k + 1) / 5)))
    bins, ts = rng.sample(range(5), 5), rng.sample(range(5), 5)
    out = [fault(rng, old, "T", kind, sev(kind, b), 450 + 190 * w, 450 + 190 * (w + 1) - 1, True) for kind, b, w in zip(KINDS, bins, ts)]
    for kind, w in zip(rng.sample(("AXBD", "LTDN", "LTHX"), 2), rng.sample(range(2), 2)):   # startA 늦은 고장: 강도 2~10, 300~1300초
        out.append(fault(rng, old, "T", kind, rng.randint(2, 10), 300 + 500 * w, 300 + 500 * (w + 1) - 1, False))
    d, u = rng.randint(1860, 1900), rng.randint(60, 300)                            # 학습에 안 쓰는 세 번째 주기의 최저점(약 2304초)을 지나는 정상
    out.append(dict(name="NORMAL_pTBN%03d_r%02d_ic1_d%d" % (u, REP, d), label="NORMAL", kind="NORMAL", method="NONE", inject_s=0, preop=PREOP["TCS"],
                    preop_s=d + u, max_s=d + 480, ic_udp=2, start_d=d, note="v7 T"))
    rng.shuffle(out)
    return out


def main():
    old = used()
    rng = random.Random(SEED)
    a = [fault(rng, old, "A", *x, True) for x in A]
    b = [fault(rng, old, "B", *x, False) for x in B]
    c = [fault(rng, old, "C", *x, True, False) for x in C]
    rv = random.Random(SEED + 2)
    v = [fault(rv, old, "V", *x, True) for x in V_IC1] + [fault(rv, old, "V", *x, True, False) for x in V_IC1_EARLY] + [fault(rv, old, "V", *x, False) for x in V_STARTA]
    rv.shuffle(v)
    t = test_set(old)
    # 중간에 멈춰도 쓸 수 있는 순서: A를 종류별로 한 바퀴씩 돌리고 사이에 V·C·T를 섞는다. 마지막이 B
    turn = [[], [], [], []]
    for kind in ("AXBD", "LTDN", "LTHX", "TCS"):
        rows = [r for r in a if r["kind"] == kind]
        for k, r in enumerate([rows[1], rows[0]] + rows[2:]):    # 목록의 둘째(충전 유량이 올라가는 때, 가장 많이 놓침)를 먼저
            turn[k].append(r)
    order = turn[0] + v[:6] + c + turn[1] + t[:4] + v[6:] + turn[2] + t[4:] + turn[3] + b
    assert len({r["name"] for r in order}) == len(order) == len(a + b + c + v + t)
    path = os.path.join(AOP, "scenarios_plan_v7.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS, restval="", lineterminator="\n")
        w.writeheader()
        for n, r in enumerate(order, 1):
            w.writerow(dict(r, order=n, rep=1, seed=SEED))
    h = lambda rs: sum(int(r["max_s"]) + OVERHEAD_S for r in rs) / 3600
    for k, rs in (("A", a), ("B", b), ("C", c), ("V", v), ("T", t)):
        print("%s %2d개 %4.1f시간" % (k, len(rs), h(rs)))
    print("합계 %d개 %.1f시간 → %s" % (len(order), h(order), os.path.relpath(path, REPO)))


if __name__ == "__main__":
    main()
