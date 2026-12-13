#!/usr/bin/env python3
"""train/val/test 분할: v2 + v3 + v4 + v5 + v5b + v1 → data/split_all.csv (열: file, split, ver, label, reason)

원칙
- v2 91개는 data/split_v2.csv 그대로 둔다(train 58 / val 23 / test 10).
  test 10개는 기준선(391pt)과 비교하려고 고정한다. 새 데이터는 test 에 넣지 않는다.
- v3·v4 는 새 상황마다 "train 에서 가르칠 run" 과 "val 에서 잴 run" 을 나눈다. 같은 run 은 한 곳에만 둔다.
- v5·v5b(v5c 포함)는 팀원(psh)의 후처리 결과(add/data/aop_v5/, add/scripts/make_metadata_v5*.py)를 쓴다.
  팀원 분할(split_v5.csv, split_v5b.csv)의 train 은 train, test 는 late 로 둔다.
  val 30개와 test(v2 10개)는 바꾸지 않는다. v5b 중 기존 val·test 와 거의 같은 AXBD 4개는
  팀원 후처리에서 이미 빠져 있다(add/data/aop_v5/logs_v5b/excluded_v5b.csv).
- v1(snapshot1 = ic1에서 시작한 v2와 같은 시나리오, preprocess/make_v1.py가 data/에 복사, 이름 끝 _ic1)은 v2 짝의 분할을 따른다
  (같은 시나리오가 학습과 시험에 함께 들어가지 않게). v2 짝이 val → val_ic1(12/11 계획 9-f), test → test(ic1 고장 시험, 12/10 계획 6),
  v2 짝이 train → train_ic1, NORMAL_r01_ic1 → exclude(NORMAL_long900_r01_ic1과 같은 ic1 정상 궤적).
- split 값
    train   : 학습
    val     : early stopping, 확정 규칙 선택, 실험 비교
    val_ic1 : v2 짝이 val인 v1 고장 22개. 실험 비교에 쓴다(early stopping에는 안 씀)
    test    : 마지막에 한 번 채점(v2 10개 + v1 ic1 고장 10개. 노트북은 late·extra와 함께 채점한다)
    train_ic1 : v2 짝이 train인 v1. 기본은 학습에 안 쓰고, train.ipynb 설정 TRAIN_IC1 = True일 때만 학습
    late    : 기록이 늦게 시작한 held-out(v5 d900, v5b d2000 위상). 학습·선택에 쓰지 않고 따로 채점만 한다
    extra   : 따로 점검만 한다(ic1 정상 900초). train.ipynb 설정 TRAIN_IC1_NORMAL > 0이면 학습에도 씀
    val_hard: 어려운 val(계획 11). v6 28개 + v7 V 12개. 모델을 고를 때 tools/score_hard.py로 채점한다(학습·멈춤에는 안 씀)
    sealed  : 봉인 시험(v7 T 8개). 노트북은 읽지 않는다. 마지막에 두 모델만 한 번 채점
    exclude : 쓰지 않는다
- v7(계획 11, scenarios_plan_v7.csv의 note 'v7 A/B/C/V/T'): A·B·C → train, V → val_hard, T → sealed.
  NORMAL_long2400_r07_ic1_t900(v6 ic1 정상 900~1790행 조각) → train
- v6: 고장 25 + 수동 전환 정상 2 + ic1 정상 마지막 조각 _o1791 → val_hard. 전체 기록과 _o900·_o1350은 t900과 겹치므로 exclude

사용 (저장소 맨 위에서): python preprocess/make_split.py
"""
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
ADD_V5 = os.path.join(ROOT, "add", "data", "aop_v5")
META_DIR = {"v5": ADD_V5, "v5b": ADD_V5}   # 버전별 metadata 폴더. 여기에 없는 버전은 data/

R_SWITCH_TR = "수동 전환만 있는 정상(60초 전환). 같은 상황의 150초 전환(v4)은 val"
R_SWITCH_VA = "수동 전환만 있는 정상(150초 전환). 전환 직후 오경보 점검. 같은 상황의 60초 전환(v3)은 train"
R_LATE_TR = "기록 시작이 늦은 고장(_d300). 늦은 상태에서의 고장을 학습"
R_LATE_VA = "기록 시작이 늦은 고장(_d300). 현재 모델이 놓친 run이라 개선 여부를 잼"
R_PRE_TR = "고장과 수동 전환 간격이 다른 run(_p000·_p030·_p040)"
R_WEAK_TR = "약한 고장 보강(같은 강도, 다른 주입 시각)"

V3 = {
    "NORMAL_long1500_r01": ("train", "startA 정상 1500초. 600초 뒤 상태를 학습(현재 모델은 약 1160초에 TCS 오경보)"),
    "NORMAL_pPORV060_r01": ("train", R_SWITCH_TR),
    "NORMAL_pTBN060_r01": ("train", R_SWITCH_TR),
    "AXBD_s005_i097_r01_d300": ("train", R_LATE_TR),
    "LTDN_s003_i128_r01_d300": ("train", R_LATE_TR),
    "POSRV_s0.03_i140_r01_d300": ("train", R_LATE_TR),
    "LTHX_s002_i110_r01_d300": ("val", R_LATE_VA),
    "TCS_s005_i075_r01_d300": ("val", R_LATE_VA),
    "POSRV_s0.02_i175_r03_p000": ("train", R_PRE_TR),
    "POSRV_s0.1_i090_r02_p030": ("train", R_PRE_TR),
    "TCS_s010_i110_r02_p030": ("train", R_PRE_TR),
    "TCS_s040_i100_r02_p040": ("train", R_PRE_TR),
    "POSRV_s0.5_i120_r02_p060": ("val", "주입 9초 뒤 트립하는 강한 POSRV. v2에서 빨리 트립하는 POSRV 3개는 모두 train이라 "
                                        "val에서 잰 적이 없음. 15초 확정 규칙으로는 못 잡는 경우를 드러냄"),
    "TCS_s003_i150_r03_p000": ("val", "Run 전에 수동 전환한 TCS. 같은 방식의 POSRV(p000)는 train"),
    "AXBD_s001_i072_r02": ("train", R_WEAK_TR),
    "AXBD_s002_i140_r02": ("train", R_WEAK_TR),
    "AXBD_s004_i178_r02": ("train", R_WEAK_TR),
    "LTDN_s001_i168_r02": ("train", R_WEAK_TR),
    "LTDN_s002_i150_r02": ("train", R_WEAK_TR),
    "LTDN_s004_i066_r02": ("train", R_WEAK_TR),
    "LTDN_s005_i104_r01": ("train", R_WEAK_TR),
    "LTHX_s001_i159_r02": ("train", R_WEAK_TR),
    "LTHX_s002_i139_r02": ("train", R_WEAK_TR),
    "POSRV_s0.005_i061_r02": ("train", R_WEAK_TR),
    "POSRV_s0.01_i097_r02": ("train", R_WEAK_TR),
    "TCS_s001_i176_r03": ("train", R_WEAK_TR),
    "TCS_s002_i150_r02": ("train", R_WEAK_TR),
    "NORMAL_long900_r01_ic1": ("extra", "snapshot1(UDP ic 2)에서 시작한 정상. 평가는 startA에서 시작하므로 학습·규칙 선택에서 빼고 "
                                        "다른 초기조건 오경보 점검에만 씀"),
    "NORMAL_r01_snap0": ("exclude", "snapshot0은 공기 추출 펌프가 꺼진 채 저장된 상태라 복수기 진공을 잃고 106.6초에 트립. 정상 데이터 아님"),
}
SLICE = ("exclude", "NORMAL_long1500_r01(train)의 조각이라 학습 행과 겹침. long1500을 val로 옮길 때만 씀")
V4 = {  # 팀원 제안(aop_v4/SCENARIOS_V4.md) 그대로
    "NORMAL_pPORV150_r01": ("val", R_SWITCH_VA),
    "NORMAL_pTBN150_r01": ("val", R_SWITCH_VA),
    "AXBD_s003_i163_r03": ("train", "약한 AXBD s003 보강. v2의 s003 두 개는 모두 val이라 train에 없었음"),
    "AXBD_s006_i131_r02": ("val", "AXBD s006. v2의 s006은 test에만 있어서 val에서 잴 run이 필요"),
}


R_TEAM = {"train": ("train", "기록 시작이 늦은 고장·정상(팀원 분할 train)"),
          "test": ("late", "기록 시작이 늦은 고장·정상(팀원 분할 test). test(v2 10개)는 고정이라 late 로 따로 채점")}


def assign(ver, rules):
    m = pd.read_csv(os.path.join(DATA, f"metadata_{ver}.csv"), usecols=["file", "label"])
    rows, unknown = [], []
    for f, lab in zip(m.file, m.label):
        if f in rules:
            sp, why = rules[f]
        elif f.startswith("NORMAL_long1500_r01_o"):
            sp, why = SLICE
        else:
            unknown.append(f)
            continue
        rows.append(dict(file=f, split=sp, ver=ver, label=lab, reason=why))
    stale = set(rules) - set(m.file)
    if unknown or stale:
        sys.exit(f"{ver}: 규칙 없는 run {unknown}, metadata에 없는 규칙 {sorted(stale)}")
    return rows


def assign_team(ver):
    # 팀원 분할(split_{ver}.csv)을 따른다: train → train, test → late
    d = META_DIR[ver]
    m = pd.read_csv(os.path.join(d, f"metadata_{ver}.csv"), usecols=["file", "label"])
    sp = pd.read_csv(os.path.join(d, f"split_{ver}.csv"), usecols=["file", "split"]).set_index("file").split
    rows, bad = [], []
    for f, lab in zip(m.file, m.label):
        if sp.get(f) not in R_TEAM:
            bad.append((f, sp.get(f)))
            continue
        s, why = R_TEAM[sp[f]]
        rows.append(dict(file=f, split=s, ver=ver, label=lab, reason=why))
    stale = set(sp.index) - set(m.file)
    if bad or stale:
        sys.exit(f"{ver}: 분할 없는(또는 모르는) run {bad}, metadata에 없는 분할 {sorted(stale)}")
    return rows


def assign_v1():
    # v1(이름 끝 _ic1)은 v2 짝의 분할을 따른다: val → val_ic1, test → test, train → train_ic1
    m = pd.read_csv(os.path.join(DATA, "metadata_v1.csv"), usecols=["file", "label"])
    v2 = pd.read_csv(os.path.join(DATA, "split_v2.csv")).set_index("file").split
    rows = []
    for f, lab in zip(m.file, m.label):
        twin = f[:-len("_ic1")]
        if f == "NORMAL_r01_ic1":
            sp, why = "exclude", "v1 정상(snapshot1, 478초). NORMAL_long900_r01_ic1(extra)과 같은 궤적이라 쓰지 않음"
        elif v2[twin] == "val":
            sp, why = "val_ic1", f"ic1(snapshot1)에서 시작한 고장. v2 짝 {twin}이 val이라 ic1 val로 둠(계획 9-f)"
        elif v2[twin] == "test":
            sp, why = "test", f"ic1(snapshot1)에서 시작한 고장. v2 짝 {twin}이 {v2[twin]}라 ic1 고장 시험으로 둠"
        else:
            sp, why = "train_ic1", f"ic1(snapshot1)에서 시작한 고장. v2 짝 {twin}이 train. TRAIN_IC1 = True일 때만 학습"
        rows.append(dict(file=f, split=sp, ver="v1", label=lab, reason=why))
    return rows


def assign_v6_v7():
    rows = []
    m6 = pd.read_csv(os.path.join(DATA, "metadata_v6.csv"), usecols=["file", "label"])
    for f, lab in zip(m6.file, m6.label):
        if f in ("NORMAL_long2400_r07_ic1", "NORMAL_long2400_r07_ic1_o900", "NORMAL_long2400_r07_ic1_o1350"):
            sp, why = "exclude", "v6 ic1 정상 중 900~1790행과 겹침(v7 _t900으로 학습)"
        else:
            sp, why = "val_hard", "v6: 어려운 val(계획 11). 약점을 보고 v7을 설계했으므로 최종 성적으로는 안 씀"
        rows.append(dict(file=f, split=sp, ver="v6", label=lab, reason=why))
    m7 = pd.read_csv(os.path.join(DATA, "metadata_v7.csv"), usecols=["file", "label"])
    plan = pd.read_csv(os.path.join(ROOT, "aop_v7", "scenarios_plan_v7.csv")).set_index("name").note.str.split().str[1]
    SP = {"A": "train", "B": "train", "C": "train", "V": "val_hard", "T": "sealed"}
    for f, lab in zip(m7.file, m7.label):
        g = "A" if f == "NORMAL_long2400_r07_ic1_t900" else plan[f]
        why = "v6 ic1 정상 900~1790행 조각(약점 2, A와 짝)" if f.endswith("_t900") else f"v7 {g}(계획 11)"
        rows.append(dict(file=f, split=SP[g], ver="v7", label=lab, reason=why))
    return rows


def main():
    v2 = pd.read_csv(os.path.join(DATA, "split_v2.csv"))
    rows = [dict(file=f, split=s, ver="v2", label=lab, reason="v2 분할 그대로")
            for f, s, lab in zip(v2.file, v2.split, v2.label)]
    rows += assign("v3", V3) + assign("v4", V4) + assign_team("v5") + assign_team("v5b") + assign_v1() + assign_v6_v7()
    out = pd.DataFrame(rows)
    if out.file.duplicated().any():
        sys.exit(f"이름 중복: {out.file[out.file.duplicated()].tolist()}")
    path = os.path.join(DATA, "split_all.csv")
    out.to_csv(path, index=False, lineterminator="\n", encoding="utf-8-sig")  # BOM: Excel에서 한글이 깨지지 않게
    print(f"{os.path.relpath(path, ROOT)}: {len(out)}행")
    order = ["train", "val", "val_ic1", "test", "late", "extra", "train_ic1", "val_hard", "sealed", "exclude"]
    print(pd.crosstab(out.label, out.split, margins=True).reindex(columns=order + ["All"], fill_value=0))
    print(pd.crosstab(out.ver, out.split, margins=True).reindex(columns=order + ["All"], fill_value=0))


if __name__ == "__main__":
    main()
