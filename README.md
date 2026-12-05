# CNS AOP 진단 1D-CNN

NE37001 "AI사고진단" 팀 프로젝트. CNS 시뮬레이터 데이터로 AOP 5종(POSRV, AXBD, LTDN, LTHX, TCS)과 NORMAL을 매초 진단하는 1D-CNN을 학습하고, 대회 제출 폴더를 만든다.

## 파일 구성
```
aop_local/
├── README.md                    이 파일
├── train.ipynb                  학습 전체 (위에서부터 셀 단위로 실행)
├── Team5_variables.txt          제출용 사용 변수 목록 (31개)
├── Team5/                       제출 폴더 (5조), 압축본은 Team5.zip
│   ├── README.md                1쪽 설명 (사용 변수, 전처리, 모델, 확정 규칙, 생산 데이터)
│   ├── train.ipynb              루트 train.ipynb의 복사본
│   ├── diagnoser.py             대회 제출 코드 + 새 시나리오 진단
│   └── model/
│       ├── model.npz            정규화 기준 + CNN 3개(시드 0·1·2)의 가중치
│       └── config.json          입력 변수, 창 길이, 확정 규칙, 학습 설정
├── outputs/                     train.ipynb 실행 결과
│   ├── learning_curves.png      학습 곡선
│   ├── confusion_matrix.png     test confusion matrix
│   ├── test_probabilities.png   test 시나리오별 확률 그래프
│   └── results.json             모든 수치
├── data/                        입력 데이터 (수정하지 않음)
│   ├── runs_v2/                 91개 시나리오 (1초 1행, 학습용)
│   ├── contest_format_v2/       같은 시나리오의 평가 형식 CSV + answers.csv
│   ├── metadata_v2.csv          시나리오별 라벨, 강도, 주입·증상 시작 시각, 트립 여부
│   └── split_v2.csv             시나리오 단위 분할 (train 58 / val 23 / test 10)
└── kit/aop_contest_kit/         대회 스타터 키트 (수정하지 않음)
    ├── contest.py               점검·채점 프로그램
    └── samples/                 공식 샘플 (sample_NORMAL, sample_LTDN)
```

## train.ipynb 실행
1. 이 폴더를 Google Drive에 올리고 `train.ipynb`를 Colab에서 연다.
2. 맨 위에 아래 셀을 추가해 노트북 폴더로 이동한다.
   ```python
   from google.colab import drive; drive.mount('/content/drive')
   %cd /content/drive/MyDrive/aop_local
   ```
3. 위에서부터 차례로 실행한다(CPU 기준 약 30분).

셀 순서는 설정 → 데이터 확인 → 분할 → 정규화·윈도우 → 모델 구조 → 윈도우 길이 비교 → 학습 → 확정 규칙 선택 → test 평가 → 저장이다.
- 결과(학습 로그, 그래프, 점수표)는 노트북 출력과 `outputs/`에서 확인한다.
- 바꿀 만한 설정은 모두 1장 설정 셀에 있다: 창 길이 `W`, 노이즈 증강 `NOISE_TRAIN`, NORMAL 가중치 `NORMAL_WEIGHT`, 확정 규칙 `RULE_P`·`RULE_N`
- 실행하면 `Team5/model/`과 `outputs/`를 덮어쓴다.

## 모델
| 항목 | 내용 |
|---|---|
| 입력 | 변수 31개, 최근 10초, 변수별 [값, 값 − 5초 전 값] → (10, 62) |
| 정규화 | train의 변수별 min·max에 범위 10 % 여유 |
| 구조 | Conv1D(32,3) ×2 → GlobalAveragePooling → Dense(20) → Dense(6, softmax). 시드 3개 확률 평균 |
| 학습 | 노이즈 증강 0·0.5·1·2 %, NORMAL 가중치 ×3, early stopping |
| 확정 규칙 | 같은 고장 라벨이 확률 ≥ 0.9로 15초 연속 1위면 확정하고 이후 유지 |

## diagnoser.py
- 대회 양식: `Diagnoser(folder)` → `variables()` / `reset()` / `step(x)` / `probs()`. TensorFlow 없이 numpy로 계산한다.
- 새 시나리오 진단:
  ```bash
  python Team5/diagnoser.py 시나리오.csv              # 첫 판정 + 30초 간격 확률 요약
  python Team5/diagnoser.py 시나리오.csv 결과.csv     # 초별 확률·판정을 CSV로 저장
  ```
- 제출 점검: `python kit/aop_contest_kit/contest.py check Team5`

## 제출할 때
`Team5/`가 곧 제출 폴더다: `diagnoser.py`, `model/`, `README.md`(1쪽: 사용 변수, 전처리, 모델, 확정 규칙, 생산 데이터), `train.ipynb`(루트 노트북의 복사본). 최종 제출(12/13) 때는 발표 PDF를 추가한다.
사용 변수 목록은 `Team5_variables.txt`(한 줄에 하나, `variables()`와 같은 순서)로 따로 낸다.

제출 파일은 `Team5.zip`이고, 압축 안 맨 위에 `Team5/` 폴더가 있다. 다시 학습했거나 파일을 바꿨으면 아래 순서로 다시 만든다.
```bash
cp train.ipynb Team5/
rm -f Team5.zip && zip -r -X Team5.zip Team5 -x '*/__pycache__/*' '*.DS_Store'
python kit/aop_contest_kit/contest.py check Team5
```
