# TeamN: CNS AOP 진단 (1D-CNN + 확정 규칙)

## 사용 변수 (31개, `model/config.json`)
ZINST1, ZINST101, ZINST104, ZINST15, ZINST30, ZINST36, ZINST39, ZINST4, ZINST41, ZINST43, ZINST44, ZINST47, ZINST49, ZINST55, ZINST56, ZINST58, ZINST59, ZINST63, ZINST66, BTV143, KBHON, KLAMPO112, KLAMPO309, KLAMPO312, KSARW, QPRZ, UCCWNR, USUBMA, WDEMI, WLETDNO, WRHDT

- **선정 방법**
  - 상수, 노이즈 1%에 묻히는 변수, 중복(\|r\| > 0.98)을 먼저 제거했다. 984개 중 112개가 남았다.
  - 고장별 one-vs-rest Extra Trees(나무 200개)로 중요도를 구했다. 특성은 값과 5초 변화량이고, 노이즈 0.5·1% 사본을 함께 넣었다. 교차검증은 시나리오 단위 GroupKFold다.
  - **고장별 상위 10개의 합집합**에 강의 L13 증상 변수를 더했다. 근거는 Shin et al., NET 56 (2024)의 고정 개수 선택이다.
- **뺀 변수**
  - 정답을 직접 주는 변수: 고장 주입 변수(BPORV, BHTV), malfunction 번호, 수동 전환 스위치
  - 시간·상태 변수
  - 실행마다 위상이 다른 깜박임 변수: KLAMPO261, CAUTRDC

## 전처리
- 최근 10초 창을 쓴다. 변수별 채널은 [값, 값 − 5초 전 값]이다. 시나리오 시작 전은 첫 값으로 채운다(변화량 0).
- 정규화: train 원본의 변수별 min·max에 범위의 10%씩 여유를 둔다. 변화량도 같은 범위로 나눈다.
- 시간(KCNTOMS)이나 경과 시간은 입력에 쓰지 않는다. 시작 시점이 비공개이기 때문이다.

## 모델
- 구조: Conv1D(32, 3, relu) → Conv1D(32, 3, relu) → GlobalAveragePooling → Dense(20, relu) → Dense(6, softmax)
- 학습: Adam 1e-3, 배치 256, 조기 종료(val 손실, patience 15)
- 클래스 가중치는 균형 가중치를 쓰고, NORMAL만 ×3을 곱했다.
- 증강: 곱셈 가우시안 노이즈 0, 0.5, 1, 2%
- 라벨: 정상 = 정상 운전 + 각 시나리오의 주입 전 구간. 고장 = 증상 시작부터. 주입 후 증상 전 구간은 학습에서 뺐다.
- 제출: 시드 3개 모델의 **확률 평균**을 쓴다(앙상블). TensorFlow 없이 numpy로 추론하며, Keras와의 오차는 < 1e-5다. step() 평균 0.3 ms.
- 파일: `model/config.json`(입력 변수, 층 구조, 확정 규칙을 사람이 읽는 형태로), `model/model.npz`(정규화 기준 `norm_low`·`norm_scale` + 모델별 가중치 `m1_conv1_w` … `m3_out_b`). `diagnoser.py`는 1) 값 기록 → 2) 입력 만들기 → 3) CNN 3개 확률 평균 → 4) 확정 규칙 순서로 읽으면 된다.

## 확정 규칙
- 같은 고장 라벨이 **확률 ≥ 0.9로 15초 연속 1위**면 그 라벨을 확정하고 이후 유지한다. 그 전에는 NORMAL을 낸다.
- 0.9와 15는 val 점수와 공식 샘플로 골랐다. 노이즈 0~5%를 넣은 정상 운전 오경보 시험도 함께 봤다.
- N = 7이면 val 점수는 더 높았다. 하지만 정상 운전 + 노이즈 2%에서 70%가 오경보였다. N = 15에서는 0%다.

## 생산 데이터
- CNS 시뮬레이터, 시나리오마다 `startA`(IC 없음, 공식 샘플과 같은 초기 상태) → Run → `stopA`로 만들었다. 1초 1행, 984개 변수.
- 91개 시나리오: AXBD 21, LTDN 18, LTHX 18, POSRV 16, TCS 16, NORMAL 2
  - 강도는 강의 범위에서 약함~강함이다(POSRV BPORV 0.005~1, TCS BHTV 1~90% 감소, MALF 1~100).
  - 주입 시각은 60~180초 사이 무작위다.
  - POSRV·TCS는 주입 5초 전에 수동 전환했다.
- 분할: 시나리오 단위로 train 58, val 23, test 10이다.

## 결과
- test(10개 × 노이즈 0·1·2%): **30개 모두 정답, 392.4/450점**, 지연 중앙값 16초(평균 27초, 약한 AXBD는 40~119초)
- 공식 샘플: LTDN 정답(지연 14초), NORMAL 정상 유지

## 학습 코드 (`train/`)
실행 순서는 다음과 같다. 모두 `AOP_VER=v2`로 실행한다.
1. `load.py` → `filter2.py` → `imp3.py filter_v1_v2.csv` → `sets5.py`
2. `train.py E --noise 0 0.005 0.01 0.02 --drop KLAMPO261 CAUTRDC --normal-weight 3 --suffix=-n2w3`
3. `make_ens.py` → `tune.py` / `select_final.py` / `noise_stress.py`
