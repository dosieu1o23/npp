#!/usr/bin/env python3
"""train/val/test 분할: v2 + v3 + v4 → data/split_all.csv (열: file, split, ver, label, reason)

원칙
- v2 91개는 data/split_v2.csv 그대로 둔다(train 58 / val 23 / test 10).
  test 10개는 기준선(391pt)과 비교하려고 고정한다. 새 데이터는 test 에 넣지 않는다.
- v3·v4 는 새 상황마다 "train 에서 가르칠 run" 과 "val 에서 잴 run" 을 나눈다. 같은 run 은 한 곳에만 둔다.
- split 값
    train   : 학습
    val     : early stopping, 확정 규칙 선택, 실험 비교
    test    : 마지막에 한 번 채점
    extra   : 학습·규칙 선택에 쓰지 않고 따로 점검만 한다(평가와 다른 조건)
    exclude : 쓰지 않는다

사용 (저장소 맨 위에서): python preprocess/make_split.py
"""
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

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


def main():
    v2 = pd.read_csv(os.path.join(DATA, "split_v2.csv"))
    rows = [dict(file=f, split=s, ver="v2", label=lab, reason="v2 분할 그대로")
            for f, s, lab in zip(v2.file, v2.split, v2.label)]
    rows += assign("v3", V3) + assign("v4", V4)
    out = pd.DataFrame(rows)
    if out.file.duplicated().any():
        sys.exit(f"이름 중복: {out.file[out.file.duplicated()].tolist()}")
    path = os.path.join(DATA, "split_all.csv")
    out.to_csv(path, index=False, lineterminator="\n", encoding="utf-8-sig")  # BOM: Excel에서 한글이 깨지지 않게
    print(f"{os.path.relpath(path, ROOT)}: {len(out)}행")
    order = ["train", "val", "test", "extra", "exclude"]
    print(pd.crosstab(out.label, out.split, margins=True).reindex(columns=order + ["All"], fill_value=0))
    print(pd.crosstab(out.ver, out.split, margins=True).reindex(columns=order + ["All"], fill_value=0))


if __name__ == "__main__":
    main()
