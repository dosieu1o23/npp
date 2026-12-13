# CNS AOP 진단 1D-CNN

NE37001 "AI사고진단" 팀 프로젝트. CNS 시뮬레이터 데이터로 AOP 5종(POSRV, AXBD, LTDN, LTHX, TCS)과 NORMAL을 매초 진단하는 1D-CNN을 학습하고, 대회 제출 폴더를 만든다.

## 파일 구성
```
aop_local/
├── README.md                    이 파일
├── train.ipynb                  학습과 주 지표 채점 (위에서부터 셀 단위로 실행)
├── analyze.ipynb                저장된 실험 점검: 강건성 표, 원인 변수, 실행 시간 (학습 없음)
├── Team5_variables.txt          제출용 사용 변수 목록 (37개)
├── Team5/                       제출 폴더 (5조), 압축본은 Team5.zip
│   ├── README.md                1쪽 설명 (사용 변수, 전처리, 모델, 확정 규칙, 생산 데이터)
│   ├── train.ipynb              최종 모델을 처음부터 학습한 노트북 (outputs/G2_final/의 사본, 출력 포함)
│   ├── diagnoser.py             대회 제출 코드 + 새 시나리오 진단
│   └── model/
│       ├── model.npz            정규화 기준 + CNN 3개(시드 0·1·2)의 가중치
│       └── config.json          입력 변수, 창 길이, 확정 규칙, 학습 설정
├── tools/                       명령줄 도구: 실험 실행(run_exp.py), 채택 기준(check.py), 교차 확인(cv_run.py·cv_summary.py), v6 채점(score_v6.py)
├── memo.md                      모델 개선 계획·체크리스트·실험 기록
├── outputs/                     train.ipynb 실행 결과 (실험마다 폴더 하나)
│   ├── experiments.csv          실험마다 한 줄 요약 (val·test 점수, 오경보, 지연 등)
│   └── <실험 이름>/              예: baseline_v2, A_v234
│       ├── learning_curves.png  학습 곡선
│       ├── confusion_matrix.png test confusion matrix
│       ├── test_probabilities.png test 시나리오별 확률 그래프
│       ├── results.json         모든 수치 (설정, 분할, 규칙 표, run별 결과)
│       ├── train.ipynb          출력이 들어 있는 노트북 사본
│       ├── analysis.json        analyze.ipynb 결과 (강건성 표, 원인 변수, 실행 시간). 실행했을 때만
│       ├── analyze.ipynb        출력이 들어 있는 analyze.ipynb 사본. 실행했을 때만
│       └── Team5/               이 실험의 제출 형식 폴더 (diagnoser.py + model/)
├── preprocess/                  원본 로그 → 학습 데이터 (make_metadata_v3.py, make_v1.py, make_split.py)
├── data/                        입력 데이터 (버전별로 추가만 하고 고치지 않음)
│   ├── aop_*/                   서버에서 가져온 원본 로그·계획·실행 기록
│   ├── runs_v{1,2,3,4,6}/       시나리오 CSV (1초 1행, 학습용). v5·v5b는 add/data/aop_v5/
│   ├── contest_format_v{1,2,3,4,6}/ 같은 시나리오의 평가 형식 CSV + answers.csv
│   ├── metadata_v{1,2,3,4,6}.csv 시나리오별 라벨, 강도, 주입·증상 시작 시각, 트립 여부
│   └── split_all.csv            시나리오 단위 분할 (train 153 / val 30 / val_ic1 22 / test 20 / late 16 / extra 1 / train_ic1 57 / exclude 8)
└── kit/aop_contest_kit/         대회 스타터 키트 (수정하지 않음)
    ├── contest.py               점검·채점 프로그램
    └── samples/                 공식 샘플 (sample_NORMAL, sample_LTDN)
```

## train.ipynb 실행
- 로컬: `.venv`(TensorFlow, scikit-learn 설치) 커널로 `train.ipynb`를 열고 위에서부터 차례로 실행한다. 첫 코드 셀(Drive 연결)은 로컬에서는 아무것도 하지 않는다.
- Colab: 이 폴더를 Google Drive의 `MyDrive/aop_local`에 올리고 `train.ipynb`를 열어 위에서부터 실행한다. 첫 코드 셀이 Drive 연결과 폴더 이동을 한다.

셀 순서는 설정 → 데이터 확인 → 분할 → 정규화·윈도우 → 모델 구조 → 학습(또는 불러오기) → 확정 규칙 선택·val 채점 → test 평가 → 저장·대회 check다.
- test(8장)는 묶음 4개를 함께 채점한다: v2 test 10(기준선과 같은 문제), late 16(기록이 늦게 시작), ic1 고장 10(v1: snapshot1에서 시작한 v2 짝), ic1 정상 1(900초와 처음 420초). test 전체 점수는 ic1 정상을 뺀 36개(만점 1350)다. 12/11까지의 기록은 58개(만점 2340)이고, 그중 ic1 고장 22개는 이제 `val_ic1`이다.
- v1은 `previous_materials/`의 원본을 `python preprocess/make_v1.py`가 이름 끝에 `_ic1`을 붙여 `data/`로 복사한 것이다. v2 짝이 val인 22개(`val_ic1`)는 7장 끝에서 따로 채점하고, 실험은 val(405점) + ic1 val(330점)로 비교한다. v2 짝이 train인 57개(`train_ic1`)는 설정 `TRAIN_IC1 = True`일 때만 학습한다. ic1 정상 900초(`extra`)는 `TRAIN_IC1_NORMAL` > 0일 때만 학습한다.
- 학습 없이 저장된 모델로 다시 채점만 하려면 설정의 `LOAD_FROM`에 실험 이름을 넣는다(6장 학습을 건너뛰고 `outputs/<LOAD_FROM>/Team5/model/`을 불러옴).
- 실험마다 1장 설정 셀 맨 위의 `EXP`(이름)·`EXP_NOTE`(메모)를 바꾼다. 결과는 `outputs/<EXP>/`에 따로 저장되고 `outputs/experiments.csv`에 한 줄이 추가된다. 같은 이름이 이미 있으면 멈춘다(`OVERWRITE = True`면 덮어씀).
- 마지막에 노트북을 저장(Cmd+S)하고 맨 끝 셀을 실행하면 출력이 들어 있는 노트북 사본이 `outputs/<EXP>/`에 남는다.
- 바꿀 만한 설정은 모두 1장 설정 셀에 있다: 데이터 `DATA_VERS`, 변수 `VARS`, 창 길이 `W`, 노이즈 증강 `NOISE_TRAIN`, NORMAL 가중치 `NORMAL_WEIGHT`, 확정 규칙 `RULE_P`·`RULE_N`
- 제출 폴더 `Team5/model/`은 `SUBMIT = True`로 실행하고 대회 `check`가 PASS일 때만 바뀐다.

## analyze.ipynb 실행
`train.ipynb`로 저장한 실험 하나를 불러와, 모델·규칙을 고르는 데 쓰지 않는 점검을 한다. 학습은 하지 않는다.
- 0장 설정의 `EXP`에 실험 이름을 넣고 위에서부터 실행 → 노트북 저장 → 맨 끝 셀(사본). 실행 방법(로컬·Colab)은 `train.ipynb`와 같다.
- 1장 강건성 표: val·late에 곱셈·덧셈 노이즈, 배율(×1.02·×0.98), 값 이동(±3 %)을 입혀 채점한다.
- 2·3장 원인 변수: 오경보·미탐지마다 모델을 그 판정으로 민 변수(변수 하나를 정상값으로 가렸을 때 확률이 내려가는 정도)를 val·late·extra와 test에서 계산한다.
- 4장 실행 시간: 제출 진단기(numpy)와 Keras 호출 방식을 대회처럼 CPU 스레드 1개에서 비교한다.
- 결과는 `outputs/<EXP>/analysis.json`에 저장되고, `outputs/experiments.csv`의 그 실험 줄에 강건성 칸 3개가 채워진다.
- 입력 계산은 `train.ipynb`와 같은 코드를 옮겨 둔 것이다. 0장에서 그 실험의 `diagnoser.py`와 확률이 다르면 멈추므로, `train.ipynb`의 입력 계산이나 확정 규칙을 바꾸면 여기도 같이 고친다.

## 모델
최종 제출 모델은 `E15_v7`에 POSRV 빠른 확정만 2초로 바꾼 것이다(`Team5/model/`, 12/13, 재학습 없음, 가중치는 `outputs/E15_v7/Team5/model/model.npz`와 같음). `G2_vars_add`(E8_N12 설정 + 입력 변수 4개 WNETLD, ZINST38, PLETDB, BPV145)에 v7 데이터 학습 29개와 v6 ic1 정상 조각 1개를 더해 학습했다. 미리 정한 채택 기준 중 노이즈 사본 오경보 한도를 근소하게 넘었지만, 어려운 val·봉인 시험 결과를 보고 사용자 결정으로 채택했다(`memo.md` 계획 11). 루트 `train.ipynb`는 아직 변수 33개(E8_N12)이고, 37개 판은 `train_G2.ipynb`다. 고른 과정은 `memo.md`에 있다.

| 항목 | 내용 |
|---|---|
| 입력 | 변수 37개, 최근 10초, 변수별 [값, 값 − 5초 전 값] → (10, 74) |
| 정규화 | train의 변수별 min·max에 범위 10 % 여유 |
| 구조 | Conv1D(32,3) ×2 → GlobalAveragePooling → Dense(20) → Dense(6, softmax). 시드 3개 확률 평균 |
| 학습 | 시나리오 241개(startA 직후·늦은 시작·snapshot1, v7 포함). 노이즈 증강 0·0.5·1·2 %와 모든 변수 같은 배율(×0.97~1.03) 사본, NORMAL 가중치 ×3, early stopping |
| 확정 규칙 | 같은 고장 라벨이 확률 ≥ 0.9로 12초 연속 1위면 확정하고 이후 유지. POSRV는 ≥ 0.99로 2초, 처음 60초에 노이즈가 없으면 60초부터 ≥ 0.9로 3초 |
| 점수 | val + ic1 val 약 685.7 / 735(3초 규칙 685.0), test 1271.4 / 1350(미탐지·오경보 0), 어려운 val 고장 37개 483.3 / 555(정상 오경보 0. G2는 354.1, 정상 오경보 3) |

## diagnoser.py
- 대회 양식: `Diagnoser(folder)` → `variables()` / `reset()` / `step(x)` / `probs()`. TensorFlow 없이 numpy로 계산한다.
- `model/config.json`의 `confirm_rule`에 `fast`(예: POSRV는 확률 ≥ 0.99로 3초 연속이어도 확정)나 `clean`(처음 60초에 어느 변수에도 노이즈가 없으면 60초부터 확률 ≥ 0.9로 3초 연속이어도 확정, 문턱은 `model.npz`의 `gate_lim`·`gate_ref`)이 있으면 그 규칙도 쓴다. 지금 `Team5/model/`(위 표)에는 둘 다 있다.
- 새 시나리오 진단:
  ```bash
  python Team5/diagnoser.py 시나리오.csv              # 첫 판정 + 30초 간격 확률 요약
  python Team5/diagnoser.py 시나리오.csv 결과.csv     # 초별 확률·판정을 CSV로 저장
  ```
- 제출 점검: `python kit/aop_contest_kit/contest.py check Team5`

## 제출할 때
`Team5/`가 곧 제출 폴더다: `diagnoser.py`, `model/`, `README.md`(1쪽: 사용 변수, 전처리, 모델, 확정 규칙, 생산 데이터), `train.ipynb`(`outputs/E15_v7/`의 사본. POSRV 3초로 채점한 기록). **최종 제출(12/13) 때는 발표 PDF를 `Team5/`에 추가하고 압축을 다시 만든다.**
사용 변수 목록은 `Team5_variables.txt`(한 줄에 하나, `variables()`와 같은 순서)로 따로 낸다.

제출 파일은 `Team5.zip`이고, 압축 안 맨 위에 `Team5/` 폴더가 있다. 다시 학습했거나 파일을 바꿨으면 아래 순서로 다시 만든다.
```bash
cp outputs/E15_v7/Team5/model/model.npz Team5/model/   # config.json은 E15_v7 것에서 confirm_rule.fast의 POSRV를 2초로 바꾼 것
cp outputs/E15_v7/train.ipynb Team5/
rm -f Team5.zip && zip -r -X Team5.zip Team5 -x '*/__pycache__/*' '*.DS_Store'
python kit/aop_contest_kit/contest.py check Team5
```
