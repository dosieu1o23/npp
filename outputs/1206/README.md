# v3: v3·v4 데이터 추가 + 변수 추가 + 강건성 증강 (2026-12-05)

기존 파일(`../train.ipynb`, `../TeamN/`, `../data/runs_v2/` 등)은 그대로 두고, 이번에 새로 만든 것만 이 폴더에 모았다.
모델 구조(1D-CNN), 10초 창, 확정 규칙(p = 0.9, N = 15)은 기존과 같다. 단 POSRV만 빠른 확정 예외(확률 ≥ 0.99로 3초 연속)를 더했다(12/6).

## 폴더 구성
```
v3/
├── README.md                  이 파일
├── train_v3.ipynb             학습 전체 (기존 train.ipynb를 바탕으로 데이터·변수·증강·평가만 바꿈)
├── scripts/
│   ├── make_metadata_v3.py    v3·v4 후처리 (서버 make_metadata_v2.py를 고친 것)
│   ├── paramlog_rows.py       PARAMLOG 읽기 (서버 스크립트 복사본)
│   └── sensor_fault_check.py  센서 하나 고장 점검 (학습 후 실행, 오경보만 셈)
├── data/
│   ├── lists/                 log_vars_v1.dat(기록 변수 984개), model_input_exclude_v1.tsv
│   ├── runs_v3/               34개 시나리오, 1초 1행, 984열 (KCNTOMS 포함)
│   ├── contest_format_v3/     평가 형식 CSV + answers.csv (file,label,inject,end)
│   ├── metadata_v3.csv        라벨, 강도, 주입 시각(검증: 고장 26개 모두 ok), 증상 시각, 트립
│   ├── logs_v3/               주입 vs 증상 비교표, 변수별 증상 순서
│   └── split_v3.csv           v2 91개 + v3·v4 34개 분할 (train 77 / val 30 / test 18)
├── TeamN/
│   ├── diagnoser.py           제출 진단기. 파생 변수(D_CHG_NET) 계산 추가
│   └── model/                 train_v3.ipynb를 실행하면 생김
└── outputs/                   train_v3.ipynb 실행 결과 (그림, results.json)
```
v3·v4 원본은 저장소 맨 위 `data/aop_v3_1204/`, `data/aop_v4/`에 있다(서버에서 받은 그대로, 읽기만 함).

## 1. 후처리 (이미 실행함, 다시 할 때만)
```
python v3/scripts/make_metadata_v3.py
```
- numpy가 필요하다. 이 PC에서는 Windows Python이 막혀 있어 WSL에서 실행했다(약 1분).
- 기준 정상 궤적은 `NORMAL_long1500_r01`이다. d300 run이 700초를 넘어서 600초짜리 NORMAL_r01로는 비교할 수 없다.
- `_d300` 5개는 앞 300초를 잘라 냈다. 주입 시각이 이름의 i 값 근처(94~138초)가 된다.
- `NORMAL_long1500_r01`은 0~899행(`_a`, train), 900~1199행(`_b`, val: 900초 늦게 시작한 정상), 1200행~끝(`_c`, test: 1200초 늦게 시작)으로 나눴다(12/5 수정, 전에는 `_a`·`_b` 두 개).
- `NORMAL_r01_snap0`은 106.6초에 트립해서 뺐다.
- `NORMAL_long900_r01_ic1`(IC를 불러온 다른 출발 상태)은 **train**에 둔다(12/5 두 번째 수정. 처음에는 `robust`, 그다음 test). 히터 100 % 구간과 ZINST4 −0.45가 있는 정상이라, 늦은 정상 상태를 가르치는 데 쓴다.
- 노트북 안에서 train의 `NORMAL_long1500_r01_a`를 300·600행부터 잘라 `@300`·`@600` 조각으로 train에 더한다(`LATE_CROPS`, 파일은 만들지 않음).

## 2. 학습 (Colab)
1. 저장소 폴더 전체(`github/`)를 Google Drive에 올린다. `data/aop_v3_1204`, `data/aop_v4`, `data/aop_v4.zip`은 학습에 필요 없으니 빼도 된다.
2. `v3/train_v3.ipynb`를 Colab에서 열고, 첫 코드 셀의 `%cd` 경로를 올린 위치에 맞게 고친다.
3. **과제 규칙: Colab CPU 런타임에서 학습한다**(GPU로 바꾸지 않는다). train 창은 약 25만 개(0.94 GB, 원본 + 증강 8벌)다. 12/5 로컬 CPU 확인 실행에서는 2 epoch에 20초가 걸렸다. Colab CPU는 이보다 느릴 수 있어 전체 1~1.5시간으로 잡는다(로컬 기준 epoch당 약 10초 × 약 80 epoch × 시드 3개 = 약 40분). 오래 걸리는 동안 런타임이 끊기지 않게 창을 열어 둔다.
4. 위에서부터 차례로 실행한다. 결과는 `v3/TeamN/model/`과 `v3/outputs/`에 생긴다.
5. (점검) 센서 하나 고장 점검: 학습이 끝난 뒤 `github/`에서 `python v3/scripts/sensor_fault_check.py`. Colab 노트북 안에서는(현재 폴더가 `v3/`) 새 셀에 `!python scripts/sensor_fault_check.py`. 정상 6개 × 고장 7종(멈춤, ±5%, ±10%, 스파이크 10%, 0) × 변수 46개에서 오경보가 나는지 본다. CPU로 약 5분 걸린다. 결과는 `v3/outputs/sensor_fault_check*.csv`에 저장된다. 학습에는 쓰지 않는다.

## 3. 바뀐 것
| 항목 | 기존 (train.ipynb) | v3 (train_v3.ipynb) |
|---|---|---|
| 데이터 | v2 91개 | v2 91개 + v3·v4 34개 + 늦게 시작한 정상 조각 2개(train). `_ic1`은 train |
| 입력 변수 | 31개 | 47개 = 31 + 추가 권장 7(D_CHG_NET 포함) + 선택 9 (`plan/variables_to_add.csv`) |
| 대회에 요청할 변수 | 31개 | 46개 (D_CHG_NET은 진단기가 WCHGNO − WNETCH로 계산) |
| 증상 시작 라벨 | onset_noise1 (후보 770개 기준) | onset_noise1과 **입력 변수 47개 기준** 중 이른 쪽 |
| train 증강 | 곱셈 노이즈 0·0.5·1·2 % (4벌) | 원본 + 곱셈 1·2·3 % + 덧셈 1·3 % + 값 이동 ±2·3 % (8벌) |
| 정상 오경보 점검 | NORMAL_r02, sample_NORMAL | val 정상 3개, sample_NORMAL, **test 정상 2개(늦게 시작 `_c`, 터빈 수동 전환 150초)** |
| test | v2 고장 11개 | 기존 11개 + 정상 2개 + 약한 고장 5개(AXBD s3, LTDN s3, LTHX s3, POSRV 0.015, TCS s3) = 18개 |
| 변수 빼기 비교 | 없음 | 7-3: `DROP_CANDIDATES`(기본 ZINST4)를 빼고 시드 0 모델을 하나 더 학습해 val로 비교. 좋으면 1장 `VARS_DROP`에 넣고 다시 실행 |
| 값 채널 (12/5) | (값 − train 최소) / 범위 (절대 수준) | **(값 − 시나리오 처음 10초 평균) / 범위** (시작 대비 변화, `VALUE_MODE = 'relative'`). 진단기도 같은 계산. 센서 치우침·배율에 의한 정상 오경보를 줄이려는 것 |
| 노이즈 증강 (12/5) | 사본 8벌을 한 번 만들어 매 epoch 재사용 | **매 epoch 새로 뽑음**(종류·크기는 같음). 재사용하면 그 노이즈 모양을 외워 노이즈 정상 오경보가 epoch마다 늘었다 |
| early stopping (12/5) | val 손실 | **매 epoch val 대회 점수**(val × 노이즈 없음·곱셈 2 %·덧셈 2 % + `sample_NORMAL` 노이즈 사본 오경보 −5점). val 손실은 약한 LTHX(`LTHX_s002_i110_r01_d300`) 하나가 끌어올려 epoch 1에서 멈췄다 |
| 확정 규칙 (12/6) | 모든 고장 확률 ≥ 0.9로 15초 연속 | **+ POSRV 예외: 확률 ≥ 0.99로 3초 연속이면 확정**. 평가는 트립에서 끝나는데 POSRV를 크게 열면 3.5~9초에 트립해 늘 미탐지였다. 같은 가중치로 val 노이즈 10조건 합 3053 → 3340, POSRV로 잘못 확정한 경우 0건 |
| 원인 분석 | 없음 | 7-2(val)·8-1(test): 시나리오별 결과표, 오경보·미탐지 때 원인 변수(가림 효과, 정상 범위 밖) |
| 강건성 표 | 없음 | 7-1: 곱셈 0~3 %, 덧셈 1~3 %, ×1.02, ×0.98, 변수별 ±3 % |

- 덧셈 노이즈 크기 = 비율 × (train에서 그 변수의 최소~최대 범위)
- 값 이동 = 시나리오마다 변수별 배율 1 + U(−a, a)를 고정하고 곱셈 노이즈 1 %를 더함
- 노이즈와 이동은 CNS 원값에 입히고 D_CHG_NET은 그 뒤에 계산한다(대회 데이터와 같은 순서)

## 4. 주의할 점
- **CAUTRDC**: 12/1에 "실행마다 깜박임 위상이 달라 정상 오경보를 만든다"는 이유로 뺐던 변수다. 계획 파일대로 다시 넣었다. 7장·7-1의 정상 오경보가 늘면 `VARS_OPT`에서 빼고 다시 학습한다.
- **WNETCH, WNETLD**: 11/27에 "고장 강도가 식에 바로 들어가는 내부 수지값"이라 입력에서 뺐던 변수다(서버 CLAUDE.md 4장). 계획 파일대로 넣었다.
- **test**: 기존 11개는 12/1에 한 번 채점했으므로 참고용이다. 12/5에 넣은 8개(정상 3 + 약한 고장 5)가 이번 test의 핵심이다. 변수·설정 결정은 val(7장, 7-1, 7-2)로 하고, test(8-1)는 같은 원인이 나오는지 확인하는 데 쓴다.
- **12/5 첫 Colab 결과**: 긴 정상의 900초 이후와 `_ic1`에서 TCS 오경보가 났다. 정상 운전에서도 가압기 히터(ZINST55, QPRZ)가 약 1000초 주기로 0~100 %를 오가고 ZINST4가 천천히 내려가는데, 학습 정상은 이 늦은 상태를 몰랐다. 평가에서 고장은 CNS 시작 후 60~180초에만 들어오지만 정상 시나리오는 늦은 상태로 나올 수 있으므로, `_ic1`을 train에 넣고 ZINST4 빼기를 7-3에서 비교한다.
- **`scripts/sensor_fault_check.py`**: 정상 목록이 12/5 분할 전 기준(val 정상 4개 + ic1)으로 적혀 있다. `NORMAL_long1500_r01_b`는 이제 300행이라 앞 300초만 점검된다.
- 제출 전에 Colab에서 `contest.py check v3/TeamN`을 한 번 돌린다(노트북 9장에서 자동으로 함).
