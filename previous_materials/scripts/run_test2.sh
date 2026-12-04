#!/bin/bash
# 테스트 2: 기록 변수 v1 + IC 교차 확인(ic 3) + 같은 실행 안에서 IC 재로드 + ic 2 480초 정상 운전
# 사용: bash scripts/run_test2.sh   (aop_data 폴더 어디서든)
set -u
AOP="$(cd "$(dirname "$0")/.." && pwd)"
SIM="$HOME/FastCNS_RL/cc/ihs/dev/server2/simulator"
UDP="python3 $AOP/scripts/cns_udp.py"
STAMP=$(date +%Y%m%d_%H%M)
LOG="$AOP/logs/test2_$STAMP.log"
OUTNAME="TEST_normal_ic3-ic2_480s_r01"
PAT='bihs_main|RtScheduler|ParamLogger|HSIL|AlarmList|DCSSendComm|DCSReadComm|MMI'
exec > >(tee -a "$LOG") 2>&1

say() { echo "[$(date +%T)] $*"; }
cns_pids() { ps -u "$USER" -o pid=,cmd= | grep -P "$PAT" | grep -v grep | grep -v xterm | awk '{print $1}' | sort; }

say "=== 테스트 2 시작 ==="
# 0. 사전 확인
if [ -n "$(cns_pids)" ]; then say "ABORT: CNS 프로세스가 이미 돌고 있음"; ps -u "$USER" -o pid,etime,cmd | grep -P "$PAT" | grep -v grep; exit 1; fi
if [ -e "$SIM/PARAMLOG.log" ]; then say "ABORT: $SIM/PARAMLOG.log 가 이미 있음 (먼저 옮길 것)"; exit 1; fi
if [ -e "$AOP/raw/$OUTNAME.log" ]; then say "ABORT: raw/$OUTNAME.log 가 이미 있음"; exit 1; fi

# 1. 기록 변수 목록 교체 (현재 파일 백업 확인)
cd "$SIM" || exit 1
if ! cmp -s ParameterLogGroupList.dat "$AOP/backup/ParameterLogGroupList.dat.test_20261127"; then
  cp -p ParameterLogGroupList.dat "$AOP/backup/ParameterLogGroupList.dat.before_test2_$STAMP"
  say "현재 목록을 backup/ParameterLogGroupList.dat.before_test2_$STAMP 로 백업"
else
  say "현재 목록은 backup/...test_20261127 과 동일 (백업 있음)"
fi
cp "$AOP/lists/log_vars_v1.dat" ParameterLogGroupList.dat
say "ParameterLogGroupList.dat ← lists/log_vars_v1.dat ($(wc -l < ParameterLogGroupList.dat)개)"
wc -l < action.log > "$AOP/logs/test2_action_lines_before.txt"

# 2. startA
say "startA"
./startA > "$AOP/logs/startA_test2_$STAMP.log" 2>&1
sleep 15
STARTED=$(cns_pids)
say "CNS 프로세스: $(echo $STARTED | wc -w)개"
ps -u "$USER" -o pid,etime,cmd | grep -P "$PAT" | grep -v grep | grep -v xterm
if ! ss -lun | grep -q ':7002 '; then say "ABORT: UDP 7002 가 열리지 않음 (CNS 는 켜둔 상태, 수동 확인 필요)"; exit 2; fi

# 3. IC 교차 확인: ic 3 (snapshot2 = 90%) 30초
$UDP freeze; sleep 2
$UDP ic 3;   sleep 3
$UDP run
say "ic 3 Run 30초"
sleep 30
$UDP freeze; sleep 3
cp PARAMLOG.log "$AOP/logs/test2_PARAMLOG_after_ic3.copy" 2>/dev/null && say "ic 3 구간 로그 사본 저장 ($(wc -l < PARAMLOG.log)줄)"

# 4. 같은 실행 안에서 ic 2 (snapshot1 = 100%) 재로드 후 480초
$UDP ic 2; sleep 3
$UDP run
say "ic 2 Run 480초"
sleep 480
$UDP freeze; sleep 3

# 5. stopA 전 확인: startA 로 띄운 프로세스 외에 다른 것이 없는지
NOW=$(cns_pids)
EXTRA=$(comm -13 <(echo "$STARTED") <(echo "$NOW"))
if [ -n "$EXTRA" ]; then
  say "ABORT: startA 이후 새 CNS 프로세스가 생김 (팀원 사용 가능성). stopA 하지 않음: $EXTRA"; exit 3
fi
say "stopA"
./stopA > "$AOP/logs/stopA_test2_$STAMP.log" 2>&1
sleep 2
say "stopA 후 CNS 프로세스: $(cns_pids | wc -w)개"

# 6. 로그 이동
tail -n +"$(( $(cat "$AOP/logs/test2_action_lines_before.txt") + 1 ))" action.log > "$AOP/logs/test2_action_log_new.txt"
mv PARAMLOG.log "$AOP/raw/$OUTNAME.log" && say "PARAMLOG.log → raw/$OUTNAME.log"
ls PARAMLOG.2* 2>/dev/null && say "주의: 분할 파일이 생김(위 목록)"
say "=== 테스트 2 끝 ==="
