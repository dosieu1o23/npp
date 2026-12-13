#!/bin/bash
# (Mac에서) 서버에 올릴 묶음 만들기: aop_v7.tar.gz
cd "$(dirname "$0")/.." || exit 1
mkdir -p aop_v7/logs && touch aop_v7/logs/.keep
COPYFILE_DISABLE=1 tar -czf aop_v7/aop_v7.tar.gz aop_v7/start.sh aop_v7/status.sh aop_v7/scenarios_plan_v7.csv aop_v7/logs/.keep \
  aop_v7/lists/log_vars_v1.dat aop_v7/scripts/run_batch_v7.py aop_v7/scripts/cns_udp.py aop_v7/scripts/paramlog_rows.py
tar -tzf aop_v7/aop_v7.tar.gz
