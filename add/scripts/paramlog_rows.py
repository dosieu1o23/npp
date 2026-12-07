#!/usr/bin/env python3
"""PARAMLOG 조각 파일을 행 단위로 읽는다(헤더가 없거나 중간에 헤더가 다시 나와도 됨).

일괄 실행에서는 시나리오마다 Freeze 상태에서 PARAMLOG.log 를 옮기므로, 두 번째 시나리오부터는
ParamLogger 가 헤더 없이 새 파일을 만든다(ParamLogger.C: 매 행 fopen("a+")). 3600행 분할 직후 파일에는
헤더가 두 번 들어간다. 그래서 변수 이름은 파일이 아니라 lists/log_vars_v1.dat 에서 가져온다.

rows(path, n_vars) → [(time_str, [str 값 ...]), ...]   (값 개수가 n_vars 가 아닌 행도 그대로 돌려줌)
"""
import os
import re

TIME_RE = re.compile(r"^\s*(\d+)\s*:\s*(\d+)\s*:\s*(\d+)\s*$")
NAME_TOKEN = re.compile(r"^[A-Z][A-Z0-9_]+$")
HERE = os.path.dirname(os.path.abspath(__file__))
V1 = os.path.join(os.path.dirname(HERE), "data", "lists", "log_vars_v1.dat")


def var_names(path=V1):
    with open(path) as f:
        return [ln.strip() for ln in f if ln.strip()]


def _is_header(ln):
    s = ln.strip()
    if not s:
        return False
    if "System Parameter" in s or "SIM_TIME" in s:
        return True
    return any(NAME_TOKEN.match(t) for t in s.split())


def rows_from_lines(lines):
    out, cur = [], None
    for ln in lines:
        m = TIME_RE.match(ln)
        if m:
            if cur is not None:
                out.append(cur)
            h, mi, s = map(int, m.groups())
            cur = (f"{h}:{mi:02d}:{s:02d}", [])
        elif cur is not None and not _is_header(ln):
            cur[1].extend(ln.split())
        elif _is_header(ln) and cur is not None:
            out.append(cur)
            cur = None
    if cur is not None:
        out.append(cur)
    return out


def rows(path):
    with open(path, errors="replace") as f:
        return rows_from_lines(f.read().splitlines())


def last_complete_row(path, n_vars, tail_bytes=60000):
    """실행 중인 파일의 마지막 완전한 행(값 n_vars 개). 없으면 None."""
    try:
        size = os.path.getsize(path)
    except OSError:
        return None
    with open(path, "rb") as f:
        f.seek(max(0, size - tail_bytes))
        txt = f.read().decode("ascii", "replace")
    lines = txt.splitlines()
    if size > tail_bytes:
        lines = lines[1:]  # 잘린 첫 줄 버림
    for t, vals in reversed(rows_from_lines(lines)):
        if len(vals) == n_vars:
            return t, vals
    return None


def first_complete_row(path, n_vars, head_bytes=60000):
    try:
        with open(path, "rb") as f:
            txt = f.read(head_bytes).decode("ascii", "replace")
    except OSError:
        return None
    for t, vals in rows_from_lines(txt.splitlines()):
        if len(vals) == n_vars:
            return t, vals
    return None
