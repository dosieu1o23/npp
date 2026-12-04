#!/bin/bash
# 테스트 2b: startA 직후 바로 ic 2 → 480초 정상 운전 (ic 3 없이). 테스트 2와 비교용.
# 사용: bash scripts/run_test2b.sh
set -u
AOP="$(cd "$(dirname "$0")/.." && pwd)"
SIM="$HOME/FastCNS_RL/cc/ihs/dev/server2/simulator"
UDP="python3 $AOP/scripts/cns_udp.py"
STAMP=$(date +%Y%m%d_%H%M)
LOG="$AOP/logs/test2b_$STAMP.log"
OUTNAME="TEST_normal_fresh-ic2_480s_r01"
PAT='bihs_main|RtScheduler|ParamLogger|HSIL|AlarmList|DCSSendComm|DCSReadComm|MMI'
exec > >(tee -a "$LOG") 2>&1

say() { echo "[$(date +%T)] $*"; }
cns_pids() { ps -u "$USER" -o pid=,cmd= | grep -P "$PAT" | grep -v grep | grep -v xterm | awk '{print $1}' | sort; }

say "=== 테스트 2b 시작 ==="
if [ -n "$(cns_pids)" ]; then say "ABORT: CNS 프로세스가 이미 돌고 있음"; ps -u "$USER" -o pid,etime,cmd | grep -P "$PAT" | grep -v grep; exit 1; fi
if [ -e "$SIM/PARAMLOG.log" ]; then say "ABORT: $SIM/PARAMLOG.log 가 이미 있음 (먼저 옮길 것)"; exit 1; fi
if [ -e "$AOP/raw/$OUTNAME.log" ]; then say "ABORT: raw/$OUTNAME.log 가 이미 있음"; exit 1; fi

cd "$SIM" || exit 1
if ! cmp -s ParameterLogGroupList.dat "$AOP/lists/log_vars_v1.dat"; then
  say "ABORT: ParameterLogGroupList.dat 가 lists/log_vars_v1.dat 와 다름 (변경하지 않고 중단)"; exit 1
fi
say "ParameterLogGroupList.dat = log_vars_v1 ($(wc -l < ParameterLogGroupList.dat)개) 확인"

say "startA"
./startA > "$AOP/logs/startA_test2b_$STAMP.log" 2>&1
sleep 15
STARTED=$(cns_pids)
say "CNS 프로세스: $(echo $STARTED | wc -w)개"
ps -u "$USER" -o pid,etime,cmd | grep -P "$PAT" | grep -v grep | grep -v xterm
if ! ss -lun | grep -q ':7002 '; then say "ABORT: UDP 7002 가 열리지 않음 (CNS 는 켜둔 상태, 수동 확인 필요)"; exit 2; fi

$UDP freeze; sleep 2
$UDP ic 2;   sleep 3
$UDP run
say "ic 2 Run 480초"
sleep 480
$UDP freeze; sleep 3

NOW=$(cns_pids)
EXTRA=$(comm -13 <(echo "$STARTED") <(echo "$NOW"))
if [ -n "$EXTRA" ]; then
  say "ABORT: startA 이후 새 CNS 프로세스가 생김 (팀원 사용 가능성). stopA 하지 않음: $EXTRA"; exit 3
fi
cp action.log "$AOP/logs/test2b_action_$STAMP.log"   # action.log 는 startA 때 새로 만들어지므로 통째로 복사
say "stopA"
./stopA > "$AOP/logs/stopA_test2b_$STAMP.log" 2>&1
sleep 2
say "stopA 후 CNS 프로세스: $(cns_pids | wc -w)개"

mv PARAMLOG.log "$AOP/raw/$OUTNAME.log" && say "PARAMLOG.log → raw/$OUTNAME.log"
ls PARAMLOG.2* 2>/dev/null && say "주의: 분할 파일이 생김(위 목록)"
say "=== 테스트 2b 끝 ==="
