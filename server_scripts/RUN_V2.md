# v2 데이터 재생산 절차 (startA 직후 상태)

## 왜 다시 만드나
2026-11-30 IC 비교 테스트 결과, 평가 초기 상태는 `startA` 직후 상태였다(공식 샘플과 1% 넘게 다른 변수 15개, 진동 변수뿐).
v1 데이터는 `ic 2`(snapshot1)에서 만들어서 CVCS 계통 상태가 평가와 다르다(117개 다름). 자세한 내용은 `IC_COMPARE.md`에 있다.

## v1과 달라진 점
| 항목 | v1 | v2 |
|---|---|---|
| 시작 상태 | `ic 2` (snapshot1) | **startA 직후 (IC 없음)** |
| CNS 켜고 끄기 | 배치 처음과 끝에 한 번 | **시나리오마다 startA → stopA** (시나리오당 약 45초 추가) |
| POSRV·TCS 수동 전환 (`KSWO115`/`KSWO228` = 1) | Run 전, 처음부터 | **주입 5초 전**(`preop_s`) [팀 결정, 바꿔도 됨: 샘플은 처음에 0이고, 전환 시점은 비공개] |
| 고장 시나리오 | 89개 | 같은 89개 (이름, 강도, 주입 시각 동일) |
| 정상 | 1개 (480초) | 2개 (600초). 같은 상태에서는 궤적이 같아서 1개는 재현성 확인용 |
| 저장 위치 | `raw/`, `logs/batch_runs.csv` | **`raw_v2/`, `logs/batch_v2_runs.csv`** (v1은 건드리지 않음) |
| 전체 시간 | — | 91개, 약 11.9시간 |

- 샘플에서 `BHTV` = 0.87, `BPORV` = 0, `KSWO115` = `KSWO228` = 0이다. TCS 강도(`BHTV` = 0.87 × (1 − s/100))는 그대로 쓴다.

## 올릴 파일 (MobaXterm으로 서버 `aop_data/`에)
| 이 PC (`server_scripts/`) | 서버 위치 |
|---|---|
| `run_batch_v2.py` | `aop_data/scripts/run_batch_v2.py` |
| `scenarios_plan_v2.csv` | `aop_data/scenarios_plan_v2.csv` (**scripts/ 아님**) |

- `cns_udp.py`, `paramlog_rows.py`, `lists/log_vars_v1.dat`는 서버에 이미 있다.

## 실행
```bash
cd ~/FastCNS_RL/cc/ihs/dev/server2/simulator/test/aop_data
```

### 0) 명령 순서 확인 (CNS를 건드리지 않음, 몇 초)
```bash
python3 scripts/run_batch_v2.py --dry-run --limit 6
```

### 1) 검증 실행: 처음 6개 (정상 600초 + 종류별 1개, 약 50분)
```bash
nohup python3 scripts/run_batch_v2.py --limit 6 > logs/nohup_batch_v2_check.out 2>&1 &
tail -f logs/batch_v2_*.log      # 진행 보기 (Ctrl+C는 보기만 멈춤, 실행은 계속됨)
```
- **끝나면 서버에서 `python3 scripts/check_v2.py --limit 6`로 바로 확인한다**(서버 Claude Code에게 맡겨도 됨). 마지막 줄이 `판정: OK`면 전체 실행으로 넘어간다. 보고서는 `logs/check_v2_report.md`.
- (예전 방법) 아래 파일을 이 PC의 `server_results/v2_check/`로 내려받아 Claude에게 확인을 맡긴다.
  - `raw_v2/*.log` 6개
  - `logs/batch_v2_runs.csv`
  - `logs/batch_v2_날짜.log`
- Claude가 확인할 것
  - NORMAL_r01이 공식 샘플과 같은지
  - 고장 주입 시각, POSRV·TCS 수동 전환 시각(`preop_wall_s`, `kswo115_on_s`)
  - 행 빠짐(`gaps`)과 겹침(`dup`)

### 2) 전체 실행 (남은 85개, 약 11시간)
검증이 괜찮으면 같은 명령을 `--limit` 없이 실행한다. 이미 끝난 6개는 건너뛴다.
```bash
nohup python3 scripts/run_batch_v2.py > logs/nohup_batch_v2.out 2>&1 &
```

## 중간에 멈추기 / 이어서 하기
- 멈추기: `touch logs/STOP_BATCH` → 지금 시나리오를 끝내고 `stopA`까지 한 뒤 멈춘다.
- 다시 시작: `rm logs/STOP_BATCH` 후 같은 명령을 실행한다. `raw_v2/`에 있는 시나리오는 건너뛴다.
- 실패한 시나리오는 `raw_v2/failed/`로 가고 다음 시나리오로 넘어간다. 다시 돌리려면 실패 파일을 그대로 두고 같은 명령을 실행하면 된다(`raw_v2/이름.log`가 없으므로 다시 돈다).

## 스크립트가 알아서 멈추는 경우 (`ABORT`)
| 상황 | 동작 |
|---|---|
| 시작할 때 또는 다음 시나리오 `startA` 전에 CNS 프로세스가 있음 | 팀원 사용 가능성. 아무것도 하지 않고 멈춤 |
| 실행 중이나 `stopA` 직전에 CNS 프로세스 구성이 바뀜 | `stopA` 하지 않고 멈춤. CNS가 켜져 있을 수 있으니 팀원 확인 후 처리 |
| `startA` 뒤 UDP 7002가 안 열림 / `stopA` 뒤 프로세스가 남음 | 멈춤. `ps`로 확인 |
| `ParameterLogGroupList.dat`가 v1(984개)과 다름 | 시작하지 않음 |

ABORT가 나면 `logs/batch_v2_날짜.log`의 마지막 20줄을 Claude에게 보여 준다.

## 끝난 뒤 (Claude가 할 일)
- `raw_v2/` 전체와 `logs/batch_v2_runs.csv`, `logs/v2_action/`을 내려받는다.
- v2용 후처리를 한다. v1의 `make_metadata.py`는 `raw/`와 `ic_num=2`에 맞춰져 있어서 v2용으로 고친다. 검증 실행 6개로 먼저 만든다.
  - `runs/`, `contest_format/`, `metadata.csv`, `answers.csv`
- 그다음 로컬에서 학습·튜닝·점검(`work/`)을 다시 돌린다.
