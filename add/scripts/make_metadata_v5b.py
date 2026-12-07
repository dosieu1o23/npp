#!/usr/bin/env python3
"""v5b·v5c 시나리오 후처리 → train_v3.ipynb가 USE_V5B로 읽는 파일을 만든다.

처리 방법은 make_metadata_v5.py와 같다(process()를 설정만 바꿔 씀).
기준 정상 궤적은 v5의 NORMAL_long3000_r01을 쓰므로 v5 원본도 함께 읽는다(출력은 v5b·v5c 시나리오만).

입력 (읽기만 함): data/aop_v5/ : raw_v5/, logs/batch_v5_runs.csv, logs/v5_action/
  계획 파일은 plan/scenarios_plan_v5b.csv·_v5c.csv에서 읽는다(없으면 data/aop_v5/에서 찾는다).
  아직 실행되지 않은 시나리오(실행 기록 없음)는 건너뛴다.
출력 (다시 돌리면 전부 새로 만듦, 모두 add/data/aop_v5 안)
- runs_v5b/<name>.csv, contest_format_v5b/<name>.csv (+ answers.csv)
- metadata_v5b.csv, logs_v5b/ (뺀 시나리오는 logs_v5b/excluded_v5b.csv)
- split_v5b.csv

규칙 (plan/v5b_점검_v5c_생산.md)
1. EXCLUDE: 기존 val·test 시나리오와 주입 시각이 몇 초만 달라 사실상 같은 시나리오 → 어디에도 넣지 않는다.
2. 늦게 시작한 정상 조각: `_dNNN` 고장 run마다 원본 (d − 300)행부터 주입 8초 전까지를 NORMAL 시나리오
   `NORMAL_pre_<이름>`으로 더한다(주입 전 구간은 3000초 정상과 거의 같지만 히터 켜짐 시점 등이 조금씩 달라 변형이 된다).
   split은 부모 고장 run과 같게 둔다.
3. split: 위상 d = TEST_D 인 run(과 그 정상 조각)은 test, 나머지는 train. val은 바꾸지 않는다.
사용: python add/scripts/make_metadata_v5b.py
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_metadata_v5 as V  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))     # 저장소 루트
AOP = os.path.join(V.SRC, "aop_v5")
PLANS = ["scenarios_plan_v5b.csv", "scenarios_plan_v5c.csv"]
TEST_D = 2000          # 이 위상(d)의 v5b run을 test로 남긴다. 기존 test 정상 조각 NORMAL_long3000_r01_d(2100~2699행)와 가장 가까운 위상
LATE_NORMAL = (300, 8)  # (고장 시나리오보다 몇 초 이른 위상에서 시작, 주입 몇 초 전까지)
EXCLUDE = {
    "AXBD_s003_i099_r05": "test AXBD_s003_i101_r02와 주입 2초 차이 (같은 강도·startA 직후)",
    "AXBD_s003_i110_r05": "test AXBD_s003_i101_r02와 9초, val AXBD_s003_i124_r01과 14초 차이",
    "AXBD_s002_i147_r05": "val AXBD_s002_i140_r02와 7초 차이",
    "AXBD_s002_i151_r05": "val AXBD_s002_i140_r02와 11초 차이",
}
OUT_SPLIT = os.path.join(V.OUT, "split_v5b.csv")


def find_plan(fname):
    for d in (V.PLAN, AOP):
        p = os.path.join(d, fname)
        if os.path.exists(p):
            if d != V.PLAN:
                print(f"주의: {fname}이 plan에 없어 {os.path.relpath(p, REPO)}를 씀")
            return p
    print(f"계획 없음: {fname} (건너뜀)")
    return None


def main():
    sources, only = [V.V5_SOURCE], set()
    for fname in PLANS:
        path = find_plan(fname)
        if path is None:
            continue
        sources.append(("aop_v5", path, "logs/batch_v5_runs.csv", "logs/v5_action", "startA"))   # 절대 경로라 PLAN과 join해도 그대로
        with open(path, encoding="utf-8") as f:
            only |= {r["name"] for r in csv.DictReader(f)}
    with open(os.path.join(AOP, "logs", "batch_v5_runs.csv"), encoding="utf-8") as f:
        done = {r["name"] for r in csv.DictReader(f) if r["status"] == "ok"} & only
    if not done:
        # 빈 metadata_v5b.csv가 생기면 노트북의 USE_V5B가 켜지므로 아무것도 만들지 않는다
        print("실행이 끝난 v5b·v5c 시나리오가 없음 → 아무 파일도 만들지 않음")
        return 0
    print(f"실행이 끝난 v5b·v5c 시나리오 {len(done)}개 / 계획 {len(only)}개")
    cfg = dict(sources=sources, only=only, exclude=EXCLUDE, split_ref=False, late_normal=LATE_NORMAL,
               out_runs=os.path.join(V.OUT, "runs_v5b"), out_contest=os.path.join(V.OUT, "contest_format_v5b"),
               out_meta=os.path.join(V.OUT, "metadata_v5b.csv"), out_logs=os.path.join(V.OUT, "logs_v5b"), tag="v5b")
    meta, bad = V.process(cfg)

    rows = []
    for m in meta:
        parent = m["file"][len("NORMAL_pre_"):] if m["file"].startswith("NORMAL_pre_") else m["file"]
        cut = V.CUT_RE.search(parent)
        d = int(cut[1]) if cut else 0
        split = "test" if d == TEST_D else "train"
        grp = ("late_normal" if m["label"] == "NORMAL" else "late") if d else "startA"
        rows.append([m["file"], split, m["label"], grp, "v5c" if parent.endswith("_r06") else "v5b"])
    with open(OUT_SPLIT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["file", "split", "label", "grp", "source"])
        w.writerows(rows)
    n = {s: sum(r[1] == s for r in rows) for s in ("train", "test")}
    print(f"split_v5b.csv: {len(rows)}개 (train {n['train']}, test {n['test']}; test = d{TEST_D} 위상)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
