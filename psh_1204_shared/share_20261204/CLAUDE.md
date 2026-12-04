# CLAUDE.md: CNS AOP 진단 팀 프로젝트 (데이터 생산 자동화)

이 폴더(`~/FastCNS_RL/cc/ihs/dev/server2/simulator/test/aop_data`)는 NE37001 "AI사고진단" 팀 프로젝트용 작업 폴더다.
현재 목표는 **CNS 시뮬레이터로 AOP 학습 데이터를 자동으로 생산하는 것**이다.
CNS 인터페이스 조사 상세 내용과 근거 파일은 **`notes/cns_interface.md`**에 있다.

각 항목의 출처 표시:
- **[공지]**: 팀 프로젝트 공지 PDF (2026-11-26, 조교 정동희·성유준)
- **[L13]**: Lecture 13 "CNS 구현 AOP list" (2026-11-17)
- **[L10-11] / [L14]**: 해당 강의자료
- **[키트]**: 스타터 키트 `aop_contest_kit/contest.py`
- **[조사]**: `notes/cns_interface.md`에서 소스/바이너리/실행으로 확인한 것
- **[제안] / [팀 결정]**: 강의자료에는 없는 팀 작업 규칙과 결정. 바꿔도 된다.

---

## 1. 서버 작업 규칙 [제안]: 반드시 지킬 것

- 이 서버(10.74.16.135)는 **우리 조 전용**이다. 조마다 서버(IP)가 따로다. (2026-11-27 사용자 확인)
- MobaXterm SSH로 `runtime` 계정에 접속한다. 같은 조 팀원도 이 서버를 쓸 수 있다.
- **CNS 설치 폴더의 파일은 수정, 삭제, 이동하지 않는다.** 예외는 아래 두 가지뿐이다(수업에서 배운 정상 절차).
  - `ParameterLogGroupList.dat`(기록할 변수 목록) 수정. **수정 전에 원본을 `aop_data/backup/`에 백업한다.**
  - 실행 후 생긴 `PARAMLOG.log`를 작업 폴더로 옮기기(`mv`)
- 다음은 설치 폴더를 바꾸므로 **실행하지 않는다**: `IPset`, `cleanParam`, `compileAll`, `pace_patch.sh apply/revert`, UDP opcode 3(SNAPSHOT 저장, snapshot 파일을 덮어씀), `DCSComm.ini` 수정.
- 시뮬레이터는 `startA`/`stopA`로만 켜고 끈다. 프로세스를 직접 `kill`하지 않는다.
  - ⚠️ `stopA`(→ `downtasks`)는 이 서버에서 `runtime` 사용자가 돌리는 **CNS 관련 프로세스를 이름 grep으로 모두 `kill -9`한다.**
  - **`startA` 전과 `stopA` 전에 `ps`로 CNS가 이미 돌고 있는지 확인한다.** 팀원이 쓰는 중일 수 있으니, 돌고 있으면 멈추고 사용자에게 묻는다.
- UDP 명령은 **127.0.0.1:7002(server2)**로만 보낸다.
- **패키지 설치(apt, pip 등)는 하기 전에 사용자에게 묻는다.** 이미 설치된 도구를 우선 쓴다.
- 작업 결과물은 모두 이 작업 폴더 안에 만든다.
- 확신이 없으면 멈추고 보고한다. 한 단계씩 성공을 확인한 다음 이어 붙인다.
- 오래 걸리는 일괄 실행은 Claude Code 세션 안에서 지켜보며 돌리지 않는다(토큰 낭비). 스크립트를 만들고, 사용자가 `nohup`으로 실행한다.

---

## 2. 과제 요약

### 진단 라벨 (철자 그대로) [공지]
`NORMAL`, `POSRV[VO]`, `AXBD[LK]`, `LTDN[LK]`, `LTHX[LK]`, `TCS[VC]`

### 평가 시나리오 조건 [공지]
- 원자로 **출력 100% 정상 운전**에서 시작한다.
- **60~180초 사이 비공개 시각**에 고장을 주입한다.
- 평가는 **고장 주입 후 300초** 또는 **원자로 트립** 중 빠른 시점에 끝난다.
- **정상 운전만 있는 시나리오**도 포함된다.
- 고장 강도는 강의에서 안내한 범위 안에서 다양하다. 일부 시나리오에는 **센서 노이즈**가 있다.
- 평가 CSV 형식은 다음과 같다.
  - 1행은 변수 이름, 2행부터 **1초당 1행**이다.
  - 값은 **CNS 원래 단위**다.
  - **시간 열(KCNTOMS)은 없다.**
  - 각 조가 제출한 변수를 모두 포함한다.

### 채점 요약 [공지]
- 점수는 첫 판정(처음 나온 NORMAL이 아닌 라벨)으로만 정한다.
  - 정답: 10점 + 속도 점수. 속도 점수 = 5 × (1 − 지연/60), 최저 0
  - 오진: 0점
  - **오경보(주입 전 판정, 또는 정상 시나리오에서 판정): −5점**
  - 미탐지: −10점
- 시작 후 30초는 채점하지 않는다.
- 데이터 생산에 주는 의미: **고장 전 정상 구간과 정상 시나리오가 충분히 있어야 한다**(오경보 방지). **약한 고장도 있어야 한다**(미탐지 방지).

### 정답표 형식 [키트]
- `contest.py`는 정답표 CSV의 열로 `file,label,inject,end`를 쓴다.
- `inject`는 고장 주입 시각(초)이다. 첫 데이터 행이 0초이고, NORMAL이면 비운다.
- `end`는 평가 종료 시각이다. 선택 항목이며, 트립 시각 등을 넣는다.

---

## 3. CNS 조작 방법

### 3-1. 수업에서 배운 수동 절차 [수업 노트, 11/12 실습]
- 시뮬레이터 폴더: `~/FastCNS_RL/cc/ihs/dev/server2/simulator`
- `startA`로 실행하고 `stopA`로 종료한다.
- 기록할 변수는 `ParameterLogGroupList.dat`에 적는다. 실행하면 `PARAMLOG.log`가 생기고, 끝나면 `mv`로 옮긴다.
- 고장 주입은 Instructor Console GUI에서 한다.
  - Malfunctions 메뉴: 번호, OPTION(강도 정수), DELAY TIME(정수 초)
  - Direct Change 메뉴: POINT ID(변수 이름), CHANGE VALUE(값)

### 3-2. 자동화 경로: UDP 7002 [조사]
- **GUI 클릭은 필요 없다.** `DCSReadComm`이 UDP 7002로 명령을 받아 공유 메모리에 직접 쓴다. 이건 GUI가 하는 일과 같다.
- 송신 스크립트는 `scripts/cns_udp.py`, 로그 파서는 `scripts/parse_paramlog.py`다.
- 메시지는 112바이트 `CNSCNTLMSG`이고 형식은 `struct.pack('<11if32s32s', ...)`다. 응답은 없고, 수신 여부는 `SIM/action.log`에서 확인한다.

| 기능 | opcode | 주의 |
|-|-|-|
| Run / Freeze | 1 | GUI 없이 동작한다(11/27 테스트) |
| 초기 조건 | 2 | **Freeze 상태에서만** 동작한다. **번호가 1 밀린다:** 100%(`snapshot1.snap`)를 불러오려면 `ic_num = 2`. `ic_num = 1`(`snapshot0.snap`, 내용 모름)은 쓰지 않는다 |
| Malfunction | 4 | delay는 **명령을 받은 시점부터 센 상대 초**이고, **Run 중에만** 줄어든다. 실제 발동은 약 delay − 0.2초 뒤다 |
| Direct Change (SET_PID) | 7 | delay 기능이 없다. 원하는 시각에 보낸다. 값을 **한 번만** 쓰므로 AUTO 제어가 다음 스텝에 덮어쓸 수 있다 → MANUAL 사전 조작 필요 |
| Time scale | 5 | **쓰지 않는다(1로 고정).** 바꾸면 KCNTOMS와 모의 시간이 어긋난다 |
| Snapshot 저장 | 3 | **절대 쓰지 않는다** |

### 3-3. 기록(ParamLogger)과 시간 [조사]
- **모의 초 = `KCNTOMS / 5`**. 1 스텝 = 0.2초다. 기준(0초)은 **Run 시작 시 KCNTOMS**로 잡는다.
- ParamLogger는 **벽시계 1초마다**, Run 중일 때만 1행을 쓴다. 실시간(기본 pace)이면 1초 1행이 빠짐없이 기록된다(11/27 테스트: 91개 간격 모두 +5).
  - Freeze 명령 뒤에 1행이 더 기록되고 멈춘다.
  - 후처리에서 KCNTOMS 간격으로 빠진 행이나 겹친 행을 검사한다.
- `startA` 때 기존 `PARAMLOG.log`가 `PARAMLOG_OLD.log`로 바뀐다. 그 전 로그는 사라지므로 **실행마다 `mv`한다.**
- 3600행마다 파일이 나뉜다. **`startA` 이후 누적 행 수 기준**이라 시나리오 중간에서도 나뉜다(파일럿에서 `AXBD_s003`, `TCS_s003`의 `.part1.log`. 행 손실 없음). 자정을 넘기는 실행은 피한다.
- 형식은 탭 구분 고정폭이다. `h : m : s` 줄 다음에 값이 10개씩 여러 줄로 이어진다.
- ⚠️ 실수는 **소수 둘째 자리까지만** 기록된다.
- ⚠️ 변수는 **최대 1000개**(전체 DB 2216개), 이름은 11자 이하다. **없는 이름이 섞이면 그 열이 빠져서 열이 밀린다.** 목록은 반드시 `src/initDb.C`의 이름으로 검증한다.
- `KCNTOMS`는 목록 맨 앞에 넣는다. 트립은 `KRXTRIP`이 0→1로 바뀌는 행이다. `TIMSIM`은 항상 0이라 쓸 수 없다.
- 고속 실행(`CNS_PACE_MS`)을 쓰면 ParamLogger가 1초 1행을 보장하지 못한다. 별도의 기록 수단(공유 메모리 직접 읽기 등)과 묶어야 한다 → [보류].

---

## 4. AOP 5종 주입 방법 [L13 + 조사]

| 라벨 | 이름 | 주입 방식 | 대상 | 강도 (강의) | 사전 조작 (AUTO→MANUAL) |
|---|---|---|---|---|---|
| `POSRV[VO]` | 가압기 POSRV 누설 (PV445 개도 고착) | SET_PID (변수 절대값 고착) | `BPORV`: PORV 개도 (0=닫힘, 1=전개) | **0~1** | PV445 MANUAL: **`KSWO115 = 1`** (테스트 3 A2에서 검증: `BPORV` 유지) |
| `AXBD[LK]` | 보조건물 내 누설 (충전 배관) | Malfunction **#38** | — | **1~100** | 없음 |
| `LTDN[LK]` | 유출수 유로 누설 (재생열교환기) | Malfunction **#36** | — | **1~100** | 없음 |
| `LTHX[LK]` | CVCS 유출수 열교환기 누설 | Malfunction **#37** | — | **1~100** | 없음 |
| `TCS[VC]` | 고압터빈 제어밸브 비정상 닫힘 | SET_PID (변수 배율 고착) | `BHTV`: HP 터빈 제어밸브 개도. **정상값 0.87(0~1 비율)이 관찰됨** | **1~100**. **s = 닫힌 정도(%)**, `BHTV = 0.87 × (1 − s/100)` [팀 결정] | 터빈 부하 제어 MANUAL: **`KSWO228 = 1`** (테스트 3 A2에서 검증: `BHTV` 유지) |

- 11/27 테스트에서 MANUAL 후보 변수는 모두 0(AUTO)이었다.
- **생산 방식은 강의 방식이 기본이다**: KSWO 스위치로 MANUAL 전환 + SET_PID. [팀 결정, 2026-11-27]
- 테스트 3 결과 [실행으로 확인, 11/27] (`notes` 12장)
  - `KPORVM`/`KLDM`을 직접 쓰면 실패한다. **`KSWO115`/`KSWO228`을 쓰면 `BPORV`/`BHTV`가 유지된다.** IC 2 로드는 스위치도 0으로 되돌린다.
  - ⚠️ **터빈 MANUAL은 POSRV 증상을 바꾼다.** PORV가 열려 압력이 떨어지면 OTΔT 런백(`KRUNBK`=1)이 일어난다. 터빈이 AUTO일 때만 `BHTV`가 줄어든다(테스트 3 A3, t≈45). → **사전 조작은 그 AOP에 필요한 스위치만 한다** [팀 결정, 2026-11-27]: POSRV는 `KSWO115=1`만, TCS는 `KSWO228=1`만, Malfunction 3종(AXBD·LTDN·LTHX)은 사전 조작 없음. IC 로드 뒤 **Freeze 상태에서 Run 전에** 설정한다.
  - 정상 운전에서 사전 조작은 물리 변수를 바꾸지 않는다. 바뀌는 것은 모드 변수와 표시등뿐이다(아래 "모델 입력 제외 후보").
  - TCS s = 10: 터빈 출력이 즉시 −8%, 원자로 출력은 약 93%가 된다. 300초 안에 트립은 없다.
- 소스에서 확인한 것 [조사, 11/27]
  - `KPORVM`은 매 스텝 `KPORVM = KSWO(115)`로 다시 쓰인다(`sources/intface/pacpan_pacswt.f:553`). `KLDM`도 `KLDM = KSWO(228)`로 다시 쓰인다(`:871`). 그래서 `KPORVM`/`KLDM`을 직접 바꾸면 효과가 없고, **스위치 `KSWO115`/`KSWO228`을 써야 한다.** `KLJ13`/`KLJ38` 경로는 주석 처리돼 있다.
  - MANUAL에서는 버튼(증감 토글) 입력이 없으면 `BPORV`/`BHTV`가 그대로 유지된다(`przsyd_przcon.f:375-400`, `turbsd_cntvlv.f:251-262`).
  - 다른 방법도 있다.
    - Malfunction **#15**: AUTO에서 `BPORV = 강도 × 0.01`로 고정하고, 차단밸브 HV6을 강제로 연다.
    - Malfunction **#57**(강도 1): 제어밸브가 고착돼 `BHTV` 계산을 건너뛴다.
    - Malfunction **#56**: `BHTV = 0`
    - 이 방법들은 테스트 3(A3/A4)에서 비교용으로만 확인한다.
  - **Malfunction 강도는 %다**(`cvcsyd_norlsd.f`).
    - #38은 정상 충전유량 `WCHGNO`의 강도%만큼 새어 나간다(`:743`).
    - #37은 순 유출유량의 강도%만큼 줄인다(`:379`).
    - #36은 RHX 출구온도식에 강도%가 들어간다(`:289`).
    - ⚠️ 정상 운전에서 `WCHGNO`가 7에서 2 kg/s로 줄어든다. 그래서 **#38은 같은 강도라도 주입 시각이 늦을수록 누설량이 작다.**

### 모델 입력 제외 후보 [테스트 2·2b·3, 11/27]
기록은 계속 하지만 모델 입력으로는 쓰지 않을 후보다. 근거 파일은 `logs/test3_C_vs_2b_changed_vars.tsv`, `logs/test2_vs_2b_compare.txt`다.
- **사전 조작 흔적**(사전 조작 여부에 따라 처음부터 값이 다름. 평가 데이터의 사전 조작 여부를 모르므로 제외): `KSWO115`, `KSWO228`(목록 밖), `KPORVM`, `KLDM`, `KLAMPO110`(PORV MANUAL), `KLAMPO250`(MW ACTUAL MANUAL)
- **실행마다 흔들리는 변수**(같은 조건인데도 값이 다름): `PNCGAS`, `PCOND`, `PVAC`, `ZINST107`(복수기 진공), `TCIRCD`(제어봉 스텝 타이머), `KLAMPO253`(깜빡이는 경보)
- **시간·상태 변수**(5-1): `KCNTOMS`, `KFZRUN`, `KRXTRIP`, `KTBTRIP`, `KMALFU`, `KTIMSC`, `TDELTA`
- **원칙 [팀 결정, 2026-11-27]: 모델 입력은 실제 발전소에서 측정 가능한 변수만 쓴다.** 기록(984개)은 모두 유지한다.
  - 전체 분류는 **`lists/model_input_exclude_v1.tsv`**(이름, 분류, exclude/review, 이유)에 있다. 생성 스크립트는 `scripts/make_model_input_exclude.py`다.
  - 분류: `status`(시간·상태), `preop`(사전 조작 흔적), `malf`(고장 직접 변수), `run_varying`(실행마다 흔들림), `dummy`, `internal`(엔탈피·질량·적분기·제어기 오차·노심 내부값 등), `inject_target`
  - **`WNETCH`(순 충전유량)는 제외한다** [팀 결정]. `WCHGNO*KMALFU(38)%`가 식에 바로 들어가는 내부 수지값이다(`cvcsyd_norlsd.f:743`). 같은 이유로 `WNETLD`(#37, `:379`)도 제외한다.
  - v1 결과: exclude 190, review 24, keep 770. review(팀이 정할 것): `BPORV`/`BHTV`(주입 대상), `WPORV`/`WPRZSV`/`WPRTBL`(방출 유량, 실제 유량계 없음), 탱크 붕소 농도, PI 제어기 출력 등
- 참고: 켜짐/꺼짐 신호(히터, 경보, `BTV143` 등)는 1~2초 안에서 시점이 어긋날 수 있다. 제외할 정도는 아니다.

### 강의에 나온 증상 [L13]: 변수 선정 참고용
- **POSRV[VO]**
  - 가압기 압력이 내려간다.
  - PRT(가압기 방출탱크) 온도와 압력이 오른다.
  - 히터는 켜지고 살수는 닫히는 방향으로 제어된다.
  - 많이 열리면 저압 트립까지 간다.
- **AXBD[LK]**
  - 충전 제어밸브 개도와 충전유량이 가압기 수위보다 먼저 변한다.
  - 이어서 가압기 수위가 변한다.
- **LTDN[LK]**
  - 재생열교환기를 나가는 유출수 온도, 유출 열교환기 출구온도, 충전 출구온도가 변한다.
  - 유량과 가압기 수위가 변한다.
  - **약한 누설(약 13~19% 이하)은 정상과 구분하기 어렵다.**
- **LTHX[LK]**
  - 유출 열교환기 출구온도가 변한다.
  - 유출이 줄어 가압기 수위와 충전이 변한다.
  - VCT로 돌아오는 유량과 VCT 수위가 변한다.
  - 실제 발전소에서는 CCW(기기냉각수) 쪽 방사선과 서지탱크 수위로 드러난다.
- **TCS[VC]**
  - 터빈으로 가는 증기유량과 발전기 출력이 줄어든다.
  - 증기발생기 압력과 냉각재 평균온도가 오른다.
  - 원자로 출력은 그 뒤를 따라 감소한다.

---

## 5. 데이터 생산 계획

### 5-1. 원칙
- **기록 변수는 최대 1000개**라서 전부(2216개)는 못 남긴다. 아래 기준으로 1000개 이하 목록을 만들어 **모든 시나리오에서 같은 목록**을 쓴다. 모델 입력 변수는 나중에 이 안에서 고른다. [조사 + 제안]
  - 우선순위: AOP 5종 관련 계통(가압기, PRT, CVCS 충전·유출·VCT, 재생/유출 열교환기, CCW, 보조건물·격납건물 방사선, 터빈·증기·발전기 출력, 증기발생기, 원자로 출력·온도) → 계측기 지시값(`ZINST*`) → 그 밖의 변하는 변수
  - 시간·상태 변수(`KCNTOMS`, `KRXTRIP`, `KFZRUN`, `KMALFU`, MANUAL 후보들)도 포함한다. 단 이 변수들은 모델 입력에는 쓰지 않는다.
  - 목록은 `initDb.C` 이름으로 검증하고, `lists/log_vars_v1.dat`로 버전을 관리한다.
- 데이터 분할은 **시나리오(run) 단위**로 한다. [L10-11]
- 각 시나리오에 **고장 전 정상 구간**을 포함한다. 주입 시각은 **60~180초 사이 무작위 정수**다. [공지 조건에 맞춤]
- 기록은 **주입 후 300초**까지 한다. 트립이 나면 **트립 후 15초**에서 끝내고 트립 시각을 기록한다. 시나리오 길이는 서로 달라도 된다. 학습에는 트립 시각까지만 쓴다. [공지 조건에 맞춤]
- 같은 강도를 반복할 때는 **주입 시각을 반드시 다르게** 한다. CNS는 같은 조건이면 같은 결과가 나온다(테스트 2b에서 거의 결정론적임을 확인).
- **IC 직후의 드리프트는 정상으로 본다.** [팀 결정, 2026-11-27]
  - snapshot1(100%)을 불러온 뒤 480초 동안 다음 변화가 일어난다. 이것은 snapshot1 자체의 동특성이다(테스트 2·2b).
    - 제어봉 삽입
    - 충전유량 감소(7 → 2 kg/s)
    - 유출 온도 상승과 L/D HX 출구온도 경보(약 293초)
    - 340초 이후 가압기 압력 하강
  - 근거: 수업 L15 데이터의 NORMAL 60개(연속 5시간, 같은 100% IC에서 시작)에도 같은 궤적이 있다. 가압기 압력이 0초 15.47 → 100초 15.60 → 480초 15.21 MPa로 우리 테스트와 일치한다.
  - → **평가 데이터도 IC를 불러온 직후부터 기록된 것으로 판단한다.** 우리 데이터도 IC 직후 0초부터 기록하고, 앞부분을 잘라내지 않는다.
- **시나리오 사이에 `stopA`/`startA`로 재시작하지 않는다.** IC 로드로 상태가 초기화된다(테스트 2b). [팀 결정, 2026-11-27]
  - 단 테스트 3에서 malfunction이 IC 로드로 지워지지 않는 것으로 나오면 이 결정을 다시 본다.
- **NORMAL은 추가로 돌리지 않는다.** [팀 결정, 2026-11-27]
  - 테스트 2b 기록 `raw/TEST_normal_fresh-ic2_480s_r01.log`를 **`NORMAL_r01`**로 쓴다(`raw/` 파일은 그대로 두고, `runs/`와 `metadata.csv`에서 이 이름으로 등록한다).
  - CNS가 결정론적이라 같은 조건으로 다시 돌려도 같은 데이터가 나온다.
  - 정상 데이터의 다양성은 나중에 **노이즈 증강**으로 만든다.
  - 30분 정상 운전(드리프트가 가라앉는지, 트립까지 가는지 보는 것)은 우선순위가 낮다. 시간이 남으면 한다.
- 사전 조작(MANUAL 전환) 방침 [팀 결정, 2026-11-27]: 강의 방식(KSWO + SET_PID). **그 AOP에 필요한 스위치만** 한다. POSRV는 `KSWO115=1`, TCS는 `KSWO228=1`, 나머지는 없음. IC 로드 뒤 Freeze 상태에서 Run 전에 설정한다(4장).

### 5-2. 한 시나리오의 절차 (예정) [조사 기반 제안]
1. Freeze 상태 확인 → `ic_num = 2`(100%) 불러오기
2. 사전 조작 SET_PID(Freeze 상태): POSRV는 `KSWO115=1`, TCS는 `KSWO228=1`, Malfunction은 없음
3. Malfunction이면 Run 직전에 `delay = 주입초`로 opcode 4를 보낸다.
4. Run → (SET_PID 고장이면 주입초에 보낸다) → 종료 조건까지 대기
5. Freeze → `PARAMLOG.log`를 `raw/`로 `mv`. `startA`/`stopA`는 일괄 실행의 처음과 끝에만 한다(IC 로드가 상태를 완전히 초기화함, 테스트 2b).
   - IC를 다시 불러오면 같은 `PARAMLOG.log`에 헤더 없이 이어 쓰고 `KCNTOMS`가 0 근처로 돌아간다(테스트 2). → 한 파일에 여러 시나리오가 이어 붙으므로 **`KCNTOMS`가 줄어드는 행에서 나누거나**, 시나리오마다 Freeze 상태에서 파일을 옮긴다(옮긴 뒤 ParamLogger가 새 파일을 만드는지는 미확인).
6. 실제 주입 시각을 검증해서 `metadata.csv`에 기록한다.
   - ⚠️ DB에서 이름으로 읽을 수 있는 `KMALFU`(`LM24IN[3]`)는 배열의 **첫 칸(1번 malfunction)뿐**이다. #36~38의 칸에는 DB 이름이 없어서 ParamLogger로 기록할 수 없다. → **`KMALFU`로는 Malfunction 발동을 검증할 수 없다.** [조사, 11/27]
   - Malfunction은 `action.log`의 수신 시각 + delay로 예상 시각을 구한다. 그다음 증상 변수(충전·유출 유량, 열교환기 출구온도 등)가 처음 바뀐 행으로 확인한다.
   - SET_PID 고장은 대상 변수(`BPORV`, `BHTV`)가 바뀐 행으로 확인한다.

### 5-3. 2단계 생산 [팀 결정, 2026-11-27]
CNS가 실시간(1배속)으로 돌아서 시나리오 1개에 약 8~9분이 걸린다. 그래서 **파일럿으로 경계 강도를 찾은 다음, 그 근처를 촘촘하게** 만든다.

**1차: 파일럿 (27개 = 고장 25개 + AXBD 반복 2개, 약 3.3시간)**: `scenarios_plan.csv`, 생성 `scripts/make_pilot_plan.py`
| 종류 | 강도 5단계 (약함 → 강함) |
|---|---|
| AXBD (#38), LTDN (#36), LTHX (#37) | `3, 10, 20, 50, 100` |
| POSRV (`BPORV`, 0=닫힘) | `0.02, 0.05, 0.1, 0.3, 1.0` |
| TCS (`BHTV`) | s = `1, 3, 10, 30, 90` [팀 결정, 11/27], 즉 `BHTV = 0.87 × (1 − s/100)` = 0.8613, 0.8439, 0.783, 0.609, 0.087 (4장 정의) |
| NORMAL | **추가 실행 없음.** 테스트 2b 기록을 `NORMAL_r01`로 쓴다(5-1) |

- 파일럿이 끝나면 AOP별로 주요 변수를 정상 실행과 겹쳐 그린다. 그리고 **어느 강도부터 정상 범위를 벗어나는 변화가 300초 안에 나타나는지(경계 강도)** 찾는다.

**2차: 본 생산 (60~80개, 약 9~12시간)**
- AOP마다 **경계 강도 근처를 촘촘하게** 잡는다(예: 경계 15 → `8, 11, 13, 15, 17, 20, 25`). 경계보다 조금 약한 강도도 2~3개 포함한다.
- 강한 쪽은 2~3개로 듬성듬성 잡는다.
- 중요한 강도는 주입 시각을 바꿔서 1~2번 더 돌린다.
- ~~NORMAL은 총 15개 안팎으로 만든다.~~ → **삭제**(11/27 결정). NORMAL은 `NORMAL_r01` 하나와 노이즈 증강으로 대신한다(5-1).
- 구체적인 목록은 파일럿 결과를 보고 `scenarios_plan.csv`로 확정한다.

**배속(`CNS_PACE_MS`)** [보류]
- 연구실 선배에 따르면 되긴 하지만 복잡하다.
- 실시간으로 충분하면 쓰지 않는다.

---

## 6. 저장 형식과 파일명 [제안]

```
aop_data/
├── CLAUDE.md
├── notes/cns_interface.md   # CNS 인터페이스 조사·테스트 기록
├── lists/                   # 기록 변수 목록 버전 (log_vars_v1.dat …)
├── scenarios_plan.csv       # 돌릴 시나리오 목록 (계획)
├── metadata.csv             # 실제로 끝난 시나리오 기록 (결과)
├── raw/                     # CNS 원본 로그. 절대 수정하지 않음
├── runs/                    # 정리된 CSV: 1초 1행, 기록 변수 전체 (+ KCNTOMS 유지)
├── contest_format/          # 평가 형식 CSV: KCNTOMS 제거 + 정답표 (file,label,inject,end)
├── scripts/                 # cns_udp.py, parse_paramlog.py, 일괄 실행·후처리
├── backup/                  # 설치 폴더 파일 원본 백업
└── logs/                    # 실행 로그
```

- 파일명: `{종류}_{강도}_{주입초}_{반복번호}`
  - 종류는 `NORMAL`, `POSRV`, `AXBD`, `LTDN`, `LTHX`, `TCS` 중 하나다. 대괄호는 쓰지 않는다.
  - 예: `LTDN_s015_i097_r01.csv`, `POSRV_s0.05_i142_r01.csv`, `NORMAL_r03.csv`
  - 테스트 로그는 `TEST_` 접두어를 붙여 학습 데이터와 구분한다.
- **후처리는 `scripts/make_metadata.py` 하나로 한다**(읽기만 함. 다시 돌리면 전부 새로 만듦, 약 30초). 출력:
  - `runs/<name>.csv`: 1초 1행, 기록 변수 984개 전체(`KCNTOMS` 포함). `.partN` 조각은 합친다. 값은 로그 문자열 그대로다.
  - `contest_format/<name>.csv`: `KCNTOMS`를 빼고 983열, 첫 행 = 0초, **평가 종료 행(`end_row`)까지만** 둔다(트립 시나리오는 트립 행까지).
  - `contest_format/answers.csv`: `file,label,inject,end`. **값은 행 번호 기준 초**다(아래 시간 정의). NORMAL은 `inject`가 비어 있다.
  - `metadata.csv`, `logs/inject_vs_onset.csv`(비교표), `logs/onset_detail.txt`(변수별로 먼저 벗어난 순서)
- 시간 정의(모두 첫 행 기준)
  - `*_s`: KCNTOMS 기준 모의 초, `(KCNTOMS − 첫 행 KCNTOMS)/5`
  - `*_row`: 행 번호 기준 초(행 i = i초). ParamLogger 주기가 약 1.004초라 KCNTOMS 간격이 가끔 6이 된다. 그래서 `*_s`보다 **최대 약 2초 작다.** 평가 CSV에는 시간 열이 없으므로 정답표에는 `*_row`를 쓴다.
- `metadata.csv`의 열: `file, label, severity, inject_s, inject_row, inject_src, inject_check, onset_obs_s, onset_obs_var, onset_strict_s, onset_strict_var, onset_noise1_s, onset_noise1_var, end_s, end_row, n_rows, contest_rows, trip, trip_s, ic_num, preop, log_vars_version, date, raw, note`
- **`inject_s` = 실제 주입 시각** [팀 결정, 2026-11-28]
  - Malfunction: `action.log`의 MALF delay와 수신 시점 모의 시각(Freeze 중이라 0)으로 발동 스텝 `KC = 5×delay − 1`을 구한다. 직접 변수(`WNETCH`/`WNETLD`/`URHXUT`)가 그 스텝 직후 행에서 튀거나(jump) 추세가 꺾이는(trend) 것으로 검증한다. LTDN_s015는 trend로 검증된다(#36 강도에 따라 `URHXUT` 변화 방향과 크기가 다름).
  - SET_PID: 값을 보낸 시각(`set_wall_s`). **`action.log`의 DIRECT CHANGE 수신 기록**(벽시계·값·모의 시각 일치)으로 검증하고, 대상 변수가 바뀐 행으로도 확인한다. 기록 정밀도(0.01) 밑의 변화(`POSRV_s0.005`: 0.005가 0.00으로 기록됨)는 action.log로만 검증하고 `onset_obs_s`를 비운다.
  - 89개 모두 검증 ok
- 증상 시각(정답으로 쓰지 않는다)
  - `onset_strict_s`: 모델 입력 후보(keep 770개) 중 **NORMAL_r01 궤적**(같은 KCNTOMS로 보간)에서 처음 벗어난 변수. 임계값은 max(3 × 주입 전(5초~주입) 최대 차이, 0.011)이고, 3행 연속 넘은 첫 행이다.
  - `onset_noise1_s`: 위 임계값과 정상값의 1% 중 큰 값을 기준으로 한 같은 계산
  - `onset_obs_s`: run_batch QC의 `inject_obs_s`(단일 증상 변수 기준). **LTDN은 `onset_strict`로 바꿨다**[2026-11-28].
- 같은 시나리오를 다시 돌리면 덮어쓰지 않고 반복번호를 올린다. 이미 끝난 시나리오는 건너뛸 수 있게 만든다.

---

## 7. 진행 상황과 다음 할 일

### 끝남
- [x] 탐색: UDP 7002 인터페이스, ParamLogger, snapshot 목록 (`notes/cns_interface.md` 1~8장)
- [x] 1차 실행 테스트(11/27): UDP로 Freeze/IC/Run 동작, IC 2에서 100% 출력, 1초 1행 기록, stopA 정상 (`notes` 9장)
- [x] 생산 방식 결정: 실시간 + UDP + ParamLogger, 2단계 생산(5-3)
- [x] 테스트 2(11/27): 기록 변수 v1(984개) 정상 기록, IC 번호 대응 확정(`ic 3`→90%), IC 재로드 시 같은 로그에 이어 쓰고 `KCNTOMS` 리셋. **ic 2 이후 480초는 정지 상태가 아니다**(제어봉 계속 삽입, 충전유량 7→2 kg/s, 유출 온도 상승과 L/D HX 출구온도 경보, 340초 이후 가압기 압력 하강). (`notes` 10장, `logs/test2_normal_ic2_480s_timeseries.png`)
- [x] 테스트 2b(11/27): 새로 켠 직후 ic 2 → 480초. 테스트 2와 **같은 궤적**이다(주요 13개 차이가 변동 범위의 0~1.2%). → 드리프트는 **snapshot1 자체의 것**이고, IC 로드는 상태를 완전히 초기화하며, CNS는 거의 결정론적이다. **시나리오마다 `stopA`/`startA`는 필요 없다**(단 malfunction이 IC로 지워지는지는 테스트 3에서 확인). (`notes` 11장, `logs/test2_vs_2b_normal_ic2_overlay.png`)
- [x] 테스트 3(11/27): MANUAL은 `KSWO115`/`KSWO228` + SET_PID로 유지된다. 사전 조작은 정상 운전의 물리 변수를 바꾸지 않는다(표시등·모드 변수만 바뀜 → 4장 제외 후보). TCS s=10은 즉시 뚜렷하다. #38은 예상 시각(t=90.0)에 발동하고 강도는 %다. **IC 재로드로 고장이 지워진다**(재시작 불필요 확정). (`notes` 12장, `logs/test3_*.png`)
- [x] 결정(11/27, 2차): 사전 조작은 AOP별 필요한 스위치만 한다(POSRV `KSWO115`, TCS `KSWO228`, Freeze 상태에서 Run 전). 모델 입력은 측정 가능한 변수만 쓴다(`WNETCH` 제외, `lists/model_input_exclude_v1.tsv`). TCS 파일럿 s = 1, 3, 10, 30, 90. 파일럿 `scenarios_plan.csv` 27개(seed 20261127, 60~180초를 27구간으로 나눠 1개씩 뽑고 섞음. AXBD 반복 2개는 r01과 60초 이상 떨어뜨림)
- [x] 결정(11/27): IC 직후 드리프트는 정상으로 본다(L15 NORMAL 데이터와 일치). 시나리오 사이에 재시작하지 않는다. NORMAL은 테스트 2b를 `NORMAL_r01`로 쓰고 추가로 돌리지 않는다. 정상 다양성은 노이즈 증강으로 만든다(5-1).

- [x] 파일럿 27개(11/28 03:39 끝): 실패 0, 빠진 행 0. 분석은 `scripts/analyze_pilot.py` → `logs/pilot_summary.csv`, `logs/pilot_<AOP>_{overlay,dev}.png`. 노이즈 없는 기준으로는 **모든 AOP의 최약 강도도 20초 안에 정상에서 벗어난다**(경계 < 파일럿 최소 강도).
- [x] 본 생산 62개(11/28 11:59~19:12, `scenarios_plan_main.csv`, seed 20261128, 생성 `scripts/make_main_plan.py`): 성공 62, 실패 0, 빠진 행·겹친 행·깨진 행 0. 로그 `logs/nohup_main.out`, `logs/batch_20261128_1159.log`
- [x] 후처리(11/28): 모두 90개(파일럿 27 + 본 생산 62 + NORMAL_r01). AXBD 21, LTDN 18, LTHX 18, POSRV 16, TCS 16, NORMAL 1개. 트립 8개(POSRV 0.07·0.1·0.15·0.2·0.3·0.5·1, TCS s90). 결과는 6장 형식이다(`runs/`, `contest_format/`, `metadata.csv`)
  - 실제 주입 → 증상 지연(중앙값/최대, 초, `logs/inject_vs_onset.csv`)
    | AOP | strict(정상 궤적과 조금이라도 다름) | noise1(1% 기준) | 처음 벗어나는 변수(strict) |
    |---|---|---|---|
    | POSRV | 0.9 / 1.1 | 0.9 / 1.1 | `KLAMPO112`, `BPRZSP` |
    | TCS | 0.7 / 1.2 | 0.8 / 1.8 | `CAUTRDC`, `PHPTIN`, `PLPTIN` |
    | LTDN | 0.5 / 0.8 | 0.6 / 15.8 | `UCCWNR`(L/D HX CCW 출구온도) |
    | LTHX | 0.6 / 0.8 | 0.6 / 150.4 | `BPV145`, `PLETDB` |
    | AXBD | 3.2 / 41.4 | 8.8 / 137.8 | `PPRZ`, `PLETIN` |
  - **AXBD가 가장 어렵다.** 충전 제어가 누설을 보상해서 약한 강도(s1~s5)는 noise1 기준으로 18~138초 늦게 드러난다. LTHX_s001(noise1 150초)과 LTDN_s015(noise1 15.8초)도 약하다.
  - **POSRV s0.005/s0.01도 증상이 보인다**: strict 기준 주입 1초 뒤부터 각각 118/218개 변수가 벗어난다. `KLAMPO112`(PORV OPEN 등)=1, `WSPRAY`/`ZINST66`(살수 유량) 5초 안에 −34~−100%, `PPRZ`/`ZINST65` +30초 −0.27%(s0.005)/−0.84%(s0.01), `UPRT`(PRT 온도) +120초 +2.7%/+5.4%. `WPORV`(review)는 0.36/0.73 kg/s

### 다음 (순서대로)
1. ~~**일괄 실행**~~ (파일럿 끝남. 아래는 참고용): 검증 끝남(11/27 23:49, `POSRV_s0.1_i120_r01`: 193행, 빠진 행 0, BPORV 0.1 도달 t=118.6, 런백 t≈130, 트립 t=176.8 → 트립+16초에 종료, mv 후 로그 재생성 확인). → 사용자가 `nohup`으로 전체 실행(남은 26개)
   - 데이터 시간축(첫 행 = 0초)은 Run 기준보다 약 1.4초 늦다(첫 행 `KCNTOMS`=7). 정답 주입 시각은 `inject_obs_s`가 아니라 `scripts/make_metadata.py`가 계산한 `metadata.csv`의 `inject_s`를 쓴다(6장).
   - `startA` 직후 ParamLogger가 값 없는 행 1개짜리 `PARAMLOG.log`를 만든다 → 스크립트가 `logs/straggler_*.log`로 옮긴다(무해).
   - 사용: `nohup python3 scripts/run_batch.py > logs/nohup_batch.out 2>&1 &`. 끝난 시나리오(`raw/<name>.log` 있음)는 건너뛴다. 멈추려면 `touch logs/STOP_BATCH`(지금 시나리오 끝나고 stopA)
   - 시나리오마다 Freeze 상태에서 `PARAMLOG.log`를 `raw/<name>.log`로 옮긴다(3600행 분할 조각은 `raw/<name>.partN.log`). 두 번째부터는 헤더 없는 파일이 생기므로 `scripts/paramlog_rows.py`(이름은 `lists/log_vars_v1.dat`)로 읽는다.
   - QC는 `logs/batch_runs.csv`에, 진행 로그는 `logs/batch_<stamp>.log`에 쌓인다. 실패한 시나리오의 로그는 `raw/failed/`로 간다.
2. **모델 입력 review 24개 결정**(`lists/model_input_exclude_v1.tsv`의 review)
3. ~~본 생산~~ → 끝남(아래 "끝남")
4. ~~후처리~~ → 끝남. **스타터 키트 `contest.py`로 `contest_format/`을 읽어 보는 확인이 남았다**(키트가 서버에 없음). 확인할 것: 소수 `inject`/`end`를 받는지, 파일 안의 행을 `end`에서 잘라 쓰는지
5. **모델 입력 결정 추가**: keep에 들어 있는 고장 직접 표시 변수 → `KLAMPO112`(PV445 PORV OPEN 표시등: POSRV 주입 즉시 0→1, s0.005도 1), `ZINST104`(HP 터빈 제어밸브 %: BHTV 지시값). 실제 발전소에서도 보이는 표시라 keep이 맞을 수 있지만, 이 변수 하나로 판정이 끝나므로 팀이 정한다.

### 아직 모름 (상세는 `notes` 8장)
- 평가용 정상 시나리오가 사전 조작된 상태인지 → 정상 운전에서는 표시등·모드 변수만 다르다(테스트 3 c). 이 변수들을 입력에서 빼면 조교님께 물어볼 필요는 없다. 단 POSRV 평가 데이터에서 터빈이 MANUAL이었는지(런백 여부)는 모른다.
- ~~Malfunction 강도(option)의 의미~~ → %다(4장). 유효 범위(1~100 밖)는 미확인
- 실시간 ParamLogger에서 행이 빠지거나 겹치는 빈도
- 공유 메모리 직접 읽기(고속 실행용 기록 수단) 가능성 [보류]
