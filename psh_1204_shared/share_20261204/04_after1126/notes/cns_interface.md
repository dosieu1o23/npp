# CNS 자동화 인터페이스 조사 노트 (server2)

* 조사일: 2026-11-27. **읽기 전용**으로 조사했다. 시뮬레이터 실행 0회, 설치 폴더 파일 수정 0건.
* 경로 약어
  * `SRV` = `~/FastCNS_RL/cc/ihs/dev/server2`
  * `SIM` = `SRV/simulator`
* 근거 표시
  * **[소스]**: C/Fortran 소스에서 확인했다.
  * **[바이너리]**: 실제 실행 파일을 `objdump`/`strings`/`nm`으로 확인했다. 소스보다 실행 파일이 새것(2025-04)이라 따로 확인했다.
  * **[로그]**: 기존 로그 파일에서 확인했다.
  * **[추정]**: 확인하지 않은 가설이다.
* 조사 당시 상태: CNS 프로세스는 돌고 있지 않았다(`ps`로 확인). `ipcs -m`에 있던 세그먼트는 key가 0x0이라 CNS 것이 아니다(GNOME 등).

---

## 0. 결론 요약

| 기능 | 자동화 통로 | 확실도 |
|-|-|-|
| Run / Freeze | UDP 7002, opcode 1 | 소스+바이너리 |
| 초기 조건(snapshot) 불러오기 | UDP 7002, opcode 2 (**번호가 1 밀림**, 아래 참고) | 소스+바이너리 |
| Malfunction (번호·강도·delay) | UDP 7002, opcode 4 | 소스+바이너리 |
| Direct Change (변수 값 쓰기) | UDP 7002, opcode 7 | 소스+바이너리 |
| Time scale | UDP 7002, opcode 5 (**쓰지 말 것**, 아래 참고) | 소스 |
| 고속 실행 | 환경변수 `CNS_PACE_MS` (bihs_main 페이싱 패치) | 소스+바이너리, 동작은 미검증 |
| 데이터 기록 | ParamLogger → `PARAMLOG.log` (실시간 속도일 때만 1초 1행) | 소스+로그 |

**GUI 클릭(xdotool)은 필요 없다.** 단, xdotool은 설치돼 있지 않다.
Instructor Console이 하는 일(공유 메모리 `SysVars`/`MasuVars`/`Ondb1`에 값 쓰기)을 `DCSReadComm`도 똑같이 한다.

---

## 1. UDP 7002 명령 형식

### 근거 파일
* `SRV/src/DCSReadComm.C`: 수신 루프 `CnsReadThr()`, 처리 함수 `processData()`, 각 동작 함수 **[소스]**
* `SRV/include/DCSComm.h`: opcode 상수와 `CNSCNTLMSG` 구조체 **[소스]**
* `SRV/src/SendToCNS.C`: 조교/개발자가 남긴 송신 예제 클라이언트 **[소스]**
* `SIM/DCSReadComm` 바이너리: `openUdpSock`에서 `htons(0x1b5a)`, 즉 7002를 확인했다 **[바이너리]**
* `SIM/RtScheduler.ini`: `DCSReadComm`이 시뮬레이터와 함께 자동으로 뜬다 **[소스]**

### 소켓
* `DCSReadComm`은 UDP **7002** 포트를 **INADDR_ANY**(모든 인터페이스)에 bind한다.
  * 그래서 같은 서버에서 `127.0.0.1:7002`로 보내면 된다 **[추정: bind 주소로 보면 확실하다]**.
* 응답(ack)은 없다. 수신한 명령은 `SIM/action.log`에 한 줄씩 추가된다. 이걸로 수신 여부를 확인할 수 있다.
* 서버마다 포트가 다르다(server1 = 7004, server10 = 7018 등). 공유 메모리 key도 서버마다 다르다(server2 ONDB_KEY = 0x6F6E6463). 그래서 server2만 건드린다.

### 메시지 구조 `CNSCNTLMSG` (112바이트, little-endian, 패딩 없음)

| 순서 | 필드 | 타입 | 비고 |
|-|-|-|-|
| 1 | opcode | int32 | 1=RUN_FREEZE, 2=INITIAL_CONDITION, 3=SNAPSHOT(저장), 4=MAL_FUNCTION, 5=TIME_SCALE, 6=ONE_STEP, 7=SET_PID |
| 2 | run_freeze | int32 | 1=Run, 0=Freeze |
| 3 | ic_num | int32 | 초기 조건 번호 |
| 4 | snap_num | int32 | (저장용. **쓰지 않는다**) |
| 5 | malf_num | int32 | 1~79 |
| 6 | malf_option | int32 | 강도 |
| 7 | malf_delay | int32 | 초 |
| 8 | time_scale | int32 | 0~4 |
| 9 | ival | int32 | SET_PID 정수값 |
| 10 | one_step | int32 | |
| 11 | sig_type | int32 | 실제로는 무시된다. DB의 타입을 따른다 |
| 12 | fval | float32 | SET_PID 실수값 |
| 13 | pid | char[32] | 변수 이름, NUL로 끝남 |
| 14 | snap_desc | char[32] | |

파이썬 표현은 `struct.pack('<11if32s32s', ...)`이고 크기는 112바이트다. opcode 값은 `DCSComm.h`의 `RUN_FREEZE=1` 계열을 쓴다. 같은 파일의 `CONTROLCMD=0x20000000` 계열은 이 수신기에서 쓰이지 않는다.

### opcode별 동작 (`DCSReadComm.C`)

* **RUN_FREEZE (1)**
  * `MasuVars->run`과 `SysVars->Activate_RUN/FREEZE`를 설정한다.
  * GUI(`src/mymain.cpp`)가 이 플래그를 보고 `KFZRUN`과 버튼 상태를 맞춘다.
  * 그러니 **Instructor Console(MMI 계열 GUI)이 떠 있어야 KFZRUN까지 바뀐다** **[소스. GUI 없이 되는지는 미확인]**.
* **INITIAL_CONDITION (2)**
  * **Freeze 상태에서만 동작한다.** Run 중이면 무시하고 action.log에 "Could not set IC in RUN"을 남긴다.
  * 동작: snapshot 파일을 `MasuVars`, `CnsVars`, `SmabVars` 공유 메모리에 그대로 `fread`한다.
  * ⚠️ **번호가 1 밀린다.** 원격 경로는 파일 이름을 `sprintf("snapshot%d.snap", i)`(i = 0부터)로 다시 만든다. 그래서 `ic_num = N`이면 `snapshot{N-1}.snap`을 읽는다. 바이너리 디스어셈블로 인자가 `i`인 것을 확인했다 **[바이너리]**.
  * GUI 경로(`src/myInitialSpan.cpp`)는 snaplist에 적힌 fname을 쓴다. 그래서 GUI의 1번은 `snapshot1.snap`이다.
  * **→ 원격으로 100% snapshot(`snapshot1.snap`)을 불러오려면 `ic_num = 2`를 보내야 한다.**
* **MAL_FUNCTION (4)**
  * 빈 슬롯(10개) 하나에 다음을 넣는다: `mal_count = delay×5`, `mal_int_n = 번호`, `mal_int_o = 강도`.
  * delay가 0이면 1로 바꾼다.
  * 엔진(`SRV/program/handler.f`)은 Run 중 매 스텝(1 스텝 = `KCNTOMS` +1 = 0.2초) count를 1씩 줄인다. count가 1이 되면 `KMALFU(번호) = 강도`로 발동한다.
  * 따라서 **delay는 명령을 받은 시점부터 센 상대 시간이고, 실제 발동은 약 delay − 0.2초 뒤다** **[소스]**.
  * GUI Malfunction 메뉴(`src/myMalfuncSpan.cpp`)도 같은 코드다. 그래서 GUI 결과와 동등하다.
  * Freeze 중에 넣으면 count가 줄지 않는다 **[추정: Run일 때만 handler가 호출됨, bihs_main.f]**.
* **SET_PID (7) = Direct Change**
  * `Ondb`에서 `pid`가 정확히 일치하는 변수를 찾는다. DB 타입(REAL/INTEGER)에 따라 `fval`이나 `ival`을 공유 메모리에 **한 번** 쓴다.
  * GUI Direct Change(`src/myChDirect.cpp`)도 같은 방식이다(`*Ondb1[index].fval = ...`).
  * delay 기능은 없다. 원하는 시각에 보내면 된다(Freeze/Run 전환 불필요).
  * 한 번만 쓰기 때문에 제어 로직이 AUTO이면 다음 스텝에 값이 덮어써질 수 있다. 그래서 MANUAL 사전 조작이 필요하다(아래 후보 변수 참고).
* **TIME_SCALE (5)**
  * `KTIMSC`와 `TDELTA`(적분 시간 간격)를 바꾼다. 0 → 0.02, 1 → 0.2(기본), 2 → 1.0, 3 → 10, 4 → 30.
  * `KCNTOMS`는 TDELTA와 관계없이 스텝당 +1이다(`sources/pwrdyn/auxsyd_ccwsyd.f:128`).
  * 그래서 time scale을 1이 아닌 값으로 바꾸면 **KCNTOMS/5가 실제 모의 시간과 어긋나고**, 물리 모델의 적분 간격도 바뀐다.
  * **→ time scale은 1로 두고, 속도는 `CNS_PACE_MS`로 조절하는 것이 맞다.**

### 사전 조작 후보 변수 (`SIM/db.txt`) **[추정: 어느 것이 실제로 효과가 있는지 미검증]**
* PORV(PV445) MANUAL
  * `KPORVM` "PORV CONTROL MODE (0:AUTO, 1:MANUAL)" (LM06IN(1))
  * 또는 스위치 입력 `KLJ13` / `KSWO115` "PORV AUTO/MANUAL"
* 터빈 부하 제어 MANUAL
  * `KLDM` "LOAD CONTROL IN MANUAL" (LM14IN(4))
  * 또는 `KLJ38` "MW ACTUAL AUTO/MANUAL". 강의 표의 "MW ACTUAL MANUAL"과 이름이 같다.
* 주입 대상
  * `BPORV` (REAL, PV445 개도)
  * `BHTV` (REAL, HP 터빈 제어밸브 개도, %)
* 상태 변수
  * `KRXTRIP` (원자로 트립 신호)
  * `KFZRUN` (0 = Run)
  * `KMALFU` (malfunction 상태)

---

## 2. ParamLogger / PARAMLOG.log

근거: `SRV/src/ParamLogger.C` **[소스]**, `SIM/PARAMLOG_OLD.log`, `SIM/test/PROV_01_001.log` **[로그]**

* **언제 뜨는가**
  * `RtScheduler.ini`에 등록돼 있어서 `startA`(StartServerTasks) 때 같이 뜬다.
  * 시작할 때 기존 `PARAMLOG.log`를 **`PARAMLOG_OLD.log`로 이름을 바꾼다.** 원래 있던 `PARAMLOG_OLD.log`는 이때 덮어써진다.
  * → **다시 실행하면 직전 로그는 OLD로 한 번만 살아남고, 그 전 로그는 사라진다.** 실행이 끝날 때마다 `mv`해야 한다.
* **언제 기록하는가**
  * 무한 루프에서 `sleep(1)`(**벽시계 1초**)마다 `KCNTOMS`를 확인한다. 값이 바뀌었고 `KFZRUN == 0`(Run)이면 한 행을 덧붙인다.
  * Freeze 중에는 기록하지 않는다. 즉 **Run을 누를 때 시작하고 Freeze를 하면 멈춘다.**
  * ⚠️ 간격은 "모의 1초"가 아니라 **"벽시계 1초"**다.
    * 실시간(5 스텝/초)일 때는 1초 1행이 된다. PROV_01_001.log에서 `KCNTOMS`가 2, 7, 12, …로 5씩 늘어나는 것을 확인했다.
    * 시뮬레이터를 빠르게 돌리면 **행이 모의 시간 기준으로 건너뛴다** **[소스로 판단]**.
    * 벽시계로 잡기 때문에 실시간에서도 가끔 행이 빠지거나 겹칠 수 있다 **[추정]**. 후처리에서 KCNTOMS로 검사해야 한다.
* **파일 분할**
  * 3600행마다 `PARAMLOG.YYYYMMDD_HHMMSS`로 이름을 바꾸고 새 파일을 연다.
  * 날짜(SysVars->ascdat)가 바뀌어도 `PARAMLOG_OLD.log`로 바꾼다. 자정을 넘기는 실행은 피한다.
* **형식** (탭 구분, 고정폭)
  ```
  System Parameter Logging Data
  <빈 줄>
      SIM_TIME
  변수명 10개씩 줄바꿈 (%15s\t)
  <빈 줄>
     h : m : s\t          ← KCNTOMS/5로 계산한 시간 문자열
  값 10개씩 줄바꿈 (정수 %10d, 실수 %10.2f)
     h : m : s
  ...
  ```
  * 한 시각의 데이터가 여러 줄에 걸친다. 파서는 `h : m : s` 줄을 레코드 구분자로 쓰면 된다.
  * ⚠️ 실수는 **소수점 둘째 자리까지만** 기록된다. `BPORV = 0.005` 같은 작은 값이나 작은 변화는 정밀도를 잃는다.
* **변수 목록**
  * `ParameterLogGroupList.dat`에 한 줄에 하나씩 쓴다. 지금 파일에는 25개가 들어 있다(11/19 누군가 수정).
  * `.sav`/`_b.dat` 등 12002바이트짜리 백업은 형식이 다른 바이너리다(GroupSetup GUI가 쓰는 파일로 보임) **[추정]**.
  * 제한
    * `MAXPOINTS = 1000`
    * 이름은 11자 이하(`char[12]`)
    * `fgets(line, 100)`으로 `char line[50]`에 읽으므로 한 줄은 짧게 써야 한다
  * 전체 DB는 2216개 변수(`db.txt`)다. **ParamLogger로는 한 번에 전부 기록할 수 없고, 최대 1000개다.**
  * 잘못된 이름은 건너뛰고 행에서 빠진다. 그러면 열이 밀린다. 목록을 만들 때 db.txt 이름으로 검증해야 한다.
* 참고: `TIMSIM`(SIMULATOR TIME)은 PARAMLOG_OLD.log에서 항상 0.00이었다. 시간 기준으로 쓸 수 없다 **[로그]**.

---

## 3. snapshot 목록과 100% 후보

근거: `SIM/snaplist` (128바이트 × 30, `include/snapStruct.h`)를 읽기만 해서 해독했다. `snaplist.bak`과 내용이 같다.

| GUI 번호 | 파일 | 출력 | 설명 |
|-|-|-|-|
| 1 | snapshot1.snap | 100.04 | Reactor Power 100%(P) |
| 2 | snapshot2.snap | 90.38 | Reactor Power 90%(P) |
| 3 | snapshot3.snap | 80.27 | 80% |
| 4 | snapshot4.snap | 70.31 | 70% |
| 5~8 | snapshot5~8 | 19.5 / 15.2 / 7.0 / 2.0 | 저출력 |
| 9~12 | snapshot9~12 | 0 | Critical / Hot Standby / Hot Shutdown / Cold Shutdown |
| 13~20 | (테스트용) | | test70, Test RCS Temp. 등 |

* **100% 후보: `snapshot1.snap`.**
  * GUI에서는 1번이고, **UDP로는 `ic_num = 2`**다(1장의 번호 밀림 참고).
* `snapshot0.snap`(2011년, 설명 없음)은 내용을 모른다. UDP로 `ic_num = 1`을 보내면 이 파일이 로드된다. **피해야 한다.**
* `bihs_main`은 시작할 때 `power100.snp`를 읽는다(`program/bihs_main.f`, `CALL GETFI`). 그래서 `startA` 직후 상태도 100%일 가능성이 있다 **[추정]**.
* 확인 방법(실행 후): 불러온 뒤 `QPROREL ≈ 1.00`인지, 수 분 동안 정상 상태가 유지되는지 본다.

---

## 4. 모의 시간 읽기 (주입·종료 시각 판단)

* **`KCNTOMS`**
  * "SIMULATION TIME COUNTER, 1 SEC = 5 COUNT"이다(db.txt).
  * 엔진 스텝마다 +1 된다(`sources/pwrdyn/auxsyd_ccwsyd.f:128`).
  * PARAMLOG의 `h : m : s`도 KCNTOMS/5로 계산한다.
  * → **모의 초 = KCNTOMS / 5.** time scale = 1일 때만 성립한다.
* 기록 방법: `ParameterLogGroupList.dat` 맨 앞에 `KCNTOMS`를 넣는다. 그러면 행마다 정확한 모의 시각이 남는다(PROV_01_001.log가 이렇게 했다).
* snapshot을 불러오면 KCNTOMS도 저장 당시 값으로 바뀔 수 있다 **[추정: CnsVars 통째로 로드]**. 그래서 **절대값이 아니라 "Run 시작 시 KCNTOMS"를 기준(0초)으로** 잡는다.
* 주입 시각을 정하는 방법
  * Malfunction: delay가 상대 시간이다. **Run 직전(또는 KCNTOMS 기준 0초)에 delay = 목표 주입초로 보내는 방식**이 가장 단순하다. 실제 발동 시각은 로그에서 검증한다.
  * Direct Change: delay 기능이 없다. 스크립트가 시각을 재서 목표 시각에 SET_PID를 보낸다.
    * 시각을 재는 방법: 실시간이면 벽시계, 빠르게 돌리면 KCNTOMS를 읽어야 한다 → 6장 참고.
* 트립 시각: `KRXTRIP`이 0 → 1로 바뀌는 행이다.

---

## 5. 고속 실행 (`CNS_PACE_MS`)

* 근거
  * `SRV/program/pace.c`
  * `SRV/program/bihs_main.f`: 2026-11-10 패치, `call pace`
  * `~/pace_patch.sh`
  * `SIM/bihs_main`에 `pace_` 심볼이 있다(nm으로 확인) **[소스+바이너리]**
* 엔진 루프 1 스텝을 벽시계 `CNS_PACE_MS` ms에 맞춘다.
  * 기본 200ms가 실시간이다.
  * 100이면 2배속, 20이면 10배속, 0이면 제한 없이 돈다.
  * TDELTA는 그대로 두므로 **물리와 KCNTOMS는 보존된다.**
* bihs_main이 시작할 때 환경변수를 한 번 읽는다. `startA`를 부르는 셸에서 `export CNS_PACE_MS=…`를 하면 상속될 것이다 **[추정: StartCNSTasks가 환경을 넘기는지 미확인]**. 적용 여부는 stderr의 `pace: loop period …` 메시지로 확인할 수 있다.
* ⚠️ 빠르게 돌리면 ParamLogger가 1초 1행을 보장하지 않는다(2장). 고속 실행은 **별도의 기록 수단과 묶어야만** 쓸 수 있다.

---

## 6. 기록 수단 대안 (고속 실행용) **[추정, 검증 필요]**

1. **공유 메모리 직접 읽기**
   * Ondb 세그먼트(key 0x6F6E6463, `RECORD` × 2500)에 변수 이름, 타입, 포인터가 있다. 실제 값은 CnsVars 등 다른 세그먼트에 있다.
   * 포인터는 만든 프로세스의 주소라서, 오프셋 계산 규칙(`initDbValue.C`)을 똑같이 구현해야 한다.
   * `SHM_RDONLY`로 붙으면 엔진에 영향이 없다.
   * 매 KCNTOMS 5의 배수마다 전 변수(2216개)를 읽을 수 있다. 정밀도 손실도 없다.
   * 구현 난이도는 중간이다. ctypes로 가능하고 설치는 필요 없다.
2. **DCSSendComm 스트림 받기**
   * 엔진이 5 사이클마다 2213개 변수(`DCSCommPid.ini`)를 UDP로 보낸다.
   * 그런데 목적지가 `DCSComm.ini` = **10.74.16.134:7002**, 즉 다른 PC다. 이 서버는 10.74.16.135다.
   * 받으려면 설치 폴더의 `DCSComm.ini`를 바꿔야 해서 **규칙 위반**이다. 조교님 확인 없이는 하지 않는다.
3. **실시간(기본 200ms) + ParamLogger**
   * 가장 안전하다. 검증된 경로다(수업 실습과 동일).
   * 느리다: 480초 시나리오 1개에 약 8~9분, 150개면 약 22시간.

---

## 7. 안전 관련 발견 ⚠️

* **`stopA` → `downtasks`는 `kill -9`를 쓴다.**
  * `ps -u $LOGNAME | grep <이름>`으로 찾는다. 그래서 **runtime 사용자의 모든 CNS 프로세스**(다른 server 인스턴스 포함)와 이름이 비슷한 프로세스(`MMI`, `ding`, `totem` 등)까지 죽일 수 있다.
  * 공용 장비에서 다른 사람이 server1 등을 쓰는 중이면 **같이 꺼진다.** `stopA` 전에 `ps`로 다른 인스턴스가 있는지 꼭 확인해야 한다.
* UDP 7002는 모든 인터페이스에서 받는다. 같은 네트워크의 누구든 server2에 명령을 보낼 수 있다(원래 설계가 그렇다). 우리 스크립트는 127.0.0.1로만 보낸다.
* `SNAPSHOT(3)` opcode는 `snaplist`와 `snapshotN.snap`을 **덮어쓴다.** 스크립트에서 절대 쓰지 않는다.
* `IPset`, `cleanParam`, `compileAll`, `pace_patch.sh apply/revert`는 설치 폴더를 바꾼다. 실행하지 않는다.

---

## 8. 아직 확실하지 않은 것

1. ~~GUI 없이 Run/Freeze가 되는지~~ → **된다**(9장 참고).
2. `ic_num = 2`가 실제로 `snapshot1.snap`을 로드했는지. 결과는 100% 출력이었다. 하지만 시작 직후 기본 상태(`power100.snp`)도 100%일 수 있어서 둘을 구분하지 못했다. 다른 번호(예: `ic_num = 3` → 90%)로 교차 확인이 필요하다.
3. ~~IC 뒤 `KCNTOMS`가 리셋되는지~~ → 첫 행이 2였다. 리셋되거나 0 근처에서 시작한다. 다만 2번과 같은 이유로 IC 효과인지는 미확정이다.
4. MANUAL 전환 변수 중 무엇이 맞는지(`KPORVM` vs `KLJ13`/`KSWO115`, `KLDM` vs `KLJ38`). Direct Change 값이 다음 스텝에 유지되는지.
5. `BHTV` 강도 1~100의 의미. 개도(%)에 직접 쓰는지, "배율 고착"이 다른 변수인지. 강의 표현은 "변수 배율 고착"이다.
6. Malfunction 강도(option)의 의미와 유효 범위. 코드는 정수를 `KMALFU`에 그대로 넣는다.
7. `CNS_PACE_MS`가 `startA` 경로로 전달되는지, 몇 배속까지 overrun 없이 도는지.
8. 공유 메모리 직접 읽기의 오프셋 규칙(`src/initDbValue.C` 분석 필요).
9. 실시간 ParamLogger에서 행이 빠지거나 겹치는 빈도.
10. 다른 사람이 지금 다른 server 인스턴스나 server2를 쓰는지(실행 직전에 확인).

---

## 9. 1차 실행 테스트 결과 (2026-11-27 20:40~20:45, 고장 주입 없음)

### 절차
1. `ps`/`ipcs`/`ss`로 확인했다. 실행 중인 CNS가 없었다.
2. `ParameterLogGroupList.dat` 원본을 `backup/ParameterLogGroupList.dat.orig_20261127`에 백업했다.
3. 테스트용 19개 변수로 교체했다. 사본은 `backup/…test_20261127`이다.
4. `startA`를 실행했다. 출력은 `logs/startA_20261127.log`에 있다.
5. UDP 명령을 보냈다. 기록은 `logs/udp_commands.log`에 있다.
   * `freeze` → `ic 2` → `run` → 약 91초 대기 → `freeze`
6. `stopA`로 종료했다. 출력은 `logs/stopA_20261127.log`에 있다.
7. 로그를 `raw/TEST_normal_ic2_90s_r01.log`로 `mv`했다.

### 결과 [실행으로 확인]

* **startA**
  * 약 12초 안에 다음이 떴다: bihs_main, RtScheduler, ParamLogger, HSIL, AlarmList, DCSSendComm, DCSReadComm.
  * 각각 `xterm -iconic -e` 안에서 돈다.
  * 공유 메모리 key `0x6f6e6463`과 UDP `0.0.0.0:7002`가 생겼다.
  * **Instructor Console(MMI) GUI는 뜨지 않았다.**
* **UDP 명령**
  * FREEZE, IC, RUN, FREEZE 4개 모두 `action.log`에 `REMOTE CLIENT`로 기록됐다.
    * `FREEZE => FREEZE`
    * `IC = 2`
    * `FREEZE => RUN`
    * `RUN => FREEZE`
  * **GUI 없이 Run/Freeze가 동작한다.** 로그의 `KFZRUN`은 계속 0이었고 KCNTOMS가 증가했다.
* **초기 조건 2번**
  * `QPROREL` 1.00~1.02, `ZINST1` 100.3~102.3%였다. **100% 출력 정상 운전이다.** `KRXTRIP`은 계속 0이었다.
  * 8장 2번과 같은 이유로 IC 효과인지는 미확정이다.
* **KCNTOMS**
  * 첫 행이 2, 마지막 행이 457이었다.
  * **91개 간격이 모두 정확히 +5다.** 실시간(기본 pace 200ms)에서 1초 1행이 빠짐없이 기록됐다.
  * `h : m : s` 문자열은 0:00:00 ~ 0:01:31이었다.
  * `KTIMSC = 1`, `TDELTA = 0.2`로 유지됐다. `TIMSIM`은 계속 0이었다(쓸 수 없음).
* **PARAMLOG 형식**
  * 2장 설명과 일치했다.
  * 변수가 전부 유효하면 행 길이가 맞는다(`scripts/parse_paramlog.py` 결과: 19개 변수, 92행, 오류 0).
  * Freeze 명령 뒤에 **1행이 더** 기록되고 멈췄다(91 → 92). Freeze 상태에서는 늘지 않았다.
* **기존 `PARAMLOG_OLD.log`의 열 밀림 원인**
  * 25개 이름 중 `PPRN`, `PRNO`, `QPRH`, `BPRSP`가 DB(`src/initDb.C`)에 없었다. 그래서 값은 21개만 남았다.
  * → **변수 목록은 반드시 `initDb.C` 이름으로 검증한다.** `db.txt`에는 없지만 유효한 변수도 있다(예: `KFZRUN`).
* **값 관찰**
  * `BHTV`는 0.87이었다. 0~1 비율로 보인다. 강의의 "강도 1~100"과 어떻게 대응하는지는 미확인이다.
  * MANUAL 후보 변수 `KPORVM`, `KLJ13`, `KLDM`, `KLJ38`은 모두 0(AUTO)이었다.
* **정상 상태 드리프트 (주의)**
  * 90초 동안 값이 조금씩 움직였다.
    * `PPRZ` 15.50 → 15.60 MPa
    * `WCHGNO` 7.12 → 6.64
    * `ZINST1` 최고 102.3
  * IC 직후 과도 상태인지 정상 변동인지는 아직 모른다. **5~8분짜리 정상 시나리오로 안정성을 확인해야 한다.** 고장 전 정상 구간과 오경보 판단에 중요하다.
* **stopA**
  * 정상 종료됐다. 공유 메모리 세그먼트 8개를 지웠고 CNS 프로세스는 0개가 됐다.

### 현재 상태
* `ParameterLogGroupList.dat`에는 **테스트용 19개 목록**이 들어 있다. 원본은 `backup/`에 있다.
* 시뮬레이터는 꺼져 있다.

---

## 10. 테스트 2 결과 (2026-11-27 21:13~21:23, 고장 주입 없음)

### 절차
* 스크립트는 `scripts/run_test2.sh`, 실행 기록은 `logs/test2_20261127_2113.log`다.
* 분석은 `scripts/analyze_test2.py`로 했다. 그래프는 `logs/test2_normal_ic2_480s_timeseries.png`다.
* 순서
  1. 시작 전 `ps`로 CNS가 없는 것을 확인했다.
  2. `ParameterLogGroupList.dat` ← `lists/log_vars_v1.dat`(984개)
  3. `startA`
  4. `freeze` → `ic 3` → `run` 30초 → `freeze`
  5. **같은 실행 안에서** `ic 2` → `run` 480초 → `freeze`
  6. `stopA` 전에 새로 생긴 프로세스가 없는 것을 확인하고 `stopA`했다.
  7. 로그를 `raw/TEST_normal_ic3-ic2_480s_r01.log`로 옮겼다.
* `ParameterLogGroupList.dat`는 지금 **v1(984개)** 상태다. 원본과 19개 테스트 목록은 `backup/`에 있다.

### 결과 [실행으로 확인]
* **변수 목록 v1**: 로그 헤더 984개가 목록과 완전히 일치했다. 길이가 틀린 행은 0개다. 984개도 ParamLogger가 문제없이 기록한다(5.5 MB / 507행).
* **IC 번호 대응 확정**: `ic 3`일 때 `QPROREL` 0.92, `ZINST1` 91.8%였다. 즉 snapshot2(90%)가 로드됐다. **원격 `ic_num = N` → `snapshot{N-1}.snap`이 맞다.** `ic 2`일 때는 1.01 / 100.6%였다.
* **IC 재로드와 로그 이어짐**
  * 같은 `PARAMLOG.log`에 **헤더 없이 이어서** 기록된다.
  * IC를 로드하면 `KCNTOMS`가 snapshot 값으로 돌아간다(148 → 3).
  * → 한 파일에 여러 시나리오가 이어 붙는다. **`KCNTOMS`가 줄어드는 행에서 시나리오를 나눌 수 있다.**
  * IC를 로드할 때 Sim. Time 표시도 0으로 돌아간다(`action.log`).
* **행 간격**
  * 466개는 +5, 11개는 +6이었다(ic 3 구간: 27개 +5, 1개 +6). 빠진 행과 겹친 행은 없다.
  * ParamLogger 주기가 벽시계 약 1.004초라서 **약 40행마다 0.2초씩 밀린다.** 1초 1행은 유지된다.
* **`action.log`**: `startA` 때 새로 만들어진다(이전 내용이 사라짐). 그래서 스크립트의 "이전 줄 수" 방식 추출은 틀렸다. 전체 파일을 보면 된다.

### ⚠️ ic 2(100%) 이후 480초는 정상 "정지 상태"가 아니다
* **제어봉 Bank D(`KZBANK4`)가 계속 삽입된다:** 208 → 152 step, 약 7 step/분.
  * 평균온도(`UAVLEGM` 308.45)가 기준(`UAVLEGS` 308.25)보다 높아서 자동 제어봉이 계속 들어가는 것으로 보인다.
  * 377초부터 `KLAMPO254`(CONTROL BANK LOW-LOW LIMIT) 경보가 켜진다.
* **충전 유량이 계속 줄어든다**
  * 충전 제어밸브 `BFV122`: 0.82 → 0.32
  * `WCHGNO`: 7.05 → 2.1 kg/s
  * `ZINST39`: 25.6 → 7.7
  * 유출 유량은 거의 일정하다(`ZINST38` 20.5 → 20.2).
* **그 결과 유출 쪽 온도가 오른다:** 충전수가 줄어 재생열교환기 냉각이 약해진다.
  * `URHXUT`: 125 → 212 °C
  * `UNRHXUT`: 48.7 → 68 °C
  * 291초부터 **`KLAMPO261`(L/D HX OUTLET TEMP HIGH 58 °C)** 경보가 켜진다.
  * 300초에 `BTV143`(탈염기 우회)이 1 → 0으로 바뀐다.
  * **→ LTDN/LTHX 증상과 비슷한 변화가 정상 운전에서도 나타난다. 오경보 위험이 크다.**
* **가압기**
  * `PPRZ`: 15.60 MPa(약 30초) → 340초부터 내려가 15.21 MPa
  * 수위: 57.8% → 55.9%
  * 살수는 0~200초에 켜졌다가 꺼진다.
  * 비례히터(`QPRZH`)는 300초부터 켜진다.
  * 475초에 후비히터와 `KLAMPO312`(PRZ PRESS LOW BACK-UP HEATER) 경보가 켜진다.
* `ZINST1`은 102.3%까지 올랐다가 100.3%로 가라앉는다. 340~480초에는 출력, `QNET`, Tavg가 함께 한 번 흔들린다.
* 480초 동안 값이 한 번이라도 변한 변수는 349 / 984개다.
* 1차 테스트(ic 2 직후 90초)의 `WCHGNO` 7.12 → 6.64도 같은 흐름의 시작이었다.
* 480초 안에 가라앉는지는 판단할 수 없다. 끝 무렵에 `WCHGNO`와 `URHXUT`는 평탄해졌지만 제어봉 삽입과 압력 하강은 계속됐다.

## 11. 테스트 2b 결과 (2026-11-27 21:36~21:45): 새로 켠 직후 ic 2 → 480초

### 목적
* 테스트 2는 `ic 3`(30초 Run) 다음에 `ic 2`를 불러왔다.
* 그래서 10장의 드리프트가 **스냅샷 자체의 것**인지, **IC 로드가 앞선 상태를 완전히 지우지 못해서** 생긴 것인지 구분한다.

### 절차
* 스크립트는 `scripts/run_test2b.sh`, 실행 기록은 `logs/test2b_20261127_2136.log`다.
* `action.log` 전체를 `logs/test2b_action_20261127_2136.log`에 복사했다.
* 순서: `startA` → `freeze` → `ic 2` → `run` 480초 → `freeze` → `stopA`
* 로그는 `raw/TEST_normal_fresh-ic2_480s_r01.log`(479행, KCNTOMS 2~2401)다.

### 비교 방법
* 스크립트는 `scripts/compare_normal_runs.py`, 결과는 `logs/test2_vs_2b_compare.txt`다.
* 그래프는 `logs/test2_vs_2b_normal_ic2_overlay.png`다.
* 두 로그는 기록 시점이 1 스텝(0.2초) 어긋나 있다(2 → 7 → 12 … / 3 → 8 → 13 …). 그래서 같은 KCNTOMS 행이 없다. **2b를 테스트 2의 KCNTOMS 시각에 선형 보간해서** 비교했다.
* 판정 기준
  * 최대 차이가 테스트 2 변동 범위의 5% 미만이면 "같음"으로 본다.
  * **처음 5초는 제외한다.** IC 직후에는 값이 급하게 변해서 0.2초 위상차만으로 큰 차이가 생긴다. 첫 기준으로 판정했을 때 `PPRZ` 38 kPa, `ZINST79~81` 약 0.3 같은 큰 차이가 전부 t = 0.6초 한 점에서 나왔다.
  * 차이가 0.011 이하면 무시한다. 로그 해상도가 0.01이기 때문이다.

### 결과 [실행으로 확인]: **같음 → 스냅샷 자체의 드리프트**
* **주요 13개 변수**는 모두 같다. 최대 차이 / 변동 범위는 0~1.2%다(`QNET` 1.2%, `ZINST1` 0.6%, 나머지 ≤ 0.1%). 그래프에서 두 곡선이 완전히 겹친다.
* **끝 값**: `KZBANK4` 152/152, `WCHGNO` 2.14/2.14, `URHXUT` 211.16/211.12, `PPRZ` 15.2104/15.2095 MPa, `ZVCT` 72.69/72.69
* **사건 시각**(테스트 2 / 2b)
  * `KLAMPO261`(L/D HX 출구온도 높음): 293.0 / 294.6초
  * `BTV143` 닫힘: 295.0 / 294.6초
  * `KLAMPO254`(제어봉 삽입 한계): 379.4 / 378.0초
  * 후비히터 켜짐: 476.8 / 477.4초
  * → 1~2초 안에서 일치한다. 경보등은 깜빡이므로 1초 기록으로는 시점이 이 정도 흔들린다.
* 5% 기준을 넘은 17개 변수
  * 켜짐/꺼짐 신호다: 경보등, `KBHON`, `KDTV143`/`KBTV143`, `QPRZB`/`QPRZ`(후비히터 전력), `CAUTRDC`, `FHTRDP`, 제어봉 스텝 타이머 `TCIRCD`. 바뀌는 시점이 1초 안에서 어긋나거나, 빠르게 깜빡이는 값을 0.2초 다른 위상에서 읽은 것이다.
  * 복수기 `PNCGAS`(평균 약 255, ±20 진동), `PCOND`(5000 ± 3 Pa), `PVAC`(±0.02)
    * 빠르게 진동하는 값을 다른 위상에서 읽어서 생긴 차이로 보인다. 체계적인 오프셋은 없다.
    * 비결정성인지 위상 효과인지는 이 데이터로 구분할 수 없다. 이 셋은 모델 입력에서 빼는 것을 권한다.
* **결론**
  1. ic 2 이후의 드리프트(제어봉 삽입, 충전유량 감소, 유출 온도 상승, 340초 이후 압력 하강)는 **snapshot1 자체의 동특성**이다.
  2. **IC 로드는 측정 정밀도 안에서 상태를 완전히 초기화한다.** 앞서 다른 IC로 돌린 이력이 남지 않는다.
  3. CNS는 거의 **결정론적**이다. 같은 IC와 같은 조작이면 같은 궤적이 나온다.

### 시나리오마다 재시작(`stopA`/`startA`)이 필요한가 → **필요 없다**
* IC 로드만으로 같은 궤적이 재현된다. 그래서 일괄 실행은 처음에 `startA` 한 번, 시나리오마다 `freeze` → `ic 2` → (주입) → `run`, 끝에 `stopA` 한 번으로 충분하다.
* 주의할 점
  * 로그가 한 `PARAMLOG.log`에 이어 붙는다. **KCNTOMS가 줄어드는 행으로 나눈다.**
  * 3600행마다 파일이 분할된다. 약 7~8개 시나리오마다 한 번이다. 분할 파일(`PARAMLOG.YYYYMMDD_HHMMSS`)도 모아야 한다.
  * 자정을 넘기면 파일 이름이 바뀐다.
  * Malfunction은 IC 로드로 지워지는지 확인해야 한다. 공유 메모리의 malfunction 슬롯(`mal_count` 등)이 snapshot에 포함되는지 모른다. → 테스트 3에서 "malfunction 주입 → IC 2 → 정상 Run"으로 확인한다. 지워지지 않으면 고장 시나리오 뒤에 재시작이 필요하다.
* 데이터 생산에 주는 의미
  * 결정론적이라 **같은 조건의 NORMAL을 여러 번 돌려도 같은 데이터**다. NORMAL은 1~2개(긴 길이)면 되고, 다양성은 길이를 다르게 자르거나 센서 노이즈를 더해서 만든다.
  * 고장 시나리오도 같은 강도와 같은 주입초면 같은 결과다(5-1의 "주입 시각을 반드시 다르게"가 맞다).
  * 드리프트가 IC 이후 경과 시간에 따라 정해진다. 그래서 고장 전 정상 구간의 모양은 주입 시각(60~180초)에 따라 다르지만 재현할 수 있다.

---

## 12. 테스트 3 결과 (2026-11-27 22:06~22:35): MANUAL 전환, TCS 반응, 사전 조작 정상, Malfunction #38, IC 소거

### 절차
* 스크립트는 `scripts/run_test3.sh`, 실행 기록은 `logs/test3_20261127_2206.log`, action 로그는 `logs/test3_action_20261127_2206.log`다.
* 원본 로그는 `raw/TEST_test3_r01.log`다(1593행, 길이 오류 0, 구간 8개).
* 분석은 `scripts/analyze_test3.py`로 했다. 출력은 `logs/test3_analysis.txt`다. 그래프는 `logs/test3_{a_manual,c_preop_vs_2b,b_tcs_s10,d_malf38,e_ic_reset}.png`다.
* 모든 구간은 `freeze` → `ic 2`로 시작했다. 시간은 KCNTOMS/5(IC 이후 모의 초)이고, 기준선은 테스트 2b다.

### a. MANUAL 전환 [실행으로 확인]
| 구간 | 방법 | 결과 |
|-|-|-|
| A1 | `SET KPORVM=1`, `SET KLDM=1` → t=10에 `SET BPORV=0.05`, `BHTV=0.80` | `KPORVM`/`KLDM`은 0 그대로다(KSWO가 덮어씀). `BPORV`는 다음 기록 행에서 이미 0이다. `BHTV`는 0.80 → 60초 뒤 0.81로, 부하 제어가 천천히 되돌린다. **실패** |
| **A2** | **`SET KSWO115=1`, `SET KSWO228=1`** → 같은 SET | `KPORVM`=`KLDM`=1, `KLAMPO110`(PORV MANUAL)=`KLAMPO250`(MW MANUAL)=1이 된다. **`BPORV` 0.05와 `BHTV` 0.80이 60초 동안 유지된다.** PPRZ는 60초에 15.60 → 14.86 MPa로 떨어진다. **성공 = 강의 방식** |
| A3 | 사전 조작 없음, `malf 15 5 10` | t≈10에 `BPORV`=0.05로 고정된다. **성공.** 단 t≈45부터 `KRUNBK`=1(OTΔT 런백)이 되고, 터빈이 AUTO라서 `BHTV`가 0.87 → 0.81로 줄어든다 |
| A4 | 사전 조작 없음, `malf 57 1 5` → t=10에 `SET BHTV=0.80` | 0.80이 60초 동안 유지된다. **성공** |

* **IC 로드는 스위치도 초기화한다.** A2 다음 구간(A3)의 첫 행에서 `KSWO115`/`KPORVM`/`KLDM`/표시등이 모두 0이었다. C/B 다음 D도 마찬가지였다.
* ⚠️ **터빈 MANUAL은 POSRV 증상을 바꾼다.**
  * A2에서는 PORV와 터빈을 모두 MANUAL로 했다. 그래서 압력이 떨어져도 런백이 일어나지 않는다.
  * A3에서는 터빈이 AUTO라서 런백 → 터빈 밸브 감소 → 출력 감소가 이어진다.
  * → **사전 조작은 그 AOP에 필요한 스위치만** 하는 것이 맞다(강의 표: POSRV는 PV445만, TCS는 부하 제어만).

### b. TCS 반응: s = 10 (`BHTV` 0.87 → 0.783, t=60, PORV·터빈 MANUAL) vs C [실행으로 확인]
* 즉시 반응한다(다음 행). `QNET`은 933 → 859 MW(−8%), 그 뒤 863~868 MW다.
* 원자로 출력(`ZINST1`)은 100.6 → 94.2%(t=180) → 93.4%(t=299)다.
* `UAVLEGM`은 308.5 → 309.4(t=90) 뒤 308.7로 돌아간다. 제어봉이 빠르게 들어간다(`KZBANK4` 201 → 112, C는 169).
* SG 압력(`ZINST73`)은 64.7 → 67.1 kg/cm², 증기유량(`ZINST87`)은 454 → 425다. 가압기 수위는 57.0 → 60.1%로 올랐다가 내려간다.
* 트립은 300초 안에 없다.
* → s = 10은 **분명하게 보인다.** 터빈 출력이 즉시 떨어지므로 s = 3(`BHTV` 0.844, QNET 약 −2.5% 예상)도 보일 가능성이 높다. 기록 해상도는 0.01이다.

### c. 사전 조작만 한 정상(C) vs 2b [실행으로 확인]
* 결과 파일은 `logs/test3_C_vs_2b_changed_vars.tsv`다(22개).
* **사전 조작 흔적 (처음부터 끝까지 일정한 차이)**: `KSWO115`, `KPORVM`, `KLDM`, `KLAMPO110`, `KLAMPO250`. 기록되지 않은 `KSWO228`도 1이 된다.
* **물리 변수 차이는 없다.** 정상 운전에서는 PORV가 열리지 않고 `BHTV`도 0.87 그대로라서 MANUAL이 아무 영향을 주지 않는다.
* 나머지 17개는 테스트 2 vs 2b에서도 보인 "실행마다 흔들리는 변수"다.
  * 복수기 진동: `PNCGAS`, `PCOND`, `PVAC`, `ZINST107`(= 복수기 진공)
  * 제어봉 스텝 타이머 `TCIRCD`, 깜빡이는 경보 `KLAMPO253`
  * 1~2초 안에서 시점만 어긋나는 켜짐/꺼짐: `QPRZ`, `QPRZB`, `KBHON`, `KLAMPO118`/`254`/`261`/`312`, `KDTV143`/`KBTV143`/`BTV143`, `CAUTRDC`
  * → 사건 시점은 2b와 같다.

### d. Malfunction #38, 강도 50, delay 90 [실행으로 확인]
* **발동 시각**: `WNETCH`가 **t = 90.0**에 7.65 → 4.23으로 꺾인다. 예상(89.8)과 맞다. 크기는 `WCHGNO`(6.70)의 50% = 3.35 감소로 소스 식과 일치한다.
* 2b 대비 처음 벗어난 시각(임계값: 주입 전 최대차의 3배, 최소 0.011)
  * `PPRZ` 91.0
  * 가압기 수위 `ZINST63` 93.0
  * 충전유량 `ZINST39` 97.0
  * `ZPRZ` 106
  * `WCHARGT` 107
  * `WCHGNO` 108
  * 충전밸브 `BFV122`/`ZINST40` 123
  * `ZVCT` 134
  * `WLETDNO` 157
  * 강의에서는 "충전밸브·유량이 가압기 수위보다 먼저 변한다"고 했다. 이번 임계값 기준으로는 압력과 수위가 먼저, 밸브가 30초 뒤에 반응했다.
* 충전 제어가 누설을 보상한다. t=200에 `WCHGNO` 5.97(2b는 약 5.1), `BFV122` 0.70(2b는 0.54)이다.
* 390초 끝에 가압기 수위는 54.3%(2b 약 56.6%), `ZVCT`는 66.1(2b 약 71)이다. 트립은 없다.
* `WNETCH`(순 충전유량)는 누설을 곧바로 보여 주는 모델 내부 변수다.

### e. IC 재로드로 고장이 지워지는가 → **지워진다** [실행으로 확인]
* D(#38 발동 상태) 직후 `ic 2` → 150초를 돌렸다. 2b와 비교하면 `WNETCH`/`WCHGNO`/`ZINST63`가 0.01~0.02 안에서 같다.
* 5% 이상 다른 9개는 c에서 본 흔들리는 변수와 같은 종류다.
  * `KLAMPO253`, `TCIRCD`, 복수기 4개
  * `QPRZ`/`QPRZP`: 0.04 vs 0.02 W 수준
  * `WSGRCP1`: 4541.73 vs 4541.67
* A3(#15)·A4(#57) 다음 구간의 첫 행도 `BPORV` 0, `BHTV` 0.87로 정상이었다.
* → **시나리오 사이에 재시작이 필요 없다는 결정(5-1)이 고장 시나리오 뒤에도 성립한다.**
