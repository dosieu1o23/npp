# CLAUDE.md: CNS AOP 진단 — 1D-CNN 학습·확정 규칙·제출 (로컬 작업)

NE37001 "AI사고진단" 팀 프로젝트. 데이터 생산(서버)과 변수 선정 1~5단계(claude.ai)는 끝났다.
이 폴더에서는 **6·7단계(1D-CNN 학습, 확정 규칙 튜닝, 세트 선택, 점검)와 제출 폴더 작성**을 한다.
사용자 설명은 한국어로, 약어는 처음 나올 때 풀어서 쓴다.

## 0. 작업 규칙
- **패키지 설치 전에 사용자에게 묻는다.** 이 폴더 안에 가상환경(`.venv`)을 만들고 그 안에만 설치한다. 시스템 Python은 건드리지 않는다.
- `data/` 원본(zip, metadata.csv)은 수정하지 않는다. 결과물은 `work/`, `TeamN/`에 만든다.
- **test 세트는 모든 결정이 끝난 뒤 딱 한 번만 채점한다.** 세트 선택·규칙 튜닝은 val로만 한다.
- **경과 시간**(step() 호출 횟수)은 **사용 가능**하다(11/30 공지 수정, L15 15쪽 정정). 단 고장이 60초 이후 주입되는 점을 이용해 **그 전까지 NORMAL로 고정하는 규칙은 금지**다.
  - 지금 모델은 시간 입력을 쓰지 않는다. KCNTOMS는 11/30 키트에서 FAIL 검사가 빠졌지만 계속 입력에서 뺀다. 시작 시점이 비공개라 의미가 없기 때문이다 [팀 결정, 바꿔도 됨].
  - 같은 시각의 정상 궤적을 빼는 잔차 표현은 계속 쓰지 않는다. 시작 시점이 비공개라 시각을 맞출 수 없다.
- 정규화 기준은 train으로만 계산한다.
- 한 단계씩 결과를 확인하고 이어 붙인다. 확신이 없으면 멈추고 보고한다.

## 1. 폴더 구성
```
data/runs.zip            → 풀면 data/runs/*.csv (90개, 1초 1행, 984열, KCNTOMS 포함, 학습용)
data/contest_format.zip  → 풀면 data/contest_format/*.csv (평가 형식, KCNTOMS 없음) + answers.csv(file,label,inject,end)
data/metadata.csv        → 시나리오별 label, severity, inject_s/inject_row, onset_noise1_s, end_row, trip 등
data/exclude_names.txt   → 모델 입력 제외 190 + review 24 (팀 결정 전까지 둘 다 제외)
kit/aop_contest_kit/     → 스타터 키트 11/30 갱신판: contest.py(평가 프로그램과 같은 채점), TeamN/diagnoser.py(제출 양식, probs() 포함),
                           samples/(평가 형식 샘플 sample_NORMAL·sample_LTDN 각 420행 × 2210열, scenarios.csv 정답표)
kit/aop_contest_kit_1126/ → 이전 키트 (보관용. 채점 함수는 같고 KCNTOMS FAIL 검사만 다름)
varsel/                  → 변수 선정 1~5단계 코드와 결과
   split_v1.csv          → 시나리오 단위 분할 train 58 / val 22 / test 10
   sets_v1.json          → 변수 세트 A(21) B(27) C(43) D(66), domain, clock_suspect
   load.py               → runs를 한 표로 읽음(all_runs.pkl, meta.pkl). metadata의 onset_row 계산 포함
   check6_v1.csv         → 참고: 6클래스 Extra Trees로 본 세트별 val 결과(B가 최고)
```
시작: `cd data && unzip -q runs.zip && unzip -q contest_format.zip`, 그다음 `cd ../varsel && python load.py`.

## 2. 과제 요약 (공지 11/30 수정본 + contest.py)
- 라벨: `NORMAL`, `POSRV[VO]`, `AXBD[LK]`, `LTDN[LK]`, `LTHX[LK]`, `TCS[VC]`
- 평가 데이터: CSV 1개 = 시나리오 1개. CNS 원래 단위이며 **CNS 변수 전체를 포함**한다(샘플은 2210열).
- 평가 시나리오: 100% 출력 정상에서 시작, 60~180초 비공개 시각에 고장 주입, 주입 후 300초 또는 트립에서 종료. 정상만 있는 시나리오, 센서 노이즈 시나리오가 있다.
- **공개하지 않는 것(11/30)**: 시작 시점, 센서 노이즈의 형태·크기, POSRV[VO]·TCS[VC]의 수동 전환 시점·방식.
  - 우리 POSRV·TCS 데이터는 처음부터 수동 전환(KSWO115=1, KSWO228=1)된 상태다. 평가와 다를 수 있다.
- `step(x)`에 매초 `{변수 이름: 값}`(`variables()`로 요청한 변수만)이 들어오고 라벨 문자열을 반환한다.
- 선택 메서드 `probs()`: 라벨별 확률 `{라벨: 확률}`. 화면 표시용이고 채점과 무관하다. **실행 시간은 step()에 합산**된다.
- 채점: 30초 이후 **처음 나온 NORMAL이 아닌 판정 하나만** 본다. 정답 10 + 5×(1 − 지연/60)(최저 0), 오진 0, 오경보(주입 전 판정 또는 정상 시나리오에서 판정) −5, 미탐지 −10. 동점이면 진단 유지율 → step() 평균 시간 순.
- 제약: Colab CPU(스레드 1개), step() 1초 이내(넘으면 NORMAL 처리), step() 안 파일·네트워크 접근 금지, 폴더 100 MB 이하, KCNTOMS 요청 시 FAIL.
- 일정: 12/6(일) 리허설 제출 + 조별 사용 변수 목록 제출(실행 가능 여부만 알려 줌), 12/13(일) 23:59 최종 제출(변수 목록 수정 가능), 12/15(화) 14:30 발표 후 경진대회.
- 제출: `TeamN.zip` = diagnoser.py, model/, train.ipynb, README.md(1쪽: 사용 변수, 전처리, 모델, 확정 규칙, 생산 데이터 목록), 발표 PDF.
- 점수: 팀 프로젝트 100점 = 모델 소개 30(데이터 생산·전처리 10, 모델·확정 규칙 근거 10, 발표 10) + 경진대회 70(순위별 70/63/56/49/42).

## 3. 해야 할 일
### 3-1. 환경
- Python 3.10+ 확인 → `.venv` 생성 → (사용자 승인 후) `pip install tensorflow-cpu numpy pandas scikit-learn`(macOS면 `tensorflow`).
- **이 PC(Windows 11)에서는 WSL2 Ubuntu에서 실행한다.** Windows 스마트 앱 컨트롤이 pip 패키지 DLL을 막기 때문이다.
  - 가상환경은 `.venv-linux`다(Python 3.12, uv로 설치). Ubuntu 기본 Python 3.14는 TensorFlow를 지원하지 않는다.
  - 실행 예: `wsl -d Ubuntu -- bash -c "cd '/mnt/c/Users/박서희/Downloads/aop_local (1)/aop_local/work' && ../.venv-linux/bin/python train.py B"`
  - Windows용 `.venv`는 쓰지 않는다(DLL 차단).
- 작업 코드는 `work/`에 있다: `common.py`(특징·규칙·채점), `train.py`, `tune.py`, `checks.py`, `sample_check.py`, `sample_compare.py`.
- 평가 환경은 Colab이다. **제출 모델은 TensorFlow 없이 numpy로 추론**하게 만든다(가중치를 `.npz`로 저장하고 diagnoser.py에서 numpy로 forward). Conv1D·Dense·GlobalAveragePooling은 numpy로 짧게 구현된다. 학습한 Keras 모델과 numpy 추론 결과가 같은지(최대 오차 < 1e-5) 확인한다.

### 3-2. 학습 데이터 (모든 세트 공통, 세트만 바꿈)
- 입력: 10초 창. 채널 = 변수별 [값, 값 − 5초 전 값] → 형태 (10, 2F). 창 시작 전 값은 첫 값으로 채운다(실시간과 같게).
- 정규화: train 원본(노이즈 없는 값)으로 변수별 min·max를 구하고 범위의 10%씩 여유를 둔다. 변화량 채널은 같은 범위로 나눈다. 범위가 0인 변수는 분모 1.
- 라벨(창 끝 시각 기준):
  - NORMAL: NORMAL_r01 전체, 각 시나리오의 주입 전 구간
  - 고장: 증상 시작(`onset_row` = onset_noise1_s − (inject_s − inject_row))부터 평가 종료(end_row)까지
  - **주입 후 증상 전 구간은 학습에서 뺀다**(팀 미정. 이 처리 방법을 결과에 적는다)
  - 창 끝이 9초 이상인 행부터 쓴다.
- 노이즈 증강: train에만 원본 + 곱셈 가우시안 0.5%·1% 사본(창을 만들기 전에 시나리오 전체에 입힌다).
- 클래스 불균형: class_weight 사용.

### 3-3. 모델 (Lecture 15 기준)
```
Input(10, 2F) → Conv1D(32,3,relu) → Conv1D(32,3,relu) → GlobalAveragePooling1D → Dense(20,relu) → Dense(6,softmax)
```
Adam, 조기 종료(val 손실), 시드 고정. 세트마다 시드 3개로 학습해 평균·편차를 본다.

### 3-4. 실시간 채점과 확정 규칙
- 확정 규칙: **같은 고장 라벨이 확률 ≥ p로 N초 연속 1위**이면 그 라벨을 내고, 이후 계속 그 라벨을 유지한다(유지율). 그 전에는 `NORMAL`.
- 튜닝: p ∈ {0.5, 0.6, 0.7, 0.8, 0.9}, N ∈ {1, 2, 3, 5, 7, 10}. **val 시나리오에 노이즈 0%·1%·2%를 각각 입힌 사본**(독립 시드)으로 채점한다. 채점은 `kit/aop_contest_kit/contest.py`의 `score_scenario`, `summarize`를 import해 같은 규칙으로 한다.
- p를 너무 높이면 오진(0)이 미탐지(−10)로 바뀐다(L15). 정상 구간 오경보를 꼭 본다.
- val에는 완전 정상 시나리오가 없다(NORMAL_r01은 train). 정상 오경보는 val 시나리오의 주입 전 구간과, NORMAL_r01에 독립 노이즈 2%를 입힌 사본으로 따로 본다(후자는 train과 겹친다는 한계를 적는다).

### 3-5. 세트 선택(6단계)
- 세트 A~D × 최적 (p, N)의 val 총점(노이즈 0/1/2% 평균)을 표로 만든다. 가장 높은 세트를 고르고, 비슷하면(시나리오당 0.5점 이내) 작은 세트를 고른다.

### 3-6. 점검(7단계, 고른 세트로)
1. 노이즈 2% 정상 구간 오경보 수
2. 약한 AXBD(val의 s003, s010)의 판정 시각·미탐지
3. 모든 값 ×1.02 이동(L15: 정상 10개 모두 오경보였던 조건)
4. KLAMPO112(PORV 열림 표시등)·ZINST104(HP 터빈 제어밸브)를 뺀 버전과 점수 비교
5. LTDN s015(재생 HX 출구온도 사각지대) 결과

### 3-7. test 한 번 + 제출 폴더
- 모든 결정 후 test(노이즈 0/1/2%)를 **한 번** 채점한다.
- `TeamN/`(팀 번호는 사용자에게 묻는다): `diagnoser.py`(numpy 추론, `__init__(folder)`에서 가중치·정규화값 로드, `reset()`에서 창 버퍼·연속 카운터·확정 라벨 초기화, 선택적으로 `probs()`), `model/`(npz, json), `README.md`(변수 목록, 전처리, 확정 규칙, 근거), `train.ipynb` 또는 학습 스크립트.
- `python kit/aop_contest_kit/contest.py check TeamN` PASS, `score TeamN data/contest_format/answers.csv` 실행. **제출 전에 Colab에서도 check를 한 번 돌리라고 사용자에게 안내한다.**

### 3-8. 11/30 샘플로 드러난 문제 [확인됨, 팀 결정 필요]
- **공식 샘플의 정상 운전 상태가 우리 데이터와 다르다.**
  - 공통 변수 981개 중 115개가 t=0에서 1% 넘게, 78개가 5% 넘게 다르다.
  - 예: 가압기 살수 BPRZSP 0.2(우리 0.02), WDEMI 0.02(우리 5.70), ZINST39 17.2(우리 25.65), ZINST43 263.6(우리 213.3), CAUTRDC 25.3(우리 −8.0), KSARW·BLV614·KLAMPO254/256/271/298 = 1(우리 0)
  - 우리 90개 시나리오의 t=0은 모두 같다(IC 2).
- 샘플 KCNTOMS는 5부터 시작한다. 초기 조건을 불러온 직후부터 기록됐다는 뜻이다. 노이즈는 거의 없다.
- 샘플의 수동 전환 변수 KSWO115·KSWO228은 0이다(AUTO).
- **세트 B 모델(시드 3개)은 sample_NORMAL과 sample_LTDN 모두 420초 내내 LTHX로 판정한다(오경보).**
- 평가와 같은 초기 조건이 무엇인지 확인해야 한다. 서버에서 다른 IC/snapshot을 불러와 샘플 첫 행과 비교하거나, 조교님께 문의한다. 그 결과에 따라 데이터를 다시 생산할지 정한다.
- **서버 IC 비교 결과(2026-11-30, `server_results/TEST_ic_compare_20261130_1351.csv`): 평가 초기 상태 = `startA` 직후 상태(IC를 불러오지 않음, `power100.snp` 추정).**

  | 구간 | 샘플과 1% 넘게 다른 변수 | 5% 넘게 |
  |---|---|---|
  | startA 직후 | 15 | 2 |
  | ic 1 (snapshot0) | 93 | 60 |
  | ic 2 (snapshot1, 우리 데이터) | 115 | 77 |

  - ic 2 구간은 우리 NORMAL_r01과 12개만 달랐다. 테스트가 제대로 돌았다는 확인이다.
  - 시각을 KCNTOMS로 맞춰도 남는 15개는 빠르게 진동하거나 깜박이는 변수다(KLAMPO253/254/256/271/298, WSPRAY, WSURGE, CAUTRDC, ZINST66, TCIRCD, 질량·에너지 수지). 기록 시작 위상이 0.4초(KCNTOMS 7 vs 5) 어긋나서 생긴 차이로 본다.
  - 이 상태에서는 가압기 살수와 일부 표시등이 주기적으로 켜졌다 꺼진다. 세트 B 변수 중에는 ZINST66과 CAUTRDC가 이런 변수다.
  - → **데이터 재생산은 시나리오마다 `startA`(IC 없이) → Run → `stopA` 방식이어야 한다.** IC를 불러오면 이 상태로 되돌릴 수 없다.
- 서버 비교 절차는 `server_scripts/IC_COMPARE.md`에 있다.
- **v2 재생산 완료(2026-12-01).** 절차는 `server_scripts/RUN_V2.md`에 있다.
  - 파일: `run_batch_v2.py`, `scenarios_plan_v2.csv`(91개 = 고장 89개 + 정상 600초 2개, 약 11.9시간), `make_plan_v2.py`
  - 방식: 시나리오마다 startA → Run → stopA. POSRV·TCS 수동 전환은 주입 5초 전 [팀 결정, 바꿔도 됨]
  - 결과는 서버 `raw_v2/`에 쌓인다.
  - 순서: 검증 6개(`--limit 6`) → Claude 확인 → 전체 실행 → v2 후처리(make_metadata v2) → `work/` 재학습
  - **서버 실행은 사용자가 직접 한다(2026-11-30).** 올리는 파일은 `run_batch_v2.py`(→ `aop_data/scripts/`)와 `scenarios_plan_v2.csv`(→ `aop_data/`) 두 개다. 검증 결과 확인과 v2 후처리는 로컬 세션이 한다. `server_upload/`(서버 Claude 인계용 묶음)는 쓰지 않았고 참고용으로 남겨 둔다.
  - **검증 실행 6개 통과 (2026-11-30, 서버 Claude가 확인, `aop_data/logs/check_v2_report.md`)**
    - 6개 모두 bad/gaps/dup 0. NORMAL 600초. POSRV s0.3은 166.6초에 트립 → 183초에 끝남.
    - 주입 시각: SET은 계획보다 0.6초 이르거나 늦음(POSRV 150.6, TCS 135.4), MALF는 LTDN 82.2·LTHX 75.4. AXBD s006(86초)은 1% 변화가 123.4초에 처음 나타남(약한 누설, 예상대로).
    - 수동 전환: KSWO115 144.6초, KLDM·KLAMPO250 130.4초(주입 약 5초 전). 시작값 KSWO115/KLDM/KPORVM/BPORV = 0, BHTV = 0.87로 샘플과 같음.
    - NORMAL_r01 vs sample_NORMAL(5~55행 평균): 1% 넘게 다른 변수 16개(IC 비교 때 15개). 진동 변수(KLAMPO*, WSPRAY, CAUTRDC, TCIRCD 등)와 PNCGAS, XSMBAL/XSEBAL, WSPRCS1/2, KCNTOMS(153 vs 155, 0.4초 위상)뿐 → 평가 초기 상태와 같다고 본다.
    - → 전체 실행(남은 85개, 약 11시간)으로 진행.
  - 서버에서 받아 올 것: `runs_v2.zip`, `contest_format_v2.zip`, `metadata_v2.csv` → 로컬 `data/`에 둔다(v1 파일은 그대로 둔다).
  - 받은 뒤 로컬에서 할 일
    - `varsel/load.py`를 v2 경로로 읽게 한다.
    - split은 시나리오 이름이 같으니 `split_v1.csv`를 재사용한다. NORMAL_r02는 val에 둘지 정한다.
    - `work/train.py` → `tune.py` → `checks.py`를 다시 돌리고, `sample_check.py`로 공식 샘플 2개를 확인한다.
  - **v2 학습·제출 완료 (2026-12-01). 상세는 `work/RESULTS.md` 8장에 있다.**
    - v2 데이터 91개 수신. 정상 궤적이 sample_NORMAL과 초 단위로 같았다.
    - 코드는 환경변수 `AOP_VER=v2`로 v2 경로를 쓴다: `varsel/*_v2`, `work/v2/`, `split_v2.csv`(NORMAL_r02 → val).
    - **최종:** 세트 E(고장별 ET 상위 10 ∪ 도메인)에서 깜박임 변수 KLAMPO261·CAUTRDC를 뺀 31개 변수, 원값 입력, 노이즈 0~2% 증강, NORMAL 가중치 ×3, 시드 3개 확률 평균, p = 0.9, N = 15 → `TeamN/`(contest check PASS)
    - test 1회 채점 완료: 30/30 정답, 392.4/450점. **test는 다시 채점하지 않는다.**
    - 잔차 입력(정상 궤적 빼기)은 0장 규칙을 놓치고 실험했다. 시작이 10초 어긋나면 정상을 전부 오경보해서, 사용자 결정(2026-12-01)으로 쓰지 않는다. 0장 규칙은 그대로 유지한다.
    - 남은 일: 팀 번호로 폴더 이름 바꾸기, 발표 PDF, Colab에서 check
    - 2026-12-01 제출 형식 정리(사용자 요청: 사람이 읽기 쉽게): `model/model.npz` 하나(+ 읽기 쉬운 `config.json`)로 합치고 `diagnoser.py`를 단계별 함수로 다시 씀. 기존과 공식 샘플·val 25개 10,178초의 판정이 모두 같고 확률 차이 < 1e-14. 기존 zip(`TeamN.zip`, `colab_*.zip`)은 옛 형식이다.
  - 서버에서 `server_scripts/run_ic_compare.sh`를 실행한다.
  - 결과 CSV를 `server_results/`에 둔다.
  - 로컬에서 `work/compare_ic.py`로 비교한다.
  - ⚠️ 이 테스트는 `ic 1`(snapshot0)을 불러온다. 서버 CLAUDE.md는 `ic 1`을 금지하므로 팀 확인이 필요하다. 빼려면 인자로 `2`만 준다.

## 4. 보고
`work/RESULTS.md`에 다음을 쓴다(팀 공유 문서에 붙일 수 있게 표 위주, 한국어):
- 환경(Python·TF 버전), 학습 설정
- 세트별 val 점수표(최적 p·N, 정답/오진/오경보/미탐지 수, 평균 지연), 고른 세트와 이유
- 7단계 점검 결과, test 한 번 결과
- 처리 방법을 정한 항목(증상 전 구간 제외 등)과 남은 문제

## 5. 참고 근거
- 변수 선정 결과·논문 근거: 팀 문서 "AOP 진단 변수 선정 방법"(claude.ai Docs), 프로젝트 `사고진단/변수선정_방법.md`
- 강의: L10-11(train 기준 min-max, 10초 창), L14(상수→|r|>0.98→트리 중요도), L15 수정본(확정 규칙 n은 val에서, 노이즈 오경보, 값 ×1.02는 기다려도 안 사라짐, "첫 초와의 차이" 입력은 이동엔 강하지만 2% 노이즈에 오경보 10개(n=1)·7개(n=10), 1D-CNN ≈ LSTM, tf.function ≈ 0.3 ms, 경과 시간 사용 가능하나 60초 전 NORMAL 고정 금지)
- 증상 지연(주입→증상, 노이즈 1% 기준 최대): AXBD 138초, LTHX 150초(s001), LTDN 16초(s015). 나머지 2초 이내.
