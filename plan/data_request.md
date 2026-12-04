# 데이터 추가 생산 요청 (v3)

## 0. 요약

- 지금 학습 데이터(v2, 91개)는 모두 startA에서 시작하고, POSRV·TCS의 수동 전환이 항상 주입 약 5초 전입니다. 그래서 초기조건·기록 시작 시점·전환 시점이 다른 평가 시나리오에서 오경보가 날 위험이 있어 29개를 추가로 부탁드립니다.
- 서버 `aop_data` 폴더를 받아서 v2 파이프라인을 확인했습니다. `raw_v2/` + `logs/v2_action/` + `logs/batch_v2_runs.csv`로 `make_metadata_v2.py`를 저희 쪽에서 다시 돌려 보니 `metadata_v2.csv`, `runs_v2/`, `contest_format_v2/`가 지금 학습 데이터와 **완전히 같게** 나왔습니다.
- 그래서 이번에는 **CNS 실행만** 부탁드립니다. 메타데이터 계산과 자르기는 저희가 합니다.

| 묶음 | 계획 파일 | 실행기 | 개수 | 예상 시간 |
|---|---|---|---|---|
| A | `scenarios_plan_v3.csv` | `run_batch_v2.py` 복사본 (상수 4개만 변경) | 27 | 약 4시간 20분 |
| B | `scenarios_plan_v3_ic.csv` | `run_batch.py`(v1) 복사본 (IC 번호를 계획에서 읽고 NORMAL을 처리하도록 5줄 변경) | 2 | 약 30분 |

계획 파일 두 개는 이 문서와 같이 드립니다. `aop_data/` 바로 아래에 넣어 주세요.

**일정:** 가능하면 12/6(리허설) 전, 늦어도 **12/9**까지 부탁드립니다. 최종 제출이 12/13이라 재학습과 검증에 사흘 이상 필요합니다. 계획은 우선순위 순서로 정렬되어 있어서, 중간에 멈춰도 앞부분부터 받으면 바로 쓸 수 있습니다.

## 1. 묶음 A: startA 시나리오 27개

### 실행기 만들기

```bash
cd ~/FastCNS_RL/cc/ihs/dev/server2/simulator/test/aop_data
```

```bash
cp scripts/run_batch_v2.py scripts/run_batch_v3.py
```

`scripts/run_batch_v3.py`에서 아래 네 곳만 바꿔 주세요. 나머지는 그대로입니다.

| 줄 | v2 | v3 |
|---|---|---|
| 42 | `RAW = os.path.join(AOP, "raw_v2")` | `"raw_v3"` |
| 45 | `ACTDIR = os.path.join(LOGS, "v2_action")` | `"v3_action"` |
| 47 | `RUNS_CSV = os.path.join(LOGS, "batch_v2_runs.csv")` | `"batch_v3_runs.csv"` |
| 309 | `--plan` 기본값 `scenarios_plan_v2.csv` | `scenarios_plan_v3.csv` |

(53줄 진행 로그 이름 `batch_v2_%s.log`도 `batch_v3_%s.log`로 바꾸면 구분하기 좋지만 필수는 아닙니다.)

### 실행

먼저 dry-run으로 명령 순서만 확인해 주세요.

```bash
python3 scripts/run_batch_v3.py --dry-run
```

이상 없으면 전체 실행:

```bash
nohup python3 scripts/run_batch_v3.py > logs/nohup_batch_v3.out 2>&1 &
```

v2 실행기 기능 그대로입니다. `raw_v3/<이름>.log`가 이미 있으면 건너뛰므로 멈췄다 다시 실행하면 이어서 하고, `logs/STOP_BATCH` 파일을 만들면 지금 시나리오까지 하고 멈춥니다.

### v2에서는 안 쓰던 경우 3가지 (dry-run에서 봐 주세요)

코드는 이미 지원하지만 v2 계획에는 없던 경우라, dry-run 출력이 아래처럼 나오는지만 확인 부탁드립니다.

1. **고장 없이 수동 전환만 하는 NORMAL** (`method = NONE`, `preop_s = 60`): `NORMAL_pPORV060_r01`, `NORMAL_pTBN060_r01`. 60초에 preop만 보내고 600초까지 기록해야 합니다.
2. **실행 전에 수동 전환** (`preop_s` 비움): `POSRV_s0.02_i175_r03_p000`, `TCS_s003_i150_r03_p000`. v1처럼 Run 전에 SET을 보냅니다 (`run_one`의 `preop_s is None` 분기).
3. **긴 run**: `NORMAL_long1500_r01`(1500초)과 `_d300` 고장 5개(675~740초, 말펑션 delay 397~428초). 실행기에 자정 넘김 대기가 있어서 늦은 시각에 시작하면 0시 1분까지 기다릴 수 있습니다.

## 2. 묶음 B: 다른 초기조건의 정상 운전 2개

v2 실행기는 startA를 매번 새로 띄우는 방식이라 IC를 불러오지 않습니다. 그래서 IC를 불러오는 v1 실행기를 복사해서 씁니다. 묶음 A가 끝난 뒤에 돌려 주세요. 두 실행기 모두 startA/stopA를 하므로 동시에 돌리면 안 됩니다.

```bash
cp scripts/run_batch.py scripts/run_batch_ic.py
```

| 줄 | v1 | 변경 |
|---|---|---|
| 37 | `RAW = os.path.join(AOP, "raw")` | `"raw_v3"` |
| 41 | `RUNS_CSV = os.path.join(LOGS, "batch_runs.csv")` | `"batch_v3_ic_runs.csv"` |
| 118 | `udp(U.ic, 2); nap(3)` | `udp(U.ic, int(sc["ic_udp"])); nap(3)` |
| 205 | `else:` (`qc()` 안, 주입 확인) | `elif sc["method"] == "MALF":` |
| 264 | `--plan` 기본값 `scenarios_plan.csv` | `scenarios_plan_v3_ic.csv` |

- 205줄: v1 실행기는 고장 run만 돌렸기 때문에 `qc()`가 SET이 아니면 전부 말펑션으로 봅니다. 그대로 두면 NORMAL(`method = NONE`, `target` 비어 있음)에서 `KeyError: ''`가 나고 run이 `raw_v3/failed/`로 옮겨집니다.
- 247줄 `check_recreate`의 `ic 2`는 `--check-recreate`를 안 쓰면 실행되지 않으니 그대로 두셔도 됩니다.

```bash
python3 scripts/run_batch_ic.py --dry-run
```

```bash
nohup python3 scripts/run_batch_ic.py > logs/nohup_batch_v3_ic.out 2>&1 &
```

| 이름 | `ic_udp` | 불러오는 파일 | 길이 |
|---|---|---|---|
| `NORMAL_long900_r01_ic1` | 2 | snapshot1.snap (GUI "Reactor Power 100%(P)", 저희가 ic1이라 부르는 것. v1 89개와 같은 IC) | 900초 |
| `NORMAL_r01_snap0` | 1 | snapshot0.snap (출력 약 99.1%) | 600초 |

## 3. 생산 규칙 (v2와 같게)

| 항목 | 값 |
|---|---|
| 기록 변수 | `lists/log_vars_v1.dat` 984개 그대로 (ParamLogger 최대 1000개) |
| 기록 간격·정밀도 | 1초 1행, 소수 둘째 자리 (ParamLogger 기본) |
| 노이즈 | 넣지 않음. 학습할 때 저희가 넣습니다 |
| 주입 방식 | AXBD·LTDN·LTHX: 말펑션 #38·#36·#37 (delay = `inject_s`)<br>POSRV·TCS: `BPORV`·`BHTV` SET (`inject_s`에), 수동 전환 `KSWO115`·`KSWO228` (`preop_s`에) |
| 파일 이름 | 계획의 `name` 그대로. `_d300` = 앞 300초를 저희가 잘라낼 run, `_p030` = 수동 전환 시각, `_ic1`·`_snap0` = startA가 아닌 IC |
| 버전 | `raw_v3/`, `logs/v3_action/`로 따로. v2 파일은 건드리지 않습니다 |

## 4. 보내 주실 것

`raw_v3/`, `logs/`, 고친 실행기 두 개, 계획 파일 두 개를 한 번에 묶어 주시면 됩니다 (`logs/`는 전체 5 MB 정도입니다).

```bash
cd ~/FastCNS_RL/cc/ihs/dev/server2/simulator/test/aop_data && tar czf aop_v3_$(date +%m%d).tgz raw_v3 logs scripts/run_batch_v3.py scripts/run_batch_ic.py scenarios_plan_v3.csv scenarios_plan_v3_ic.csv
```

`raw_v3/failed/`에 들어간 것이 있거나 dry-run과 실제 실행이 다르게 동작한 부분이 있으면 한두 줄로 알려 주세요. `runs_v3/`, `contest_format_v3/`, `metadata_v3.csv`는 저희가 만들기 때문에 안 주셔도 됩니다.

## 5. 있으면 받고 싶은 코드 (급하지 않음)

받은 폴더에 없지만 v2를 만들 때 쓰였을 것 같은 파일들입니다. 파이프라인은 이미 재현했으니, 시간 될 때만 부탁드립니다.

1. `scenarios_plan_v2.csv`를 만든 스크립트 (`make_main_plan.py`는 v1 계획용이라서요)
2. `compare_ic.py` (`run_ic_compare.sh`가 "로컬 `work/`로 옮겨 비교"라고 안내하는 스크립트)
3. 최신 `CLAUDE.md` (받은 것은 v1 시기 내용)
4. 그 밖에 11/26 이후 만든 스크립트. 아래 명령으로 찾을 수 있습니다.

```bash
find ~ -newermt 2026-11-26 -type f \( -name "*.py" -o -name "*.sh" -o -name "*.md" -o -name "*.ipynb" \) -not -path "*/aop_data/raw*" 2>/dev/null
```

## 6. 저희 쪽에서 할 일 (참고)

- `make_metadata_v2.py`를 복사해 v3용으로 돌립니다. 기준 정상 궤적은 `NORMAL_long1500_r01`입니다 (`_d300` run이 700초를 넘어서 600초짜리 `NORMAL_r01`로는 비교가 안 됩니다).
- `_d300` run은 앞 300초를 잘라 주입시각을 이름의 `i` 값으로 맞춥니다. `NORMAL_long1500_r01`은 0~900초 사이 여러 시점에서 600행씩 잘라 "기록 시작이 늦은 NORMAL"로 씁니다.
- 묶음 B는 v1 데이터(ic1, 89개)를 학습에 합칠지 정할 때 씁니다. 합치지 않더라도 다른 초기조건에서 오경보가 나는지 점검하는 데 씁니다.
