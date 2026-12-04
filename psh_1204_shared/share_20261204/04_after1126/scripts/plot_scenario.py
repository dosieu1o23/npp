#!/usr/bin/env python3
"""시나리오 1개를 정상 운전(NORMAL_r01 = 테스트 2b)과 겹쳐 그린다. 주입 시각(계획)에 세로선.

사용: python3 scripts/plot_scenario.py NAME [out.png]
  NAME 은 scenarios_plan.csv 의 이름. raw/NAME(.partN).log 를 읽는다.
"""
import csv
import glob
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
AOP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import paramlog_rows as P  # noqa: E402

NORMAL = os.path.join(AOP, "raw", "TEST_normal_fresh-ic2_480s_r01.log")
VARS = {
    "POSRV": ["BPORV", "PPRZ", "ZINST63", "UPRT", "PPRT", "QPRZ", "BPRZSP", "KLAMPO309", "BHTV", "KRUNBK", "QPROREL", "KRXTRIP"],
    "TCS": ["BHTV", "QNET", "ZINST1", "UAVLEGM", "ZINST73", "ZINST87", "ZPRZ", "PPRZ", "KZBANK4", "KRXTRIP"],
    "AXBD": ["WCHGNO", "WCHARGT", "ZINST39", "BFV122", "ZPRZ", "PPRZ", "ZVCT", "WLETDNO", "KRXTRIP"],
    "LTDN": ["URHXUT", "ZINST44", "UCHGUT", "UNRHXUT", "WLETDNO", "WCHGNO", "ZPRZ", "ZVCT", "KRXTRIP"],
    "LTHX": ["UNRHXUT", "ZINST41", "WLETDNO", "WCHGNO", "ZPRZ", "ZVCT", "UCCWNR", "KRXTRIP"],
}


def load(paths):
    names = P.var_names()
    rows = []
    for p in paths:
        rows += [v for _, v in P.rows(p) if len(v) == len(names)]
    ix = {n: i for i, n in enumerate(names)}
    kc = [int(v[ix["KCNTOMS"]]) for v in rows]
    start = max([0] + [k for k in range(1, len(kc)) if kc[k] < kc[k - 1]])  # 마지막 IC 구간
    rows, kc = rows[start:], kc[start:]
    t = [(k - kc[0]) / 5 for k in kc]

    def y(n):
        out = []
        for v in rows:
            try:
                out.append(float(v[ix[n]]))
            except ValueError:
                out.append(math.nan)
        return out
    return t, y


def main(name, outp=None):
    with open(os.path.join(AOP, "scenarios_plan.csv")) as f:
        sc = next(r for r in csv.DictReader(f) if r["name"] == name)
    parts = sorted(glob.glob(os.path.join(AOP, "raw", f"{name}.part*.log"))) + [os.path.join(AOP, "raw", f"{name}.log")]
    t, y = load(parts)
    tn, yn = load([NORMAL])
    vs = VARS[sc["kind"]]
    fig, axes = plt.subplots(len(vs), 1, figsize=(11, 1.7 * len(vs)), sharex=True)
    for ax, n in zip(axes, vs):
        ax.plot(tn, yn(n), color="0.6", lw=1.2, label="NORMAL_r01")
        ax.plot(t, y(n), color="C3", lw=1.2, label=name)
        ax.axvline(int(sc["inject_s"]), color="k", ls=":", lw=1)
        ax.set_ylabel(n, fontsize=8)
        ax.tick_params(labelsize=7)
        ax.grid(alpha=0.3)
    axes[0].legend(fontsize=7, loc="upper right")
    axes[-1].set_xlabel("time (s) from first row")
    fig.suptitle(f"{name}: {sc['method']} {sc['target']}={sc['value']} at {sc['inject_s']}s (dotted)", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    outp = outp or os.path.join(AOP, "logs", f"plot_{name}.png")
    fig.savefig(outp, dpi=100)
    print("저장:", outp)


if __name__ == "__main__":
    main(*sys.argv[1:])
