#!/usr/bin/env python3
"""테스트 2 분석: 열 검사, KCNTOMS 구간 분리(IC 재로드), 간격 검사, 드리프트 요약, 시간축 그래프.

사용: python3 analyze_test2.py raw/TEST_normal_ic3-ic2_480s_r01.log logs/
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_paramlog import parse

# (변수, 설명, 같은 축에 겹칠 참고 변수)
PLOT = [
    ("QPROREL", "Relative prompt power", None),
    ("ZINST1", "PR percent power (%)", None),
    ("PPRZ", "PRZ pressure", None),
    ("ZINST63", "PRZ level (%)", None),
    ("ZPRZ", "PRZ water level", "ZPRZSP"),
    ("WCHGNO", "Normal charging flow (kg/s)", None),
    ("WLETDNO", "Normal letdown flow", None),
    ("ZVCT", "VCT level", None),
    ("UNRHXUT", "NRHX (letdown HX) outlet temp", None),
    ("URHXUT", "RHX outlet temp", None),
    ("UAVLEGM", "Avg coolant temp (mean)", "UAVLEGS"),
    ("QNET", "Turbine/generator load (W)", None),
    ("BHTV", "HP turbine CV position", None),
]


def to_f(x):
    try:
        return float(x)
    except ValueError:
        return float("nan")


def main(logp, outdir):
    names, rows = parse(logp)
    vl = [ln.strip() for ln in open(os.path.join(os.path.dirname(__file__), "..", "lists", "log_vars_v1.dat")) if ln.strip()]
    print(f"목록 {len(vl)}개, 로그 헤더 {len(names)}개, 일치={names == vl}")
    if names != vl:
        miss = [n for n in vl if n not in names]
        print("  로그에서 빠진 이름:", miss[:20])
    bad = [k for k, r in enumerate(rows) if len(r) != len(names) + 1]
    print(f"행 {len(rows)}개, 길이 오류 행 {len(bad)}개")
    col = {n: i + 1 for i, n in enumerate(names)}
    good = [r for r in rows if len(r) == len(names) + 1]
    kc = [int(r[col["KCNTOMS"]]) for r in good]

    # KCNTOMS 가 줄어드는 곳 = IC 재로드 → 구간 분리
    segs, start = [], 0
    for k in range(1, len(kc)):
        if kc[k] < kc[k - 1]:
            segs.append((start, k)); start = k
    segs.append((start, len(kc)))
    for si, (a, b) in enumerate(segs):
        d = [kc[k] - kc[k - 1] for k in range(a + 1, b)]
        from collections import Counter
        q = lambda n: (to_f(good[a][col[n]]), to_f(good[b - 1][col[n]]))
        print(f"\n구간 {si}: 행 {a}~{b-1} ({b-a}행), KCNTOMS {kc[a]}→{kc[b-1]}, 간격 분포 {dict(Counter(d))}")
        for n in ["QPROREL", "ZINST1", "PPRZ", "KRXTRIP", "KFZRUN"]:
            print(f"   {n:8s} 처음 {q(n)[0]:.2f}  끝 {q(n)[1]:.2f}")

    # 마지막 구간(ic 2, 480초)을 분석·그래프
    a, b = segs[-1]
    seg = good[a:b]
    t = [(int(r[col["KCNTOMS"]]) - kc[a]) / 5 for r in seg]
    print(f"\n[ic 2 구간 드리프트] 0~60초 평균 / 60~180초 / 360초~끝 평균, 끝 120초 범위(max-min)")
    def mean(xs): return sum(xs) / len(xs) if xs else float("nan")
    for n, _, ref in PLOT:
        if n not in col:
            print(f"  {n}: 로그에 없음"); continue
        y = [to_f(r[col[n]]) for r in seg]
        w = lambda lo, hi: [v for tt, v in zip(t, y) if lo <= tt < hi]
        tail = w(t[-1] - 120, 1e9)
        print(f"  {n:8s} {mean(w(0,60)):12.3f} {mean(w(60,180)):12.3f} {mean(w(360,1e9)):12.3f}   범위 {max(tail)-min(tail):.3f}")

    fig, axes = plt.subplots(len(PLOT), 1, figsize=(11, 2.0 * len(PLOT)), sharex=True)
    for ax, (n, label, ref) in zip(axes, PLOT):
        if n in col:
            ax.plot(t, [to_f(r[col[n]]) for r in seg], lw=1.2, label=n)
        if ref and ref in col:
            ax.plot(t, [to_f(r[col[ref]]) for r in seg], lw=1, ls="--", color="gray", label=ref)
        ax.set_ylabel(n, fontsize=8)
        ax.set_title(label, fontsize=9, loc="left")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7, loc="upper right")
        ax.tick_params(labelsize=7)
    axes[-1].set_xlabel("Sim time since Run (s) = (KCNTOMS - KCNTOMS0)/5")
    fig.suptitle(f"Test 2: normal operation after IC 2 (snapshot1, 100%) - {os.path.basename(logp)}", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    os.makedirs(outdir, exist_ok=True)
    outp = os.path.join(outdir, "test2_normal_ic2_480s_timeseries.png")
    fig.savefig(outp, dpi=110)
    print(f"\n그래프 저장: {outp}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
