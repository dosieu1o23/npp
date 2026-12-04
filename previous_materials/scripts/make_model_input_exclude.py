#!/usr/bin/env python3
"""기록 변수 v1(984개) 중 모델 입력에서 뺄 변수(exclude)와 팀 검토가 필요한 변수(review)를 분류한다.

원칙 [팀 결정, 2026-11-27]: 모델 입력은 "실제 발전소에서 측정 가능한 변수"만 쓴다. 기록은 모두 유지한다.
분류(category):
  status       시간·상태·시뮬레이터 제어 변수
  preop        사전 조작(MANUAL 전환) 흔적. 평가 데이터의 사전 조작 여부를 모름
  malf         malfunction 을 직접 나타내는 변수(고장 계산식에 강도가 바로 들어감, 또는 고장 전용 변수)
  run_varying  같은 조건인데 실행마다 값이 다름(테스트 2 vs 2b, 3C vs 2b)
  dummy        DUMMY / NOT USED / 설명 없음
  internal     모델 내부 계산값(엔탈피, 질량, 적분기, 이전값, 제어기 오차, 중성자·제논 등 측정 불가)
목록에 없는 변수는 keep(모델 입력 후보)이다.
decision: exclude(입력에서 뺌) / review(측정 가능성이 애매하거나 쓰면 문제가 될 수 있어 팀이 정함)

사용: python3 scripts/make_model_input_exclude.py  → lists/model_input_exclude_v1.tsv
"""
import csv
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
AOP = os.path.dirname(HERE)
INFO = os.path.join(AOP, "lists", "log_vars_v1_info.tsv")
OUT = os.path.join(AOP, "lists", "model_input_exclude_v1.tsv")

# (category, decision, reason) 를 이름별로 직접 지정. 규칙보다 우선한다.
M = {}


def put(names, cat, dec, reason):
    for n in names.split():
        M[n] = (cat, dec, reason)


# ---- 시간·상태
put("KCNTOMS KFZRUN KTIMSC TDELTA TIMSIM TDTOLD TDELTAM DELTAT", "status", "exclude",
    "시뮬레이터 시간·Run/Freeze·time step. 평가 CSV에는 시간 열이 없음")
put("KRXTRIP KTBTRIP", "status", "exclude",
    "트립 신호. 평가가 트립에서 끝나므로 종료 표시로만 쓴다(5-1)")
# ---- 사전 조작 흔적 (테스트 3 C)
put("KSWO115 KPORVM KLAMPO110", "preop", "exclude",
    "PORV MANUAL 전환 흔적(테스트 3 C에서 사전 조작 여부만으로 처음부터 값이 다름)")
put("KLDM KLAMPO250", "preop", "exclude",
    "터빈 부하 제어 MANUAL 전환 흔적(테스트 3 C)")
put("KLJ13 KLJ38", "preop", "exclude",
    "PORV / MW ACTUAL AUTO-MANUAL 선택 변수(사전 조작 관련 모드 변수, 소스에서 경로 주석 처리)")
# ---- malfunction 직접 변수 (cvcsyd_norlsd.f 등)
put("KMALFU", "malf", "exclude", "malfunction 상태 배열 첫 칸. 시뮬레이터 강사 기능")
put("WNETCH", "malf", "exclude",
    "순 충전유량 = WCHGNO + .. - WCHGNO*KMALFU(38)% (cvcsyd_norlsd.f:743). #38 누설을 바로 보여 주는 내부 수지값, 실제 계측기 없음 [팀 결정]")
put("WNETLD", "malf", "exclude",
    "순 유출유량 = RWPLHX*(1-KMALFU(37)%) (cvcsyd_norlsd.f:379). #37 누설을 바로 보여 주는 내부값")
put("PSGWM PTINWM", "malf", "exclude", "'WITHOUT MALFUNCTION' 압력. 고장을 뺀 가상값")
put("TRBUNC", "malf", "exclude", "제어봉 malfunction 시간 카운터")
put("KELECF", "malf", "exclude", "전기 계통 malfunction 플래그")
put("WMLOCA WCSLOC QCSLOC TCVLOC WSGLEAK", "malf", "exclude",
    "LOCA/누설 유량·엔탈피·경과시간 등 고장 전용 계산값. 실제로는 직접 측정 불가")
# ---- 실행마다 흔들림
put("PNCGAS PCOND PVAC ZINST107", "run_varying", "exclude",
    "복수기 압력·진공·비응축가스: 같은 조건에서도 실행마다 값이 다름(테스트 2 vs 2b)")
put("TCIRCD", "run_varying", "exclude", "제어봉 스텝 타이머: 실행마다 위상이 다름")
put("KLAMPO253", "run_varying", "exclude", "깜빡이는 경보(BANK D FULL ROD WITHDRAWN): 실행마다 위상이 다름")
# ---- 내부 계산값: 노심 물리
put("DENEUO DNEUTR DECH DECH1 SIGMAA CIOD CXENON CXENOR CIODMPC CXEMPCM QTHNOR QPRONOR QPROLD CRETIV VOID UCOOL UFUELM",
    "internal", "exclude", "노심 모델 내부값(지발중성자, 붕괴열, 단면적, 제논·요오드, 반응도, 기포율, 노심 평균·연료 온도): 직접 측정 불가")
put("ZINST8 ZINST9 ZINST10 ZINST11", "internal", "exclude",
    "CNS 계기 패널에는 있지만 실제로는 측정 불가(연료 온도, 순 반응도, 요오드·제논 농도)")
put("XPIRM XPSRM", "internal", "exclude", "IRM/SRM 출력의 지수부(내부 표현). 출력은 ZINST2/3 으로 기록")
put("CSURDPM", "internal", "exclude", "필터 시간상수 파라미터")
put("DNBMRG", "internal", "review", "DNB 여유: 실제로는 노심 감시계통이 계산해서 표시하지만 CNS 계산식과 같다는 보장이 없음")
# ---- 내부 계산값: 붕소
put("CBINTR CBVOLM CBRWIN CBSMIN CBKAERI CBACCT DRADRE CBV243 CBFV611 CBFV612 CBRHR CBSISH CBSISC CBCVCS",
    "internal", "exclude", "배관·적분용 붕소 농도 계산값: 온라인 측정 불가")
put("CBVCT CBRWST CBSUMP", "internal", "review", "탱크 붕소 농도: 실제로는 시료 분석(지연·저빈도). 실시간 입력으로는 애매함")
# ---- 내부 계산값: 제어기 내부(적분기, 이전값, 오차, PI 출력)
put("PPRZCI PPRZCO PPRZLP ZSGLEI ZSGLER ZSGLS BDMPER BDMPIE BIDEV FEICDP FEIFWP FEIHDP PLDBINT FAINTG QLRINTG WAWIER BFWBYI",
    "internal", "exclude", "제어기 적분기·오차·lastpass 값(내부 신호)")
put("UERRI QLERR QLRERR FERR FAERR FDEV QLDEV BFDEV BLDEV BDEV WSTMFWE DFFSGL DFFFW",
    "internal", "exclude", "제어기 오차·편차 신호(내부 계산)")
put("PWRHFX PSGLP UAVLMO ZHDTKL TMPOMS", "internal", "exclude", "이전 스텝 값(lastpass/old)·임시 변수")
put("BFV122I BPV145I BFWMAI BFWBYP", "internal", "review",
    "PI 제어기 출력(밸브 개도 요구 신호): DCS 에는 보이지만 밸브 개도 변수와 중복")
put("CVRDC TRDSEL KRDSELM KMOVBNK", "internal", "exclude", "제어봉 구동 제어기 내부 변수·선택 카운터")
put("KOILTM KTLOVS KTSIS KTLOVSC KTSISC KPRHFT KBNETM KTHV1 KTLV459 CNTFW", "internal", "exclude",
    "시퀀스·지연 타이머(내부 카운터)")
put("RKCMV RKFMV", "internal", "exclude", "유동 저항 계수")
put("ZSGNOR1 ZSGNOR2 ZSGNOR3 ZPRZNO UNORDT QLOAD", "internal", "exclude",
    "0~1 정규화 값: 같은 물리량의 계측값(ZSGN*, ZPRZ, UMAXDT, QNET)과 중복")
put("WHPSRQA WHPSRQB", "internal", "exclude", "요구 추기 증기유량(내부 계산)")
put("BHV14 WHV14", "internal", "exclude", "가상(VIRTUAL) 밸브와 그 유량")
put("WSURGE", "internal", "exclude", "가압기 밀림관 유량: 실제 계측기 없음")
# ---- 내부 계산값: 격납건물 모델
put("ECVAG ECVSG ECVWL HCVWL PCVRT UCVRG UCVRL YCVHG YCVH2 YCVRR ZCVLP PCVSG", "internal", "exclude",
    "격납건물 모델 내부 상태(질량, 엔탈피, 상별 온도, 분압 등). 계측값은 PCTMT, UCTMT, HUCTMT, H2CONC, DCTMT")
put("YCVRAD", "internal", "review", "격납건물 방사선(패널 단위): DCTMT/ZINST22 와 중복 가능")
put("XPEINP XSEINP XPEOUT XSEOUT XPMBAL XSMBAL XPEBAL XSEBAL XPMINJ XSMINJ XPMOUT XSMOUT", "internal", "exclude",
    "SMABRE 질량·에너지 수지 검사값")
# ---- 측정이 애매한 유량
put("WPORV WPRZSV WPRTBL", "internal", "review",
    "가압기 방출 유량: 실제로는 유량계가 없고 음향 감시·PRT 온도/압력으로 간접 확인. 쓰면 POSRV 판별이 이 값에 크게 기댐")
put("WSPRCS1 WSPRCS2", "internal", "review", "루프별 살수 유량 분배: 합계(WSPRAY, ZINST66)만 계측")
put("WCMINI WAFW12 WAFW23 WFDW WHDTP", "internal", "review", "최소유량·연결관 유량·설명이 애매한 유량: 계측기 여부 불확실")
put("WAFWS1 WAFWS2 WAFWS3", "internal", "review", "AFW 유량 설정값(제어기 설정)")
# ---- 주입 대상 변수
put("BPORV", "inject_target", "review",
    "POSRV 주입 대상(PORV 개도). 실제로도 개도 지시는 측정 가능하지만, 평가에서 SET 값이 그대로 보이면 POSRV 가 이 한 변수로 판별됨")
put("BHTV", "inject_target", "review",
    "TCS 주입 대상(HP 터빈 제어밸브 개도). 측정 가능(ZINST104 와 같은 계열). 위와 같은 이유로 검토")


RULES = [  # (regex on desc, category, decision, reason) — 이름 지정이 없는 변수에만
    (re.compile(r"^\s*$|^X$|DUMMY|NOT USED"), "dummy", "exclude", "설명이 DUMMY/NOT USED/없음"),
    (re.compile(r"ENTHALP"), "internal", "exclude", "엔탈피(J/kg): 직접 측정 불가"),
    (re.compile(r"\bMASS\b|BATCH"), "internal", "exclude", "질량·배치량(내부 적산값): 직접 측정 불가"),
    (re.compile(r"INTEG"), "internal", "exclude", "적분기 출력(내부 신호)"),
]


def main():
    with open(INFO) as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    out = []
    for r in rows:
        n, desc = r["name"], (r["desc"] or "").strip()
        hit = M.get(n)
        if hit is None and r["group"] not in ("alarm", "lamp"):
            for rx, cat, dec, reason in RULES:
                if rx.search(desc.upper()):
                    hit = (cat, dec, reason)
                    break
        if hit:
            out.append([r["idx"], n, r["group"], hit[0], hit[1], hit[2], desc])
    missing = sorted(set(M) - {r["name"] for r in rows})
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["idx", "name", "group", "category", "decision", "reason", "desc"])
        w.writerows(out)
    from collections import Counter
    c = Counter((x[3], x[4]) for x in out)
    ex = sum(1 for x in out if x[4] == "exclude")
    rv = sum(1 for x in out if x[4] == "review")
    print(f"전체 {len(rows)}개 → exclude {ex}, review {rv}, keep {len(rows) - ex - rv}")
    for (cat, dec), k in sorted(c.items()):
        print(f"  {cat:13s} {dec:7s} {k}")
    if missing:
        print("v1 목록에 없는 이름(무시):", " ".join(missing))
    print("저장:", OUT)


if __name__ == "__main__":
    main()
