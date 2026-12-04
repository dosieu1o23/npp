#!/usr/bin/env python3
"""두 정상 운전 로그 비교 (테스트 2 vs 2b). 각 로그의 마지막 IC 구간(KCNTOMS 가 줄어든 뒤)을 쓴다.

1) KCNTOMS 가 같은 행끼리 984개 변수 전부 비교 → 결정론적으로 같은 궤적인지
2) 13개 주요 변수: 드리프트 크기(A 구간 max-min) 대비 최대 차이 비율
3) 13개 변수 겹쳐 그리기 → PNG

사용: python3 compare_normal_runs.py A.log B.log out.png [labelA] [labelB]
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_paramlog import parse
from analyze_test2 import PLOT, to_f

SAME_RATIO = 0.05   # 최대 차이 < 드리프트 범위의 5% 이면 "같음"
SKIP_S = 5.0        # IC 직후 급변 구간: 0.2초 위상차만으로 큰 차이가 생기므로 판정에서 제외
QUANT = 0.011       # PARAMLOG 실수 기록 해상도(소수 둘째 자리) + 여유. 이 이하 차이는 같음으로 본다


def last_segment(path):
    names, rows = parse(path)
    good = [r for r in rows if len(r) == len(names) + 1]
    c = {n: i + 1 for i, n in enumerate(names)}
    kc = [int(r[c["KCNTOMS"]]) for r in good]
    start = 0
    for k in range(1, len(kc)):
        if kc[k] < kc[k - 1]:
            start = k
    return names, c, good[start:]


def main(pa, pb, outp, la="A", lb="B"):
    na, ca, A = last_segment(pa)
    nb, cb, B = last_segment(pb)
    assert na == nb, "변수 목록이 다름"
    names, c = na, ca
    kA = [int(r[c["KCNTOMS"]]) for r in A]
    kB = [int(r[c["KCNTOMS"]]) for r in B]
    # 두 로그는 기록 시점(위상)이 0.2초 단위로 어긋날 수 있다 → B 를 A 의 KCNTOMS 로 선형 보간
    lo, hi = max(kA[0], kB[0]), min(kA[-1], kB[-1])
    idx = [j for j, k in enumerate(kA) if lo <= k <= hi and (k - lo) / 5 >= SKIP_S]
    print(f"{la}: {len(A)}행 KCNTOMS {kA[0]}~{kA[-1]} | {lb}: {len(B)}행 KCNTOMS {kB[0]}~{kB[-1]} | 비교 {len(idx)}행 (B 를 A 시각에 보간, 처음 {SKIP_S:.0f}초 제외, 차이 ≤ {QUANT} 무시)")

    def interp(i):
        yb = [to_f(r[i]) for r in B]
        out, m = [], 0
        for j in idx:
            k = kA[j]
            while m + 1 < len(kB) and kB[m + 1] < k:
                m += 1
            k0, k1 = kB[m], kB[min(m + 1, len(kB) - 1)]
            y0, y1 = yb[m], yb[min(m + 1, len(kB) - 1)]
            out.append(y0 if k1 == k0 else y0 + (y1 - y0) * (k - k0) / (k1 - k0))
        return out

    def stats(n):
        i = c[n]
        ya = [to_f(A[j][i]) for j in idx]
        yb = interp(i)
        rng = max(ya) - min(ya)
        d = [abs(x - y) for x, y in zip(ya, yb)]
        md = max(d)
        if md <= QUANT:
            return rng, md, 0.0
        ratio = md / rng if rng > 0 else float("inf")
        return rng, md, ratio

    # 1) 전 변수: 최대차 / A 범위
    res = {n: stats(n) for n in names}
    moving = [n for n in names if res[n][0] > 0]
    bad = sorted([n for n in names if res[n][2] >= SAME_RATIO], key=lambda n: -res[n][2])
    print(f"\n[전 변수] {la} 에서 변한 변수 {len(moving)}개 / 차이 비율 ≥ {SAME_RATIO:.0%} 인 변수 {len(bad)}개")
    for n in bad[:30]:
        rng, md, ratio = res[n]
        print(f"  {n:10s} 범위 {rng:11.4g}  최대차 {md:11.4g}  비율 {ratio:8.2%}")

    # 2) 주요 변수 판정
    print(f"\n[주요 13개] 최대차 / {la} 드리프트 범위 (기준 {SAME_RATIO:.0%})")
    verdicts = []
    for n, _, _ in PLOT:
        rng, md, ratio = res[n]
        same = ratio < SAME_RATIO
        verdicts.append(same)
        print(f"  {n:8s} 범위 {rng:12.4g}  최대차 {md:12.4g}  비율 {ratio:7.2%}  {'같음' if same else '다름'}")
    print(f"\n판정: {'같음 → 스냅샷 자체의 드리프트' if all(verdicts) else '다름 → IC 로드가 상태를 완전히 초기화하지 않음(또는 비결정성)'}")

    # 3) 그래프
    k0 = lo
    fig, axes = plt.subplots(len(PLOT), 1, figsize=(11, 2.0 * len(PLOT)), sharex=True)
    for ax, (n, label, ref) in zip(axes, PLOT):
        i = c[n]
        ax.plot([(int(r[c["KCNTOMS"]]) - k0) / 5 for r in A], [to_f(r[i]) for r in A], lw=2.2, alpha=0.55, label=la)
        ax.plot([(int(r[c["KCNTOMS"]]) - k0) / 5 for r in B], [to_f(r[i]) for r in B], lw=1.0, ls="--", color="black", label=lb)
        ax.set_ylabel(n, fontsize=8); ax.set_title(label, fontsize=9, loc="left")
        ax.grid(alpha=0.3); ax.legend(fontsize=7, loc="upper right"); ax.tick_params(labelsize=7)
    axes[-1].set_xlabel(f"Sim time (s) = (KCNTOMS - {k0})/5")
    fig.suptitle(f"Normal run after IC 2: {la} vs {lb}", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    fig.savefig(outp, dpi=110)
    print(f"그래프 저장: {outp}")


if __name__ == "__main__":
    main(*sys.argv[1:])
