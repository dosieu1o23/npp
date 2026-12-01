# 인계: v2 데이터 재생산 (2026-11-30, 로컬 학습 세션에서 작성)

> 서버 Claude Code 세션에게. 이 문서를 먼저 읽고, 아래 "CLAUDE.md에 반영할 내용"을 서버 CLAUDE.md에 반영한 뒤 진행한다.
> 서버 CLAUDE.md의 작업 규칙(1장)은 그대로 지킨다: startA/stopA 전 `ps` 확인, 설치 폴더 수정 금지, 긴 실행은 사용자가 nohup으로 돌림.

## 1. 무슨 일이 있었나
- **11/30 공지·키트 수정**
  - 평가 데이터는 CNS 변수 전체(2210열)를 포함한다.
  - 경과 시간(step() 호출 횟수)을 쓸 수 있다. 단 60초 전까지 NORMAL로 고정하는 규칙은 금지다.
  - 시작 시점, 센서 노이즈 형태·크기, POSRV·TCS 수동 전환 시점·방식은 공개하지 않는다.
  - 키트에 평가 형식 샘플 2개가 추가됐다: `sample_NORMAL.csv`, `sample_LTDN.csv`(LTDN 주입 120초). 각 420행이다.
- **로컬에서 v1 데이터로 1D-CNN을 학습했다.** val 점수는 좋았지만(세트 B 281/330) 공식 샘플 2개는 모두 30초에 LTHX 오경보였다.
- 원인: **샘플의 정상 상태가 v1 데이터(`ic 2` = snapshot1)와 달랐다.** 공통 변수 981개 중 117개가 1% 넘게 달랐고, 대부분 CVCS(유출수 온도, WDEMI, 살수, BLV614 등)였다.
- **IC 비교 테스트**(서버, 2026-11-30 13:51, `scripts/run_ic_compare.sh`, `runs/TEST_ic_compare_20261130_1351.csv`, 사용자 승인으로 ic 1 포함):

  | 구간 | 샘플과 1% 넘게 다른 변수 | 5% 넘게 |
  |---|---|---|
  | **startA 직후 (IC 없음)** | **15** | **2** |
  | ic 1 (snapshot0) | 93 | 60 |
  | ic 2 (snapshot1, v1) | 115 | 77 |

  - startA 직후 구간에 남은 15개는 진동·깜박임 변수다(KLAMPO253/254/256/271/298, WSPRAY, WSURGE, CAUTRDC, ZINST66, TCIRCD, 수지 변수). 기록 시작 위상이 0.4초 어긋나서 생긴 차이로 본다.
  - **결론: 평가 초기 상태 = `startA` 직후 상태(`power100.snp` 추정).** v1 데이터는 다시 만들어야 한다.
- 샘플에서 확인한 값: `BHTV` = 0.87, `BPORV` = 0, `KSWO115` = `KSWO228` = `KLDM` = `KPORVM` = 0(처음부터 끝까지, 정상). ZINST104 = 0.57. 샘플 KCNTOMS는 5부터 시작한다(startA 후 바로 Run).

## 2. 이번에 올린 파일
| 파일 | 내용 |
|---|---|
| `scripts/run_batch_v2.py` | v2 일괄 실행. **시나리오마다 startA → (MALF delay) → Run → (preop at preop_s, SET at inject_s) → 종료 → Freeze → action.log 복사 → stopA → PARAMLOG.log를 `raw_v2/`로 mv → QC**. v1 `run_batch.py`와 같은 안전장치(ps 확인, 구성 바뀌면 stopA 안 함, STOP_BATCH, 이어서 하기, 실패는 `raw_v2/failed/`) |
| `scenarios_plan_v2.csv` | 91개 = v1 고장 89개(이름·강도·주입 시각 동일) + NORMAL_r01·r02(600초). 정상 1 + 종류별 1을 맨 앞(검증용 6개), 나머지는 종류를 섞어 둠. 약 11.9시간 |
| `scripts/make_plan_v2.py` | 위 계획을 만든 스크립트 (v1 계획 두 개 → v2) |
| `notes/RUN_V2.md` | 실행 절차(사용자용) |
| `notes/IC_COMPARE.md` | IC 비교 테스트 절차와 결과 해석 |
| `notes/sample_NORMAL.csv` | 11/30 키트의 공식 정상 샘플 (420행 × 2210열). 검증 비교용 |
| `scripts/run_ic_compare.sh` | IC 비교 테스트 스크립트 (xargs 버그 수정본. 서버에 있는 것과 바꿔도 됨) |

- 로컬에서 `--dry-run`으로 명령 순서만 확인했다. **서버에서 실제로 돈 적은 없다.**
- 정해 둔 것 [팀 결정, 바꿔도 됨]
  - POSRV·TCS 수동 전환(`KSWO115=1` / `KSWO228=1`)은 **주입 5초 전**(`preop_s`)에 한다. v1은 처음부터 했다.
  - 정상은 2개뿐이다. 같은 상태에서는 궤적이 같기 때문이다(notes 11장). r02는 재현성 확인용이다.

## 3. 할 일 (순서대로)
1. 서버 CLAUDE.md에 아래 4장을 반영한다.
2. `python3 scripts/run_batch_v2.py --dry-run --limit 6`으로 명령 순서를 확인한다.
3. **검증 실행 6개(약 50분)는 사용자가 nohup으로 실행한다**:
   ```bash
   nohup python3 scripts/run_batch_v2.py --limit 6 > logs/nohup_batch_v2_check.out 2>&1 &
   ```
   - 실행 중에 세션에서 지켜보지 않는다. 끝나면 사용자가 알려 준다.
4. **검증 결과를 확인한다.**
   - `logs/batch_v2_runs.csv`의 QC: rows, bad_rows = 0, gaps = 0, dup = 0, inject_obs_s, preop_wall_s, kswo115_on_s(POSRV만, 주입 약 5초 전)
   - **NORMAL_r01 vs 공식 샘플**(`notes/sample_NORMAL.csv`, 함께 올림): 처음 60행에서 1% 넘게 다른 변수가 15개 안팎(진동 변수뿐)이어야 한다. 기준은 |차이| > 0.01 이고 |차이| > 1% × max(|a|, |b|)다. 5~55행 평균으로 비교한다. 샘플 KCNTOMS는 5, 10, …이다.
   - TCS 시나리오에서 `KSWO228` 효과(`KLDM`, `KLAMPO250` = 1)가 주입 5초 전부터 보이는지
   - 이상이 있으면 멈추고 사용자에게 보고한다.
5. 괜찮으면 **전체 실행(남은 85개, 약 11시간)도 사용자가 nohup으로** 실행한다:
   ```bash
   nohup python3 scripts/run_batch_v2.py > logs/nohup_batch_v2.out 2>&1 &
   ```
6. **v2 후처리**: `make_metadata.py`를 v2용(`make_metadata_v2.py`)으로 만든다. v1은 그대로 둔다.
   - 입력: `raw_v2/`, `logs/batch_v2_runs.csv`, `logs/v2_action/`
   - 기준 정상 궤적(onset 계산용)은 **v2 NORMAL_r01**로 바꾼다. v1 테스트 2b가 아니다.
   - `ic_num` 열은 `startA`(또는 0)로 쓴다. preop 열에 `KSWO115=1@145` 처럼 시각을 함께 적는다.
   - 출력: `runs_v2/`, `contest_format_v2/`(+ `answers.csv`), `metadata_v2.csv`. **열 구성은 v1 metadata.csv와 같게** 한다. 로컬 학습 코드가 `inject_row`, `onset_noise1_s`, `inject_s`, `end_row` 등을 그대로 쓴다.
   - 검증 6개로 먼저 만들어 확인하고, 전체가 끝나면 다시 돌린다.
7. 로컬로 넘길 묶음: `runs_v2.zip`, `contest_format_v2.zip`, `metadata_v2.csv`. 사용자가 내려받아 로컬 `aop_local/data/`에 넣는다.

## 4. 서버 CLAUDE.md에 반영할 내용
- 2장: 11/30 공지 수정 사항(위 1장 첫 항목)
- 3-2 표: "초기 조건" 줄에 **평가 초기 상태 = startA 직후(IC 없음)** 를 추가한다. v2부터는 IC를 쓰지 않는다. ic 1은 비교 테스트에서만 1회 사용(사용자 승인)
- 5-2 절차: v2는 시나리오마다 startA/stopA (`run_batch_v2.py`)
- 4장 표의 사전 조작: v2는 주입 5초 전에 전환
- 7장 진행 상황: "v1 생산 완료(ic 2) → 평가 초기 상태와 달라 v2 재생산 중"
