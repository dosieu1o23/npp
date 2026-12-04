# 공유 묶음 (2026-12-04)

요청받은 4가지를 모았다. 서버 파일은 12/04 서버 `aop_data/`에서 받은 것이다.

```
share_20261204/
├── README.md
├── CLAUDE.md                 # 서버 aop_data/CLAUDE.md (11/28, 데이터 생산용)
├── 01_scenarios_plan_v2/     # 1번: scenarios_plan_v2.csv를 만든 스크립트
├── 02_compare_ic/            # 2번: compare_ic.py
├── 03_CLAUDE_local/          # 3번: 최신 CLAUDE.md (로컬 12/01, 학습·제출용) + README·RESULTS (12/02)
├── 04_after1126/             # 4번: 서버 aop_data의 11/26 이후 파일
└── 05_local_scripts/         # 4번: 로컬에서 만든 11/26 이후 스크립트 (변수 선정·학습·제출·분석)
```

## 01_scenarios_plan_v2: `scenarios_plan_v2.csv`를 만든 스크립트
- `make_plan_v2.py` (11/30)
  - v1 고장 89개(파일럿 27 + 본 생산 62)를 그대로 쓰고 정상 600초 2개를 더한다.
  - POSRV·TCS의 수동 전환(`KSWO115`/`KSWO228`=1)은 주입 5초 전(`preop_s`)에 한다.
  - 순서는 검증용 6개가 먼저이고, 그다음은 종류를 돌아가며 섞는다.
- 입력: `scenarios_plan_v1_pilot.csv`(서버의 `scenarios_plan.csv`와 같다), `scenarios_plan_v1_main.csv`(서버의 `scenarios_plan_main.csv`와 같다)
- 실행: `python3 make_plan_v2.py scenarios_plan_v1_pilot.csv scenarios_plan_v1_main.csv scenarios_plan_v2.csv`
  - 12/04에 다시 실행해서 동봉한 `scenarios_plan_v2.csv`와 바이트까지 같은 결과가 나오는 것을 확인했다(91개, 약 11.9시간).
  - Windows에서는 `PYTHONUTF8=1`을 켜야 한다(cp949 오류). 서버(Linux)에서는 그대로 돌아간다.
- 이 스크립트는 로컬에서 만들었고, 서버에는 결과 CSV만 올렸다. 그래서 서버 `scripts/`에는 없다.

## 02_compare_ic: `compare_ic.py`
- `run_ic_compare.sh`(서버에서 실행)가 만든 CSV를 받아 처리한다.
  - KCNTOMS가 끊기는 곳에서 구간(startA / ic1 / ic2)을 나눈다.
  - 각 구간을 공식 `sample_NORMAL.csv`와 비교한다.
- 사용: `python compare_ic.py TEST_ic_compare_YYYYMMDD_HHMM.csv startA ic1 ic2`
- **`common.py`를 import하므로 같은 폴더에 둬야 한다.**
  - `common.py`는 대회 키트 경로(`KIT`)와 v1 데이터(`C.load()`)를 읽는다. 경로는 각자 환경에 맞게 고친다.
- `run_ic_compare.sh`는 서버에서 실제로 돌린 판이다.
- 테스트 절차와 결론은 `IC_COMPARE.md`에 있다.
  - 결론: 평가 시작 상태는 `startA` 직후 상태다. 그래서 v2부터는 시나리오마다 `startA`/`stopA`를 한다.

## CLAUDE.md
- 서버 `aop_data/CLAUDE.md`다(마지막 수정 11/28).
- **서버의 CLAUDE.md는 11/28 이후 고치지 않았다.** v2 재생산(11/30~12/01)과 v3(12/03)의 내용은 아래 문서들에 있다.
  - `04_after1126/logs/check_v2_report.md`
  - `02_compare_ic/IC_COMPARE.md`
  - 각 스크립트 맨 위의 설명

## 04_after1126: 서버 `aop_data`에서 11/26 이후 수정된 파일
| 파일 | 내용 |
|---|---|
| `scripts/cns_udp.py`, `parse_paramlog.py`, `paramlog_rows.py` | UDP 7002 송신, PARAMLOG 파서 (11/27) |
| `scripts/make_log_vars.py`, `make_model_input_exclude.py` | 기록 변수 목록, 모델 입력 제외 목록 (11/27) |
| `scripts/run_test2.sh`, `run_test2b.sh`, `run_test3.sh`, `analyze_test2.py`, `analyze_test3.py`, `compare_normal_runs.py` | 테스트 2·3 (11/27) |
| `scripts/make_pilot_plan.py`, `make_main_plan.py`, `run_batch.py`, `analyze_pilot.py`, `plot_scenario.py`, `make_metadata.py` | v1 파일럿·본 생산·후처리 (11/27~28) |
| `scripts/run_batch_v2.py`, `check_v2.py`, `make_metadata_v2.py` | **v2**: 시나리오마다 startA/stopA, 검증, 후처리 (11/30~12/01) |
| `scripts/run_ic_compare.sh` | IC 비교 테스트 (11/30, `02_compare_ic/`에 있는 것과 같다) |
| `scripts/run_batch_v3.py`, `run_batch_ic.py` | **v3** (12/03) |
| `scenarios_plan.csv`, `scenarios_plan_main.csv` | v1 파일럿 / 본 생산 계획 |
| `scenarios_plan_v2.csv` | v2 계획 (`01_`에 있는 것과 같다) |
| `scenarios_plan_v3.csv`, `scenarios_plan_v3_ic.csv` | v3 계획 (12/03) |
| `notes/cns_interface.md` | CNS 인터페이스 조사·테스트 기록 |
| `logs/check_v2_report.md` | v2 검증 실행 6개 확인 결과 (12/01) |

- 11/27~28 파일(v1까지)은 앞서 받은 `aop_dataset_v1/scripts/`의 것과 같다. 새 파일은 v2·v3 관련 파일과 `check_v2_report.md`다.

## 03_CLAUDE_local: 최신 CLAUDE.md
- `CLAUDE.md` (12/01): 데이터 생산이 끝난 뒤의 로컬 작업(1D-CNN 학습, 확정 규칙, 제출) 기준이다. 3장에 v2 재생산 경과가 있다.
  - 53행의 실행 예시는 작성자 PC의 경로다. 각자 경로로 바꿔 읽는다.
- `README.md`(파일 구성, 실행법)와 `RESULTS.md`(최종 결과)는 12/02에 정리했다. CLAUDE.md보다 새 내용이다.

## 05_local_scripts: 로컬에서 만든 11/26 이후 스크립트
| 폴더 | 내용 |
|---|---|
| `varsel/` | 변수 선정 (`load`, `split`, `check6`, `filter2`, `imp3`, `sets5`) |
| `train/` | 학습·튜닝·점검 (`train`, `tune`, `checks`, `select_final`, `noise_stress`, `make_team` 등) + `PIPELINE_README.md`(단계 순서), `RESULTS_1201.md` |
| `submission/` | 제출용 `diagnoser.py`(12/02 최신), `train.ipynb`, 출력까지 들어 있는 Colab 판 `train_drive_with_outputs.ipynb` |
| `analysis/` | 12/02~03 추가 분석 (AXBD 발현 시점, 제외 변수 점검, 힌트 변수 비교) |

- `train/common.py`는 `02_compare_ic/common.py`와 같은 파일이다. 경로 설정(`KIT`, 데이터 위치)은 각자 환경에 맞게 고친다.

## 넣지 않은 것
- 데이터(`raw*`, `runs*`, `contest_format*`), 모델 가중치, 대회 키트
