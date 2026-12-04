#!/bin/bash
# IC 비교 테스트: 평가 샘플(sample_NORMAL)의 초기 상태가 어느 초기 조건과 같은지 찾는다.
#   구간 0: startA 직후 상태 (IC를 불러오지 않음, power100.snp 추정) → Run 60초
#   구간 1..: 인자로 준 ic_num 마다 freeze → ic N → Run 60초   (ic_num = N → snapshot{N-1}.snap)
# 기본: ic 1(snapshot0, 내용 모름), ic 2(snapshot1, 우리 데이터 = 기준)
# 사용: bash scripts/run_ic_compare.sh            # 구간 0 + ic 1 + ic 2  (약 5분)
#       bash scripts/run_ic_compare.sh 1 2 14     # ic 목록을 바꿀 때
# 설치 폴더에서 바꾸는 것 없음: ParameterLogGroupList.dat는 v1 그대로인지 확인만 한다. SNAPSHOT(3)은 쓰지 않는다.
set -u
AOP="$(cd "$(dirname "$0")/.." && pwd)"
SIM="$HOME/FastCNS_RL/cc/ihs/dev/server2/simulator"
UDP="python3 $AOP/scripts/cns_udp.py"
STAMP=$(date +%Y%m%d_%H%M)
LOG="$AOP/logs/ic_compare_$STAMP.log"
OUTNAME="TEST_ic_compare_$STAMP"
RUN_S=60
ICS=("$@"); [ ${#ICS[@]} -eq 0 ] && ICS=(1 2)
PAT='bihs_main|RtScheduler|ParamLogger|HSIL|AlarmList|DCSSendComm|DCSReadComm|MMI'
mkdir -p "$AOP/logs" "$AOP/raw" "$AOP/runs"
exec > >(tee -a "$LOG") 2>&1

say() { echo "[$(date +%T)] $*"; }
cns_pids() { ps -u "$USER" -o pid=,cmd= | grep -P "$PAT" | grep -v grep | grep -v xterm | awk '{print $1}' | sort; }

say "=== IC 비교 시작: 구간 0(startA 직후) + ic ${ICS[*]}, 구간마다 Run ${RUN_S}초 ==="
for n in "${ICS[@]}"; do
  case "$n" in ''|*[!0-9]*) say "ABORT: ic 번호는 양의 정수여야 함: $n"; exit 1;; esac
  [ "$n" -ge 1 ] || { say "ABORT: ic 번호는 1 이상: $n"; exit 1; }
done
if [ -n "$(cns_pids)" ]; then say "ABORT: CNS 프로세스가 이미 돌고 있음 (팀원 사용 중일 수 있음)"; ps -u "$USER" -o pid,etime,cmd | grep -P "$PAT" | grep -v grep; exit 1; fi
if [ -e "$SIM/PARAMLOG.log" ]; then say "ABORT: $SIM/PARAMLOG.log 가 이미 있음 (먼저 옮길 것)"; exit 1; fi

cd "$SIM" || exit 1
if ! cmp -s ParameterLogGroupList.dat "$AOP/lists/log_vars_v1.dat"; then
  say "ABORT: ParameterLogGroupList.dat 가 lists/log_vars_v1.dat 와 다름 (변경하지 않고 중단)"; exit 1
fi
say "ParameterLogGroupList.dat = log_vars_v1 ($(wc -l < ParameterLogGroupList.dat)개) 확인"

say "startA"
./startA > "$AOP/logs/startA_ic_compare_$STAMP.log" 2>&1
sleep 15
STARTED=$(cns_pids)
say "CNS 프로세스: $(echo $STARTED | wc -w)개"
if ! ss -lun | grep -q ':7002 '; then say "ABORT: UDP 7002 가 열리지 않음 (CNS 는 켜둔 상태, 수동 확인 필요)"; exit 2; fi

# 구간 0: IC 없이 startA 직후 상태
$UDP freeze; sleep 2
$UDP run
say "구간 0 (startA 직후, IC 없음) Run ${RUN_S}초"
sleep $RUN_S
$UDP freeze; sleep 3

# 구간 1..: ic 번호마다
for n in "${ICS[@]}"; do
  $UDP ic "$n"; sleep 3
  $UDP run
  say "ic $n (snapshot$((n-1)).snap) Run ${RUN_S}초"
  sleep $RUN_S
  $UDP freeze; sleep 3
done

NOW=$(cns_pids)
EXTRA=$(comm -13 <(echo "$STARTED") <(echo "$NOW"))
if [ -n "$EXTRA" ]; then
  say "ABORT: startA 이후 새 CNS 프로세스가 생김 (팀원 사용 가능성). stopA 하지 않음: $EXTRA"; exit 3
fi
cp action.log "$AOP/logs/ic_compare_action_$STAMP.log"
say "stopA"
./stopA > "$AOP/logs/stopA_ic_compare_$STAMP.log" 2>&1
sleep 2
say "stopA 후 CNS 프로세스: $(cns_pids | wc -w)개"

mv PARAMLOG.log "$AOP/raw/$OUTNAME.log" && say "PARAMLOG.log → raw/$OUTNAME.log"
ls PARAMLOG.2* 2>/dev/null && say "주의: 분할 파일이 생김(위 목록)"
python3 "$AOP/scripts/parse_paramlog.py" "$AOP/raw/$OUTNAME.log" "$AOP/runs/$OUTNAME.csv"
grep -c "Could not set IC" "$AOP/logs/ic_compare_action_$STAMP.log" | xargs -I{} say "action.log 'Could not set IC' 줄 수: {} (0이어야 함)"
say "구간 순서: 0=startA 직후, 그다음 ic ${ICS[*]}. 이 CSV를 로컬 work/로 옮겨 compare_ic.py로 비교"
say "=== IC 비교 끝: runs/$OUTNAME.csv ==="
