#!/bin/bash
# 테스트 3: MANUAL 전환(a), TCS 반응(b), 사전조작 정상(c), Malfunction #38(d), IC 로 고장 소거(e)
# 모든 구간은 freeze → ic 2 로 시작. 로그는 한 파일에 이어지고 KCNTOMS 감소로 구간을 나눈다.
# 구간 순서: A1 A2 A3 A4 C B D E   (구간 이름·시각은 logs/test3_*.log 에 기록)
# 사용: bash scripts/run_test3.sh
set -u
AOP="$(cd "$(dirname "$0")/.." && pwd)"
SIM="$HOME/FastCNS_RL/cc/ihs/dev/server2/simulator"
UDP="python3 $AOP/scripts/cns_udp.py"
STAMP=$(date +%Y%m%d_%H%M)
LOG="$AOP/logs/test3_$STAMP.log"
OUTNAME="TEST_test3_r01"
PAT='bihs_main|RtScheduler|ParamLogger|HSIL|AlarmList|DCSSendComm|DCSReadComm|MMI'
exec > >(tee -a "$LOG") 2>&1

say() { echo "[$(date +%T)] $*"; }
cns_pids() { ps -u "$USER" -o pid=,cmd= | grep -P "$PAT" | grep -v grep | grep -v xterm | awk '{print $1}' | sort; }
seg() { $UDP freeze; sleep 2; $UDP ic 2; sleep 3; say "SEG $1 시작 (Freeze, IC 2 로드됨)"; }
end_seg() { $UDP freeze; sleep 3; say "SEG $1 끝"; }

say "=== 테스트 3 시작 ==="
if [ -n "$(cns_pids)" ]; then say "ABORT: CNS 프로세스가 이미 돌고 있음"; ps -u "$USER" -o pid,etime,cmd | grep -P "$PAT" | grep -v grep; exit 1; fi
if [ -e "$SIM/PARAMLOG.log" ]; then say "ABORT: $SIM/PARAMLOG.log 가 이미 있음"; exit 1; fi
if [ -e "$AOP/raw/$OUTNAME.log" ]; then say "ABORT: raw/$OUTNAME.log 가 이미 있음"; exit 1; fi
cd "$SIM" || exit 1
if ! cmp -s ParameterLogGroupList.dat "$AOP/lists/log_vars_v1.dat"; then
  say "ABORT: ParameterLogGroupList.dat 가 log_vars_v1 과 다름"; exit 1
fi

say "startA"
./startA > "$AOP/logs/startA_test3_$STAMP.log" 2>&1
sleep 15
STARTED=$(cns_pids)
say "CNS 프로세스: $(echo $STARTED | wc -w)개"
if ! ss -lun | grep -q ':7002 '; then say "ABORT: UDP 7002 가 열리지 않음 (CNS 는 켜둔 상태, 수동 확인 필요)"; exit 2; fi

# A1: 모드 변수 직접 쓰기 (덮어써질 것으로 예상)
seg A1
$UDP set KPORVM 1; $UDP set KLDM 1; sleep 1
$UDP run; sleep 10
$UDP set BPORV 0.05; $UDP set BHTV 0.80; say "A1 t≈10 SET BPORV/BHTV"
sleep 60; end_seg A1

# A2: 스위치 쓰기 (강의 방식)
seg A2
$UDP set KSWO115 1; $UDP set KSWO228 1; sleep 1
$UDP run; sleep 10
$UDP set BPORV 0.05; $UDP set BHTV 0.80; say "A2 t≈10 SET BPORV/BHTV"
sleep 60; end_seg A2

# A3: PORV 를 Malfunction #15 로 (사전 조작 없음)
seg A3
$UDP malf 15 5 10; sleep 1
$UDP run; sleep 70; end_seg A3

# A4: Malfunction #57(제어밸브 고착) + SET BHTV
seg A4
$UDP malf 57 1 5; sleep 1
$UDP run; sleep 10
$UDP set BHTV 0.80; say "A4 t≈10 SET BHTV"
sleep 60; end_seg A4

# C: 사전 조작만 한 정상 운전 480초 (2b 와 비교)
seg C
$UDP set KSWO115 1; $UDP set KSWO228 1; sleep 1
$UDP run; sleep 480; end_seg C

# B: TCS s=10 → BHTV = 0.87*(1-0.10) = 0.783, t=60
seg B
$UDP set KSWO115 1; $UDP set KSWO228 1; sleep 1
$UDP run; sleep 60
$UDP set BHTV 0.783; say "B t≈60 SET BHTV=0.783 (s=10)"
sleep 240; end_seg B

# D: Malfunction #38 강도 50 delay 90 (사전 조작 없음), 주입 후 300초
seg D
$UDP malf 38 50 90; sleep 1
$UDP run; say "D Run (malf 38 예상 발동 t≈89.8)"
sleep 390; end_seg D

# E: IC 2 로 다시 불러와 고장이 지워지는지 (2b 0~150초와 비교)
seg E
$UDP run; sleep 150; end_seg E

NOW=$(cns_pids)
EXTRA=$(comm -13 <(echo "$STARTED") <(echo "$NOW"))
if [ -n "$EXTRA" ]; then
  say "ABORT: startA 이후 새 CNS 프로세스가 생김. stopA 하지 않음: $EXTRA"; exit 3
fi
cp action.log "$AOP/logs/test3_action_$STAMP.log"
say "stopA"
./stopA > "$AOP/logs/stopA_test3_$STAMP.log" 2>&1
sleep 2
say "stopA 후 CNS 프로세스: $(cns_pids | wc -w)개"
mv PARAMLOG.log "$AOP/raw/$OUTNAME.log" && say "PARAMLOG.log → raw/$OUTNAME.log"
ls PARAMLOG.2* 2>/dev/null && say "주의: 분할 파일이 생김(위 목록)"
say "=== 테스트 3 끝 ==="
