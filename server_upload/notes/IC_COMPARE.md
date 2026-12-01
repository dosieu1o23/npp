# 서버 IC 비교 테스트 절차

## 목적
11/30 공식 샘플(`sample_NORMAL.csv`)의 정상 운전 상태가 우리 데이터(IC 2 = snapshot1)와 다르다(공통 변수 981개 중 117개가 1% 넘게 다름).
**평가 시나리오가 어느 초기 상태에서 시작하는지** 서버에서 찾는다.

## 후보
| 구간 | 불러오는 상태 | 이유 |
|---|---|---|
| 0 | `startA` 직후 상태 (IC를 불러오지 않음) | `bihs_main`이 시작할 때 `power100.snp`를 읽는다(notes 3장). 조교님이 IC 없이 바로 돌렸을 수 있다 |
| 1 | `ic 1` → `snapshot0.snap` (2011년, 설명 없음) | 내용을 모르는 유일한 후보 |
| 2 | `ic 2` → `snapshot1.snap` (우리 데이터) | 기준. 우리 NORMAL_r01과 같아야 한다(스크립트가 맞게 도는지 확인) |
| (선택) | `ic 14`~`ic 21` → snaplist 13~20 (테스트용) | 0·1이 모두 아니면 다음에 본다 |

## ⚠️ 서버 CLAUDE.md 규칙과 다른 점 (팀 확인 필요)
- 서버 CLAUDE.md 3-2에는 "`ic_num = 1`(`snapshot0.snap`, 내용 모름)은 쓰지 않는다"고 되어 있다.
- 이 테스트는 비교만을 위해 `ic 1`을 한 번 불러온다.
- IC 불러오기는 snapshot 파일을 **읽기만** 한다. 설치 폴더 파일은 바뀌지 않는다. 금지된 opcode 3(SNAPSHOT 저장)과 다르다.
- 그래도 팀 규칙이라 실행 전에 확인을 받는다. `ic 1`을 빼려면 `bash scripts/run_ic_compare.sh 2`로 실행한다(구간 0과 ic 2만 기록).
- **2026-11-30 사용자 확인: 이 테스트에서 `ic 1` 포함 승인.** 기본 실행(`bash scripts/run_ic_compare.sh`)이 ic 1과 ic 2를 모두 기록한다. 이 승인은 이 비교 테스트에만 해당한다. 데이터 생산에 ic 1을 쓰려면 결과를 보고 다시 정한다.

## 실행 (약 5분)
1. MobaXterm으로 `runtime` 계정에 접속해서 `server_scripts/run_ic_compare.sh`를 서버 `aop_data/scripts/`에 올린다.
2. 팀원이 CNS를 쓰고 있지 않은지 확인한다. 스크립트도 `ps`로 확인하고, 돌고 있으면 바로 중단한다.
3. 실행:
   ```bash
   cd ~/FastCNS_RL/cc/ihs/dev/server2/simulator/test/aop_data
   bash scripts/run_ic_compare.sh
   ```
4. 스크립트가 하는 일
   - 시작 전 확인: CNS 프로세스 없음, `PARAMLOG.log` 없음, `ParameterLogGroupList.dat` = `lists/log_vars_v1.dat`(984개). 하나라도 어긋나면 아무것도 바꾸지 않고 중단한다.
   - `startA` → 구간 0(IC 없이 Run 60초) → `ic 1` Run 60초 → `ic 2` Run 60초 → `stopA`
   - 끝나면 `PARAMLOG.log`를 `raw/TEST_ic_compare_날짜.log`로 옮기고 `runs/TEST_ic_compare_날짜.csv`로 변환한다.
   - `stopA` 전에 새 CNS 프로세스가 생겼으면(팀원 사용 가능성) `stopA`를 하지 않고 멈춘다.
5. 끝나고 확인할 것
   - 로그 끝(`logs/ic_compare_날짜.log`)에 `=== IC 비교 끝`이 있어야 한다.
   - `'Could not set IC' 줄 수: 0`이어야 한다(IC가 Freeze 상태에서 제대로 불러와졌다는 뜻).

## 결과 비교 (로컬)
1. 서버의 `runs/TEST_ic_compare_날짜.csv`를 이 폴더의 `server_results/`로 내려받는다.
2. WSL에서 실행한다(Claude에게 맡겨도 된다):
   ```bash
   cd work && ../.venv-linux/bin/python compare_ic.py ../server_results/TEST_ic_compare_날짜.csv
   ```
   ic 목록을 바꿔 돌렸다면 구간 이름도 순서대로 준다. 예: `... .csv startA ic2`
3. 출력 해석
   - 구간마다 "샘플과 1%·5% 넘게 다른 변수 수"가 나온다. **0에 가까운 구간이 평가 초기 상태다.**
   - `ic2` 구간은 우리 NORMAL_r01과의 차이가 0에 가까워야 한다. 그렇지 않으면 스크립트나 구간 나누기가 잘못된 것이다.

## 결과에 따라 할 일
| 결과 | 다음 |
|---|---|
| 구간 0(startA 직후)이 샘플과 같음 | 평가는 IC를 불러오지 않은 상태에서 시작한다. 시나리오마다 `stopA`→`startA`로 초기화할 수 있는지 확인한다. IC 로드는 상태를 완전히 초기화하지만(notes 11장), startA 직후 상태를 IC로 다시 불러오는 방법은 없다. 그 뒤 데이터를 다시 생산한다 |
| ic 1(snapshot0)이 샘플과 같음 | 일괄 실행 스크립트(`run_batch.py`)의 `ic 2`를 `ic 1`로 바꿔 데이터를 다시 생산한다. 서버 CLAUDE.md의 ic 1 금지 규칙도 고친다 |
| 셋 다 다름 | `bash scripts/run_ic_compare.sh 14 15 16 17 18 19 20 21`로 테스트 snapshot을 본다. 그래도 없으면 조교님께 평가 초기 조건을 문의한다 |

- 어느 경우든 POSRV·TCS의 수동 전환(KSWO115·KSWO228)을 처음부터 켜 두는 방식은 다시 생각해야 한다. 샘플에서는 둘 다 0이었다.
- 샘플 앞부분에서는 BLV614·KLAMPO254 같은 값이 첫 1분 안에 바뀐다(평균 0.49~0.88). 같은 초기 상태를 찾았다면 처음 60초의 궤적도 같은지 본다.
