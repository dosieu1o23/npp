#!/bin/bash
# v6 데이터 생산 시작: 준비 점검 → 통과하면 뒤에서 자동으로 끝까지 실행.  사용: bash start.sh [--until 09:00]
cd "$(dirname "$0")" || exit 1
mkdir -p logs
if pgrep -u "$(id -un)" -f run_batch_v6.py > /dev/null; then echo "이미 실행 중입니다. 진행 상황: bash status.sh"; exit 1; fi
# startA는 xterm 안에서 CNS를 띄운다. SSH로 전달된 화면은 접속이 끊기면 사라지므로, 서버에 가상 화면(Xvfb)이 있으면 그것을 쓴다
if [[ "$DISPLAY" != :* ]] && command -v Xvfb > /dev/null; then
  nohup Xvfb :99 -screen 0 1280x1024x24 > logs/xvfb.out 2>&1 < /dev/null &
  sleep 2; export DISPLAY=:99
fi
if ! python3 scripts/run_batch_v6.py --check "$@"; then echo; echo "시작하지 않았습니다. 위에서 [문제]로 나온 줄을 먼저 해결하세요."; exit 1; fi
nohup python3 scripts/run_batch_v6.py "$@" > logs/nohup_v6.out 2>&1 < /dev/null &
echo "시작했습니다. 40초 뒤 상태를 보여 드립니다..."
sleep 40
bash status.sh
