#!/bin/bash
# 진행 상황 보기.  사용: bash status.sh
cd "$(dirname "$0")" || exit 1
total=$(($(wc -l < scenarios_plan_v6.csv) - 1))
ok=0; fail=0
if [ -f logs/batch_v6_runs.csv ]; then
  ok=$(cut -d, -f8 logs/batch_v6_runs.csv | grep -c '^ok$'); fail=$(cut -d, -f8 logs/batch_v6_runs.csv | grep -c '^failed$')
fi
if pgrep -u "$(id -un)" -f run_batch_v6.py > /dev/null; then state="실행 중"; else state="멈춤(끝났거나 중단됨)"; fi
echo "상태: $state | 성공 $ok / 전체 $total | 실패 $fail"
echo "--- 마지막 기록"
tail -n 6 logs/nohup_v6.out 2>/dev/null | grep -v '^sent '
