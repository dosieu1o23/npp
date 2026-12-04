#!/usr/bin/env python3
"""테스트 3 분석. 구간 순서: A1 A2 A3 A4 C B D E (KCNTOMS 감소로 분리).
기준선: 테스트 2b (raw/TEST_normal_fresh-ic2_480s_r01.log, 사전 조작 없는 정상).
시간축: t = KCNTOMS/5 (IC 2 로드 후 모의 초; snapshot1 의 KCNTOMS 는 0 근처).

사용: python3 analyze_test3.py raw/TEST_test3_r01.log
출력: logs/test3_*.png, logs/test3_C_vs_2b_changed_vars.tsv, 표준출력 요약
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from parse_paramlog import parse
from analyze_test2 import to_f
from compare_normal_runs import last_segment

AOP = os.path.join(HERE, "..")
LOGS = os.environ.get("OUT_DIR", os.path.join(AOP, "logs"))
BASE = os.path.join(AOP, "raw", "TEST_normal_fresh-ic2_480s_r01.log")
SEG_NAMES = ["A1", "A2", "A3", "A4", "C", "B", "D", "E"]
SKIP_S, QUANT, RATIO = 5.0, 0.011, 0.05


def split(path):
    names, rows = parse(path)
    good = [r for r in rows if len(r) == len(names) + 1]
    print(f"로그: {len(names)}개 변수, {len(rows)}행 (길이 오류 {len(rows) - len(good)}행)")
    c = {n: i + 1 for i, n in enumerate(names)}
    kc = [int(r[c["KCNTOMS"]]) for r in good]
    segs, s = [], 0
    for k in range(1, len(kc)):
        if kc[k] < kc[k - 1]:
            segs.append(good[s:k]); s = k
    segs.append(good[s:])
    return names, c, segs


def T(seg, c):
    return [int(r[c["KCNTOMS"]]) / 5 for r in seg]


def Y(seg, c, n):
    return [to_f(r[c[n]]) for r in seg]


def at(seg, c, n, t):
    """t 초 이후 첫 행의 값"""
    for r in seg:
        if int(r[c["KCNTOMS"]]) / 5 >= t:
            return r[c[n]]
    return seg[-1][c[n]]


def interp_to(tA, tB, yB):
    out, m = [], 0
    for t in tA:
        while m + 1 < len(tB) and tB[m + 1] < t:
            m += 1
        t0, t1 = tB[m], tB[min(m + 1, len(tB) - 1)]
        y0, y1 = yB[m], yB[min(m + 1, len(yB) - 1)]
        out.append(y0 if t1 == t0 else y0 + (y1 - y0) * (t - t0) / (t1 - t0))
    return out


def diff_vars(names, c, S, B, cb, t_lo=SKIP_S, t_hi=1e9):
    """S(시험) vs B(기준) : 기준 변동 범위 대비 최대차 ≥ RATIO 인 변수"""
    tS, tB = T(S, c), T(B, cb)
    lo, hi = max(tS[0], tB[0], t_lo), min(tS[-1], tB[-1], t_hi)
    idx = [j for j, t in enumerate(tS) if lo <= t <= hi]
    tt = [tS[j] for j in idx]
    out = []
    for n in names:
        ys = [to_f(S[j][c[n]]) for j in idx]
        yb_full = Y(B, cb, n)
        yb = interp_to(tt, tB, yb_full)
        rng = max(yb) - min(yb)
        d = [abs(a - b) for a, b in zip(ys, yb)]
        md = max(d) if d else 0
        if md <= QUANT:
            continue
        ratio = md / rng if rng > 0 else float("inf")
        if ratio >= RATIO:
            first = next(t for t, x in zip(tt, d) if x > QUANT)
            out.append((n, rng, md, ratio, first, ys[0], yb[0], ys[-1], yb[-1]))
    return out, len(idx)


def plot(series, title, outp, vlines=()):
    """series: [(var, [(label, t, y, style)...]), ...]"""
    fig, axes = plt.subplots(len(series), 1, figsize=(11, 1.9 * len(series)), sharex=True)
    for ax, (n, lines) in zip(axes, series):
        for label, t, y, style in lines:
            ax.plot(t, y, label=label, **style)
        for v in vlines:
            ax.axvline(v, color="red", lw=0.8, ls=":")
        ax.set_ylabel(n, fontsize=8); ax.grid(alpha=0.3)
        ax.legend(fontsize=7, loc="upper right"); ax.tick_params(labelsize=7)
    axes[-1].set_xlabel("Sim time since IC 2 (s) = KCNTOMS/5")
    fig.suptitle(title, fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    fig.savefig(outp, dpi=105); plt.close(fig)
    print(f"  그래프: {os.path.relpath(outp, AOP)}")


def main(path):
    names, c, segs = split(path)
    print(f"구간 {len(segs)}개: " + ", ".join(f"{len(s)}행" for s in segs))
    if len(segs) != len(SEG_NAMES):
        print(f"⚠️ 구간 수가 예상({len(SEG_NAMES)})과 다름. 아래 이름 매칭을 확인할 것")
    S = dict(zip(SEG_NAMES, segs))
    bn, cb, BASE_SEG = last_segment(BASE)
    assert bn == names
    base_style = {"lw": 2.0, "alpha": 0.5, "color": "gray"}
    test_style = {"lw": 1.1, "color": "C0"}

    # --- 구간 첫 행: IC 가 스위치를 0 으로 되돌리는지 ---
    print("\n[구간 첫 행] KSWO115 KPORVM KLDM BPORV BHTV KLAMPO110 KLAMPO250")
    for nm, seg in S.items():
        r = seg[0]
        print(f"  {nm:3s} K={r[c['KCNTOMS']]:>5s} " + " ".join(f"{r[c[v]]:>6s}" for v in
              ["KSWO115", "KPORVM", "KLDM", "BPORV", "BHTV", "KLAMPO110", "KLAMPO250"]))

    # --- a: A1~A4 ---
    av = ["KSWO115", "KPORVM", "KLDM", "BHV6", "BPORV", "BHTV", "PPRZ", "QNET", "KLAMPO110", "KLAMPO250"]
    ts = [0, 5, 9, 11, 12, 15, 20, 30, 45, 60, 69]
    for nm in ["A1", "A2", "A3", "A4"]:
        if nm not in S: continue
        seg = S[nm]
        print(f"\n[{nm}] t(s): " + " ".join(f"{t:>9d}" for t in ts))
        for v in av:
            print(f"  {v:9s}     " + " ".join(f"{at(seg, c, v, t):>9s}" for t in ts))
    series = []
    for v in ["BPORV", "BHTV", "KPORVM", "KLDM", "BHV6", "PPRZ", "QNET"]:
        lines = [(nm, T(S[nm], c), Y(S[nm], c, v), {"lw": 1.2}) for nm in ["A1", "A2", "A3", "A4"] if nm in S]
        series.append((v, lines))
    plot(series, "Test 3a: A1 direct mode vars / A2 KSWO switch / A3 malf15 / A4 malf57", os.path.join(LOGS, "test3_a_manual.png"), vlines=[10])

    # --- c: C vs 2b ---
    if "C" in S:
        dv, n_cmp = diff_vars(names, c, S["C"], BASE_SEG, cb)
        outp = os.path.join(LOGS, "test3_C_vs_2b_changed_vars.tsv")
        with open(outp, "w") as f:
            f.write("name\tbase_range\tmax_diff\tratio\tfirst_diff_t\tC_first\tbase_first\tC_last\tbase_last\n")
            for row in sorted(dv, key=lambda x: x[4]):
                f.write("\t".join(str(x) if not isinstance(x, float) else f"{x:.6g}" for x in row) + "\n")
        print(f"\n[c] C(사전 조작만) vs 2b: 비교 {n_cmp}행(처음 {SKIP_S:.0f}초 제외), 바뀐 변수 {len(dv)}개 → {os.path.relpath(outp, AOP)}")
        for row in sorted(dv, key=lambda x: x[4])[:40]:
            n, rng, md, ratio, first, c0, b0, c1, b1 = row
            print(f"  {n:10s} 처음 다른 t={first:6.1f}  C {c0:.4g}→{c1:.4g}  2b {b0:.4g}→{b1:.4g}  (최대차 {md:.4g}, 비율 {ratio if ratio != float('inf') else 'inf'})")
        series = [(v, [("2b (no pre-op)", T(BASE_SEG, cb), Y(BASE_SEG, cb, v), base_style),
                       ("C (pre-op only)", T(S["C"], c), Y(S["C"], c, v), {"lw": 1.0, "ls": "--", "color": "black"})])
                  for v in ["PPRZ", "ZINST63", "WCHGNO", "URHXUT", "UAVLEGM", "QNET", "BHTV", "BPORV", "KLAMPO110", "KLAMPO250"]]
        plot(series, "Test 3c: pre-op (KSWO115=1, KSWO228=1) normal vs 2b", os.path.join(LOGS, "test3_c_preop_vs_2b.png"))

    # --- b: B vs C (같은 사전 조작) ---
    if "B" in S:
        ref = S.get("C", BASE_SEG); cref = c if "C" in S else cb
        bv = ["BHTV", "QNET", "QPROREL", "ZINST1", "UAVLEGM", "ZINST73", "ZINST87", "PPRZ", "ZINST63", "KZBANK4", "KRXTRIP"]
        print("\n[b] B(s=10, t=60) vs C: t(s)    " + " ".join(f"{t:>9d}" for t in [55, 70, 90, 120, 180, 240, 299]))
        for v in bv:
            print(f"  {v:8s} B " + " ".join(f"{at(S['B'], c, v, t):>9s}" for t in [55, 70, 90, 120, 180, 240, 299]))
            print(f"  {'':8s} C " + " ".join(f"{at(ref, cref, v, t):>9s}" for t in [55, 70, 90, 120, 180, 240, 299]))
        trip = [r for r in S["B"] if r[c["KRXTRIP"]] == "1"]
        print(f"  트립: {'t=' + str(int(trip[0][c['KCNTOMS']]) / 5) if trip else '없음'}")
        series = [(v, [("C (pre-op, no fault)", T(ref, cref), Y(ref, cref, v), base_style),
                       ("B (BHTV 0.783 @60s)", T(S["B"], c), Y(S["B"], c, v), test_style)]) for v in bv]
        plot(series, "Test 3b: TCS s=10 (BHTV 0.87 -> 0.783 at t=60) vs pre-op normal", os.path.join(LOGS, "test3_b_tcs_s10.png"), vlines=[60])

    # --- d: D vs 2b ---
    if "D" in S:
        dvars = ["WNETCH", "WCHGNO", "WCHARGT", "BFV122", "ZINST39", "ZINST40", "ZINST63", "ZPRZ", "ZVCT", "WLETDNO", "PPRZ", "KRXTRIP"]
        tD, tB = T(S["D"], c), T(BASE_SEG, cb)
        print("\n[d] D(#38 강도 50, delay 90) vs 2b: 처음 벗어난 시각 (기준: |차| > max(0.011, 사전 80초 최대차×3))")
        for v in dvars:
            yd = Y(S["D"], c, v); yb = interp_to(tD, tB, Y(BASE_SEG, cb, v))
            d = [abs(a - b) for a, b in zip(yd, yb)]
            pre = max([x for t, x in zip(tD, d) if SKIP_S <= t < 80] or [0])
            thr = max(QUANT, pre * 3)
            first = next((t for t, x in zip(tD, d) if t >= 80 and x > thr), None)
            print(f"  {v:8s} 처음 벗어남 {('t=%.1f' % first) if first else '없음':>8s}  (임계 {thr:.4g})  t=85 {at(S['D'], c, v, 85)} / t=100 {at(S['D'], c, v, 100)} / t=200 {at(S['D'], c, v, 200)} / 끝 {S['D'][-1][c[v]]}")
        trip = [r for r in S["D"] if r[c["KRXTRIP"]] == "1"]
        print(f"  트립: {'t=' + str(int(trip[0][c['KCNTOMS']]) / 5) if trip else '없음'}")
        series = [(v, [("2b normal", tB, Y(BASE_SEG, cb, v), base_style),
                       ("D malf38 s50", tD, Y(S["D"], c, v), test_style)]) for v in dvars]
        plot(series, "Test 3d: Malfunction #38 (AXBD) option 50, delay 90 vs normal", os.path.join(LOGS, "test3_d_malf38.png"), vlines=[89.8])

    # --- e: E vs 2b ---
    if "E" in S:
        dv, n_cmp = diff_vars(names, c, S["E"], BASE_SEG, cb)
        print(f"\n[e] E(IC 2 재로드) vs 2b 0~{T(S['E'], c)[-1]:.0f}초: 비교 {n_cmp}행, 5% 이상 다른 변수 {len(dv)}개")
        for row in sorted(dv, key=lambda x: -x[3])[:20]:
            print(f"  {row[0]:10s} 최대차 {row[2]:.4g} 비율 {row[3]:.3g} 처음 다른 t={row[4]:.1f}")
        series = [(v, [("2b normal", T(BASE_SEG, cb), Y(BASE_SEG, cb, v), base_style),
                       ("E after D + IC2", T(S["E"], c), Y(S["E"], c, v), {"lw": 1.0, "ls": "--", "color": "black"})])
                  for v in ["WNETCH", "WCHGNO", "ZINST63", "PPRZ", "ZVCT"]]
        plot(series, "Test 3e: reload IC 2 after malfunction #38 vs 2b", os.path.join(LOGS, "test3_e_ic_reset.png"))


if __name__ == "__main__":
    main(sys.argv[1])
