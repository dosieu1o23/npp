#!/usr/bin/env python3
"""v1(snapshot1 = ic1에서 시작한 시나리오 90개)을 data/에 데이터 버전 v1로 추가한다.

- 원본: previous_materials/{runs, contest_format, metadata.csv}. 11/27~28 생산, 모두 ic_num = 2(snapshot1 100 %).
  v2는 같은 시나리오 계획(이름·강도·주입 시각)을 startA에서 다시 돌린 것이라 v1과 v2는 시작점만 다른 짝이다.
- v2와 이름이 같으므로 이름 끝에 '_ic1'을 붙인다(예: AXBD_s006_i086_r01 → AXBD_s006_i086_r01_ic1).
- 파일 내용은 바꾸지 않고 복사만 한다(git은 내용이 같은 파일을 한 번만 저장하므로 저장소 용량이 거의 늘지 않는다).
- 결과: data/runs_v1/, data/contest_format_v1/(answers.csv 포함), data/metadata_v1.csv
- 분할은 preprocess/make_split.py가 정한다(v2 짝의 분할을 따름).

사용 (저장소 맨 위에서): python preprocess/make_v1.py
"""
import os
import shutil

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "previous_materials")
DATA = os.path.join(ROOT, "data")
SUFFIX = "_ic1"


def main():
    meta = pd.read_csv(os.path.join(SRC, "metadata.csv"))
    assert (meta.ic_num == 2).all(), "v1은 모두 ic_num = 2(snapshot1)여야 함"
    new = {f: f + SUFFIX for f in meta.file}
    for sub, ver_sub in [("runs", "runs_v1"), ("contest_format", "contest_format_v1")]:
        os.makedirs(os.path.join(DATA, ver_sub), exist_ok=True)
        for f, g in new.items():
            shutil.copyfile(os.path.join(SRC, sub, f + ".csv"), os.path.join(DATA, ver_sub, g + ".csv"))
    ans = pd.read_csv(os.path.join(SRC, "contest_format", "answers.csv"), dtype=str, keep_default_na=False)
    assert set(ans.file) == {f + ".csv" for f in new}, "answers.csv와 metadata.csv의 run이 다름"
    ans["file"] = [new[f[:-4]] + ".csv" for f in ans.file]
    ans.to_csv(os.path.join(DATA, "contest_format_v1", "answers.csv"), index=False, lineterminator="\n")
    meta["file"] = meta.file.map(new)
    meta["raw"] = "previous_materials/" + meta.raw.astype(str)
    meta["note"] = ("v1(snapshot1에서 시작). 원래 이름 " + meta.file.str[:-len(SUFFIX)] + ". "
                    + meta.note.fillna("").astype(str)).str.rstrip(". ")
    meta.to_csv(os.path.join(DATA, "metadata_v1.csv"), index=False, lineterminator="\n")
    print(f"v1 {len(meta)}개 → data/runs_v1/, data/contest_format_v1/, data/metadata_v1.csv")
    print(meta.label.value_counts().to_dict())


if __name__ == "__main__":
    main()
