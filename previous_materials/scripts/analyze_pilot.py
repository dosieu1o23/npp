#!/usr/bin/env python3
"""파일럿 27개를 NORMAL_r01(테스트 2b)과 비교해 AOP별 경계 강도를 찾는다.

시간축: 모의 시간 T = KCNTOMS/5 (IC 로드 후 Run 시작 ≈ 0). 정상과 같은 T끼리 비교(정상은 보간).
주입 시각 T_inj: SET 은 batch_runs.csv 의 set_wall_s(보낸 시각), MALF 는 delay − 0.2초.

'뚜렷한 이탈' 판정 (변수마다):
  thr = max(3 × |test2 − test2b| 최대값,  0.02(기록 해상도 0.01의 2배),  0.002 × |정상 중앙값|,  0.02 × 정상 480초 변동폭)
  |S − N| > thr 가 3행(≈3초) 연속이면 이탈. 시각은 그 첫 행.
  대상 변수: lists/model_input_exclude_v1.tsv 에 없는 것(= keep, 측정 가능 변수).
  노이즈 강건 기준(r_*): thr_r = max(thr, 0.05, 0.01 × |정상 중앙값|, 0.05 × 정상 변동폭).
  주입 전에 이미 이탈한 변수는 '불안정'으로 보고 그 시나리오 판정에서 뺀다(개수는 출력).

출력: logs/pilot_summary.csv, logs/pilot_first_vars.tsv, logs/pilot_<KIND>_overlay.png, logs/pilot_<KIND>_dev.png
"""
import csv
import glob
import math
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
AOP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import paramlog_rows as P  # noqa: E402

NAMES = P.var_names()
IX = {n: i for i, n in enumerate(NAMES)}
N1 = os.path.join(AOP, "raw", "TEST_normal_fresh-ic2_480s_r01.log")   # NORMAL_r01 (2b)
N2 = os.path.join(AOP, "raw", "TEST_normal_ic3-ic2_480s_r01.log")     # test2 (잡음 기준)
WINDOW = 300.0
SUSTAIN = 3

KEY = {
    "POSRV": ["BPORV", "PPRZ", "ZINST63", "UPRT", "PPRT", "ZPRZ", "QPRZ", "BHTV", "QPROREL"],
    "TCS": ["BHTV", "ZINST1", "QPROREL", "UAVLEGM", "ZINST73", "ZINST87", "PPRZ", "ZPRZ"],
    "AXBD": ["WCHGNO", "WCHARGT", "ZINST39", "BFV122", "ZPRZ", "PPRZ", "ZVCT", "WLETDNO"],
    "LTDN": ["URHXUT", "ZINST44", "UCHGUT", "UNRHXUT", "WLETDNO", "WCHGNO", "ZPRZ", "ZVCT"],
    "LTHX": ["UNRHXUT", "ZINST41", "WLETDNO", "WCHGNO", "ZPRZ", "ZVCT", "UCCWNR"],
}
# 강도 5단계: 순서형 단일 색상(blue 250→700), 정상은 회색
SEQ = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0e3d7e"]
GRAY = "#9a9a9a"


def num(s):
    try:
        return float(s)
    except ValueError:
        return math.nan


def load(paths):
    rows = []
    for p in paths:
        rows += [v for _, v in P.rows(p) if len(v) == len(NAMES)]
    kc = [int(v[IX["KCNTOMS"]]) for v in rows]
    start = max([0] + [k for k in range(1, len(kc)) if kc[k] < kc[k - 1]])  # 마지막 IC 구간
    rows = rows[start:]
    a = np.array([[num(x) for x in v] for v in rows])
    T = a[:, IX["KCNTOMS"]] / 5.0
    return T, a


def interp(Tq, T, a):
    return np.column_stack([np.interp(Tq, T, a[:, j]) for j in range(a.shape[1])])


def main():
    with open(os.path.join(AOP, "lists", "model_input_exclude_v1.tsv")) as f:
        listed = {r["name"] for r in csv.DictReader(f, delimiter="\t")}  # exclude/review 만 적혀 있음 → 나머지가 keep
    keep = [n for n in NAMES if n not in listed]
    kj = np.array([IX[n] for n in keep])

    Tn, An = load([N1])
    Tm, Am = load([N2])
    lo, hi = max(Tn[0], Tm[0]) + 5, min(Tn[-1], Tm[-1])
    g = (Tn >= lo) & (Tn <= hi)
    nn = np.nanmax(np.abs(An[g] - interp(Tn[g], Tm, Am)), axis=0)
    med = np.nanmedian(An, axis=0)
    rng = np.nanmax(An, axis=0) - np.nanmin(An, axis=0)
    thr = np.fmax.reduce([3 * nn, np.full_like(nn, 0.02), 0.002 * np.abs(med), 0.02 * rng])
    # 노이즈 강건 기준(평가 데이터 센서 노이즈 가정): 값의 1%, 정상 변동폭의 5%, 0.05 중 큰 값
    thr_r = np.fmax.reduce([thr, np.full_like(nn, 0.05), 0.01 * np.abs(med), 0.05 * rng])

    with open(os.path.join(AOP, "scenarios_plan.csv")) as f:
        plan = {r["name"]: r for r in csv.DictReader(f)}
    with open(os.path.join(AOP, "logs", "batch_runs.csv")) as f:
        runs = {r["name"]: r for r in csv.DictReader(f) if r["status"] == "ok"}

    summary, firsts, series = [], [], {}
    for name, sc in plan.items():
        if name not in runs:
            continue
        br = runs[name]
        parts = sorted(glob.glob(os.path.join(AOP, "raw", f"{name}.part*.log"))) + [os.path.join(AOP, "raw", f"{name}.log")]
        T, A = load(parts)
        T0 = T[0]
        Tinj = float(br["set_wall_s"]) if sc["method"] == "SET" else int(sc["inject_s"]) - 0.2
        ok = T <= Tn[-1]
        T, A = T[ok], A[ok]
        N = interp(T, Tn, An)
        D = A - N
        def sustained(th):
            over = np.abs(D) > th
            sus = over.copy()
            for k in range(1, SUSTAIN):
                sus[:-k] &= over[k:]
                sus[-k:] = False
            return sus
        sus, sus_r = sustained(thr), sustained(thr_r)
        pre = T < Tinj
        unstable = sus[pre].any(axis=0)
        trip = br["trip_s"]
        trip_rel = (float(trip) + T0 - Tinj) if trip else None
        end_rel = min(WINDOW, trip_rel) if trip_rel is not None else WINDOW
        post = (T >= Tinj) & (T <= Tinj + end_rel)
        det = []
        for j in kj:
            if unstable[j]:
                continue
            idx = np.where(sus[:, j] & post)[0]
            if len(idx):
                i = idx[0]
                det.append((T[i] - Tinj, NAMES[j], D[i, j], thr[j]))
        det.sort()
        det_r = []
        for j in kj:
            if unstable[j]:
                continue
            idx = np.where(sus_r[:, j] & post)[0]
            if len(idx):
                det_r.append((T[idx[0]] - Tinj, NAMES[j]))
        det_r.sort()
        keyset = set(KEY[sc["kind"]])
        kdet = [d for d in det if d[1] in keyset]
        summary.append(dict(
            kind=sc["kind"], name=name, severity=sc["severity"], value=sc["value"], inject_T=round(Tinj, 1),
            inject_data_s=round(Tinj - T0, 1), first_var=det[0][1] if det else "", first_dt=round(det[0][0], 1) if det else "",
            n_dev_30s=sum(d[0] <= 30 for d in det), n_dev_300s=len(det),
            key_first_var=kdet[0][1] if kdet else "", key_first_dt=round(kdet[0][0], 1) if kdet else "",
            r_first_var=det_r[0][1] if det_r else "", r_first_dt=round(det_r[0][0], 1) if det_r else "",
            r_n_dev_30s=sum(d[0] <= 30 for d in det_r), r_n_dev_300s=len(det_r),
            r_top5=" ".join(f"{d[1]}@{d[0]:.0f}" for d in det_r[:5]),
            trip_dt=round(trip_rel, 1) if trip_rel is not None else "", n_unstable_pre=int(unstable[kj].sum()),
            top5=" ".join(f"{d[1]}@{d[0]:.0f}" for d in det[:5])))
        for d in det:
            firsts.append(dict(name=name, kind=sc["kind"], severity=sc["severity"], dt=round(d[0], 1), var=d[1],
                               diff=f"{d[2]:.4g}", thr=f"{d[3]:.4g}"))
        series[name] = (sc, T, A, D, Tinj, trip_rel)

    def sev_key(r):
        return float(r["severity"])
    summary.sort(key=lambda r: (r["kind"], sev_key(r), r["name"]))
    out = os.path.join(AOP, "logs", "pilot_summary.csv")
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(summary)
    with open(os.path.join(AOP, "logs", "pilot_first_vars.tsv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(firsts[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(firsts)
    print("저장:", out)

    for kind, vs in KEY.items():
        names = sorted([n for n, s in series.items() if s[0]["kind"] == kind], key=lambda n: (float(series[n][0]["severity"]), n))
        sevs = sorted({float(series[n][0]["severity"]) for n in names})
        col = {s: SEQ[i] for i, s in enumerate(sevs)}
        for mode in ("overlay", "dev"):
            fig, axes = plt.subplots(len(vs), 1, figsize=(11, 1.8 * len(vs)), sharex=True)
            for ax, v in zip(axes, vs):
                j = IX[v]
                if mode == "overlay":
                    ax.plot(Tn, An[:, j], color=GRAY, lw=2, label="NORMAL_r01")
                else:
                    ax.axhspan(-thr[j], thr[j], color=GRAY, alpha=0.25, lw=0, label="threshold")
                    ax.axhline(0, color=GRAY, lw=1)
                for n in names:
                    sc, T, A, D, Tinj, tr = series[n]
                    s = float(sc["severity"])
                    rep = " (r02)" if n.endswith("r02") else ""
                    lab = f"s={sc['severity']}{rep}"
                    if mode == "overlay":
                        ax.plot(T, A[:, j], color=col[s], lw=1.4, ls="--" if rep else "-", label=lab)
                        ax.plot([Tinj], [np.interp(Tinj, T, A[:, j])], "v", color=col[s], ms=8)
                    else:
                        ax.plot(T - Tinj, D[:, j], color=col[s], lw=1.4, ls="--" if rep else "-", label=lab)
                ax.set_ylabel(v, fontsize=8)
                ax.tick_params(labelsize=7)
                ax.grid(alpha=0.25, lw=0.6)
                for sp in ("top", "right"):
                    ax.spines[sp].set_visible(False)
            axes[0].legend(fontsize=7, loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False)
            if mode == "overlay":
                axes[-1].set_xlabel("simulation time T = KCNTOMS/5 (s)   ▼ = injection")
                ttl = f"{kind}: pilot runs vs NORMAL_r01 (gray)"
            else:
                axes[-1].set_xlabel("time since injection (s)")
                axes[-1].set_xlim(-30, WINDOW + 10)
                ttl = f"{kind}: deviation from NORMAL_r01 (run − normal); gray band = threshold"
            fig.suptitle(ttl, fontsize=10)
            fig.tight_layout(rect=(0, 0, 1, 0.98))
            p = os.path.join(AOP, "logs", f"pilot_{kind}_{mode}.png")
            fig.savefig(p, dpi=95)
            plt.close(fig)
            print("저장:", p)


if __name__ == "__main__":
    main()
