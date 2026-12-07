#!/usr/bin/env python3
"""v5 시나리오 후처리 (늦게 주입한 약한 고장 10개 + 3000초 정상 1개).

make_metadata_v3.py의 함수를 그대로 쓰고, 다른 점만 여기서 바꾼다.
v5b·v5c 후처리(make_metadata_v5b.py)도 이 파일의 process()를 설정만 바꿔 쓴다.

입력 (읽기만 함): data/aop_v5/ : raw_v5/, logs/batch_v5_runs.csv, logs/v5_action/ + plan/scenarios_plan_v5.csv
출력 (다시 돌리면 전부 새로 만듦, 모두 add/data/aop_v5 안)
- runs_v5/<name>.csv, contest_format_v5/<name>.csv, contest_format_v5/answers.csv
- metadata_v5.csv (열 구성은 metadata_v3.csv와 같다), logs_v5/

v3와 다른 점
- `_dNNN` run: 앞 NNN행(초)을 잘라 낸다(기록이 NNN초 늦게 시작한 평가 흉내). 주입 시각이 이름의 i 값 근처가 된다.
- 기준 정상 궤적 = NORMAL_long3000_r01 (v5 run은 1800초까지라 1500초짜리 v3 기준으로는 비교가 안 됨)
- NORMAL_long3000_r01을 600초씩 나눈다: `_a` 0~899행, `_b` 900~1499, `_c` 1500~2099, `_d` 2100~2699, `_e` 2700~끝
사용: python add/scripts/make_metadata_v5.py
"""
import csv
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_metadata_v3 as M  # noqa: E402

DATA, SRC, PLAN = M.DATA, M.SRC, M.PLAN
OUT = os.path.join(DATA, "aop_v5")                    # v5·v5b·v5c 출력
NORMAL_REF = "NORMAL_long3000_r01"
SPLIT_LONG = (900, 1500, 2100, 2700)
PARTS = "abcde"
CUT_RE = re.compile(r"_d(\d+)$")
V5_SOURCE = ("aop_v5", "scenarios_plan_v5.csv", "logs/batch_v5_runs.csv", "logs/v5_action", "startA")

V5 = dict(sources=[V5_SOURCE], only=None, exclude={}, split_ref=True, late_normal=None,
          out_runs=os.path.join(OUT, "runs_v5"), out_contest=os.path.join(OUT, "contest_format_v5"),
          out_meta=os.path.join(OUT, "metadata_v5.csv"), out_logs=os.path.join(OUT, "logs_v5"), tag="v5")


def late_normal_crop(name, rows_full, kc_full, inj_kc, cfg):
    """`_dNNN` 고장 run의 주입 전 구간에서 '기록이 늦게 시작한 정상' 조각을 잘라 낸다.

    시작 = d − before행 (고장 시나리오보다 before초 이른 위상), 끝 = 주입(수동 전환 포함) margin초 전.
    """
    before, margin = cfg["late_normal"]
    d = int(CUT_RE.search(name)[1])
    a = max(0, d - before)
    b = int(np.searchsorted(np.asarray(kc_full), inj_kc - 5 * margin))   # kc < inj_kc − margin초 인 행까지
    if b - a < 60:
        return None
    return a, b


def process(cfg):
    M.SOURCES = cfg["sources"]
    items = M.gather()
    keep, review = M.candidates()
    for d in (cfg["out_runs"], cfg["out_contest"], cfg["out_logs"]):
        os.makedirs(d, exist_ok=True)
    ref_item = next(i for i in items if i[0] == NORMAL_REF)
    ref = M.NormalRef(M.load_rows(ref_item[3], ref_item[2]["files"].split(";")), keep + review)
    meta, cmp_rows, bad, extra, skipped = [], [], [], {}, []

    for name, sc, br, root, actdir, ic in items:
        if cfg["only"] is not None and name not in cfg["only"]:
            continue
        if name in cfg["exclude"]:
            skipped.append((name, cfg["exclude"][name]))
            print(f"뺌: {name} ({cfg['exclude'][name]})")
            continue
        ev = M.action_events(actdir, name)
        rows_full = M.load_rows(root, br["files"].split(";"))
        rows = rows_full
        notes = []
        cut = CUT_RE.search(name)
        if cut:
            rows = rows_full[int(cut[1]):]
            notes.append(f"원본 앞 {cut[1]}행 잘라 냄(기록 시작이 늦은 평가 흉내)")
        kc = [int(v[M.IX["KCNTOMS"]]) for v in rows]
        k0 = kc[0]
        dkc = np.diff(kc)
        if actdir and not ev:
            notes.append("action.log 사본 없음")
        if (dkc > 6).any() or (dkc <= 0).any():
            notes.append(f"KCNTOMS 간격 이상 gaps={(dkc > 6).sum()} dup={(dkc <= 0).sum()}")
        trip_i = next((i for i, v in enumerate(rows) if M.num(v[M.IX["KRXTRIP"]]) >= 0.5), None)
        preop = (f"{sc['preop']}@{sc.get('preop_s') or 'Run전'}" if sc.get("preop") else "")
        common = dict(label=sc["label"], ic_num=ic, preop=preop, log_vars_version="v1",
                      date=br["run_wall"][:10], raw=os.path.relpath(os.path.join(root, br["files"]), SRC).replace("\\", "/"))

        if sc["label"] == "NORMAL":
            if trip_i is not None:
                notes.append(f"정상 운전인데 트립 t={(kc[trip_i] - k0) / 5.0}")
            parts = [(name, rows, kc)]
            if name == NORMAL_REF and cfg["split_ref"]:
                cuts = [0, *SPLIT_LONG, len(rows)]
                parts = [(name + "_" + PARTS[i], rows[a:b], kc[a:b]) for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:]))]
            for pname, prow, pkc in parts:
                pnotes = list(notes)
                a = [0, *SPLIT_LONG][PARTS.index(pname[-1])] if name == NORMAL_REF else 0
                pnotes.append(f"{cfg['tag']} 기준 정상 궤적(onset 기준). " + ("0~899행" if a == 0
                              else f"{a}행부터 {len(prow)}행: 기록이 {a}초 늦게 시작한 정상"))
                dur = (pkc[-1] - pkc[0]) / 5.0
                meta.append(dict(common, file=pname, end_s=M.r2(dur), end_row=len(prow) - 1, n_rows=len(prow),
                                 contest_rows=len(prow), trip="no" if trip_i is None else "yes",
                                 trip_s="" if trip_i is None else M.r2((kc[trip_i] - k0) / 5.0), note="; ".join(pnotes)))
                M.write_csv(os.path.join(cfg["out_runs"], pname + ".csv"), M.NAMES, prow)
                M.write_csv(os.path.join(cfg["out_contest"], pname + ".csv"), M.NAMES[1:], [v[1:] for v in prow])
            continue

        dur = (kc[-1] - k0) / 5.0
        resolvable = True
        if sc["method"] == "MALF":
            inj_kc, ok, chk, src, nn = M.malf_inject(sc, kc, rows, ev)
            notes += nn
        else:
            inj_kc, ok, chk, src, resolvable = M.set_inject(sc, br, kc, rows, ev)
        pn = M.preop_check(sc, br, ev)
        if pn:
            notes.append(pn)
            ok = False
        if not ok:
            bad.append(name)
        inj = (inj_kc - k0) / 5.0
        if trip_i is not None:
            trip_s = (kc[trip_i] - k0) / 5.0
            end, end_row = trip_s, trip_i
        else:
            trip_s = ""
            end = min(inj + M.EVAL_AFTER_S, dur)
            end_row = M.row_time(kc, end * 5 + k0)
        inj_row = M.row_time(kc, inj_kc)
        last = int(np.floor(end_row + 1e-9))

        out = M.onsets(ref, keep, kc, rows, inj_kc, end * 5 + k0)
        fs, fn = M.first(out, 0), M.first(out, 1)
        t = lambda i: (kc[i] - k0) / 5.0  # noqa: E731
        st_s, st_v = (t(fs[0][0]), fs[0][1]) if fs else ("", "")
        n1_s, n1_v = (t(fn[0][0]), fn[0][1]) if fn else ("", "")
        extra[name] = dict(strict=[(t(i), n) for i, n in fs[:8]], noise1=[(t(i), n) for i, n in fn[:5]],
                           n_strict=len(fs), n_noise1=len(fn))

        # 실행 기록의 inject_obs_s는 잘라 내기 전 시간축이라 잘라 낸 만큼 뺀다
        onset, onset_var = br["inject_obs_s"], br["inject_obs_var"]
        if onset != "" and cut:
            onset = float(onset) - (k0 - int(br["kc_first"]) if br.get("kc_first") else 0) / 5.0
        if sc["kind"] == "LTDN":
            onset, onset_var = st_s, st_v
        if not resolvable:
            onset, onset_var = "", ""
            notes.append(f"목표값 변화가 기록 정밀도({M.PRECISION}) 밑 → onset_obs_s 비움")

        M.write_csv(os.path.join(cfg["out_runs"], name + ".csv"), M.NAMES, rows)
        M.write_csv(os.path.join(cfg["out_contest"], name + ".csv"), M.NAMES[1:], [v[1:] for v in rows[:last + 1]])
        meta.append(dict(common, file=name, severity=sc["value"], inject_s=M.r2(inj), inject_row=M.r2(inj_row),
                         inject_src=src, inject_check=("ok: " if ok else "FAIL: ") + chk,
                         onset_obs_s=M.r2(onset), onset_obs_var=onset_var,
                         onset_strict_s=M.r2(st_s), onset_strict_var=st_v, onset_noise1_s=M.r2(n1_s), onset_noise1_var=n1_v,
                         end_s=M.r2(end), end_row=M.r2(end_row), n_rows=len(rows), contest_rows=last + 1,
                         trip="yes" if trip_s != "" else "no", trip_s=M.r2(trip_s), note="; ".join(notes)))
        dd = lambda a: "" if a == "" else round(float(a) - inj, 2)  # noqa: E731
        cmp_rows.append(dict(file=name, label=sc["label"], method=sc["method"], severity=sc["value"],
                             inject_plan=sc["inject_s"], inject_s=M.r2(inj), inject_row=M.r2(inj_row),
                             onset_obs_s=M.r2(onset), obs_minus_inject=dd(onset), onset_obs_var=onset_var,
                             onset_strict_s=M.r2(st_s), strict_minus_inject=dd(st_s), onset_strict_var=st_v,
                             onset_noise1_s=M.r2(n1_s), noise1_minus_inject=dd(n1_s), onset_noise1_var=n1_v,
                             trip_s=M.r2(trip_s), verified="ok" if ok else "FAIL"))

        # 늦게 시작한 정상 조각: 같은 run의 주입 전 구간 (부모 고장 시나리오와 같은 split에 넣는다)
        if cfg["late_normal"] and cut:
            kc_full = [int(v[M.IX["KCNTOMS"]]) for v in rows_full]
            ab = late_normal_crop(name, rows_full, kc_full, inj_kc, cfg)
            if ab is None:
                print(f"늦은 정상 조각 못 만듦(주입 전 구간이 짧음): {name}")
            else:
                a, b = ab
                nname = f"NORMAL_pre_{name}"
                nrows, nkc = rows_full[a:b], kc_full[a:b]
                meta.append(dict(common, label="NORMAL", preop="", file=nname, end_s=M.r2((nkc[-1] - nkc[0]) / 5.0),
                                 end_row=len(nrows) - 1, n_rows=len(nrows), contest_rows=len(nrows), trip="no", trip_s="",
                                 note=f"늦게 시작한 정상 조각: {name}의 원본 {a}~{b - 1}행 "
                                      f"(주입 {cfg['late_normal'][1]}초 전까지, 고장 run과 같은 split)"))
                M.write_csv(os.path.join(cfg["out_runs"], nname + ".csv"), M.NAMES, nrows)
                M.write_csv(os.path.join(cfg["out_contest"], nname + ".csv"), M.NAMES[1:], [v[1:] for v in nrows])

    mcols = ["file", "label", "severity", "inject_s", "inject_row", "inject_src", "inject_check",
             "onset_obs_s", "onset_obs_var", "onset_strict_s", "onset_strict_var", "onset_noise1_s", "onset_noise1_var",
             "end_s", "end_row", "n_rows", "contest_rows", "trip", "trip_s", "ic_num", "preop", "log_vars_version",
             "date", "raw", "note"]
    with open(cfg["out_meta"], "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=mcols, restval="", lineterminator="\n")
        w.writeheader()
        w.writerows(meta)
    M.write_csv(os.path.join(cfg["out_contest"], "answers.csv"), ["file", "label", "inject", "end"],
                [[m["file"] + ".csv", m["label"], m.get("inject_row", ""), m["end_row"]] for m in meta])
    tag = cfg["tag"]
    if cmp_rows:
        with open(os.path.join(cfg["out_logs"], f"inject_vs_onset_{tag}.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(cmp_rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(cmp_rows)
    with open(os.path.join(cfg["out_logs"], f"onset_detail_{tag}.txt"), "w", encoding="utf-8") as f:
        for n, e in extra.items():
            f.write(f"{n}\tstrict({e['n_strict']}개 변수): {e['strict']}\n\tnoise1({e['n_noise1']}개): {e['noise1']}\n")
    if skipped:
        with open(os.path.join(cfg["out_logs"], f"excluded_{tag}.csv"), "w", newline="", encoding="utf-8") as f:
            csv.writer(f, lineterminator="\n").writerows([["file", "reason"], *skipped])
    n_norm = sum(1 for m in meta if m["label"] == "NORMAL")
    print(f"{os.path.basename(cfg['out_meta'])}: {len(meta)}행 (NORMAL {n_norm} + 고장 {len(cmp_rows)}), "
          f"뺀 것 {len(skipped)}, 검증 실패 {len(bad)}: {bad}")
    return meta, bad


def main():
    _, bad = process(V5)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
