#!/bin/bash
# (Mac에서) 서버에 올릴 묶음 만들기: aop_v6.tar.gz
cd "$(dirname "$0")/.." || exit 1
mkdir -p aop_v6/logs && touch aop_v6/logs/.keep
COPYFILE_DISABLE=1 tar --no-xattrs -czf aop_v6/aop_v6.tar.gz aop_v6/start.sh aop_v6/status.sh aop_v6/scenarios_plan_v6.csv aop_v6/logs/.keep \
  aop_v6/lists/log_vars_v1.dat aop_v6/scripts/run_batch_v6.py aop_v6/scripts/cns_udp.py aop_v6/scripts/paramlog_rows.py
tar -tzf aop_v6/aop_v6.tar.gz
