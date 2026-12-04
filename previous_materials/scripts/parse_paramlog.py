#!/usr/bin/env python3
"""PARAMLOG.log (ParamLogger 형식) → CSV.

형식 (server2/src/ParamLogger.C):
  "System Parameter Logging Data" / 빈 줄 / "SIM_TIME" / 변수명(10개씩 줄바꿈) /
  이후 레코드마다 "h : m : s" 줄 + 값(10개씩 줄바꿈, 탭 구분).
출력 CSV 첫 열은 sim_time_str(h:m:s), 이후 변수 순서대로.

사용: python3 parse_paramlog.py IN.log OUT.csv
"""
import csv
import re
import sys

TIME_RE = re.compile(r"^\s*(\d+)\s*:\s*(\d+)\s*:\s*(\d+)\s*$")


def parse(path):
    with open(path, errors="replace") as f:
        lines = [ln.rstrip("\n") for ln in f]
    # 헤더: SIM_TIME 다음부터 첫 시간 줄 전까지가 변수명
    i = next(k for k, ln in enumerate(lines) if ln.strip() == "SIM_TIME")
    names, i = [], i + 1
    while i < len(lines) and not TIME_RE.match(lines[i]):
        names += lines[i].split()
        i += 1
    rows, cur = [], None
    for ln in lines[i:]:
        m = TIME_RE.match(ln)
        if m:
            if cur is not None:
                rows.append(cur)
            h, mi, s = map(int, m.groups())
            cur = [f"{h}:{mi:02d}:{s:02d}"]
        elif cur is not None and ln.strip():
            cur += ln.split()
    if cur is not None:
        rows.append(cur)
    return names, rows


def main(inp, out):
    names, rows = parse(inp)
    bad = [k for k, r in enumerate(rows) if len(r) != len(names) + 1]
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sim_time_str"] + names)
        w.writerows(rows)
    print(f"{len(names)} vars, {len(rows)} rows, rows with wrong length: {len(bad)}"
          + (f" (first idx {bad[:5]})" if bad else ""))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
