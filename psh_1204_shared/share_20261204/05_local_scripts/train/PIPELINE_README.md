# 최종 모델이 만들어진 과정: 핵심 파일 모음

최종 진단 모델(`TeamN/`)을 만드는 데 **실제로 쓰인 파일만** 단계 순서대로 모았다. 버린 실험 모델(세트 A~D, 잔차 입력, 정상 가중치 ×6 등)은 넣지 않았다.
- 원본 위치는 각 표의 "원본" 열에 있다. 여기 있는 것은 읽기용 **사본**이다.
- 코드는 원래 폴더 구조(`varsel/`, `work/`, `data/`)를 기준으로 경로가 짜여 있다. 실행은 원본 위치에서 한다.
- 큰 원본 데이터(시나리오 CSV 91개, 약 190 MB)는 넣지 않았다: `data/runs_v2/`(학습용), `data/contest_format_v2/`(평가 형식).

```
CNS 데이터 91개 → ① 나누기 → ② 변수 고르기 → ③ CNN 학습(×3) → ④ 확정 규칙·점검 → ⑤ test 1회 → ⑥ 제출 폴더
```

---

## 1_data: 어떤 데이터로, 어떻게 나눴나
| 파일 | 내용 | 원본 |
|---|---|---|
| `metadata_v2.csv` | 시나리오 91개의 정답 정보: 라벨, 강도, 주입 시각, 증상 시작 시각(`onset_noise1_s`), 평가 끝, 트립 여부 | `data/` |
| `split_v2.csv` | 시나리오 단위 분할: train 58 / val 23 / test 10 | `varsel/` |
| `exclude_names.txt` | 입력에서 처음부터 뺀 변수(정답 힌트, 수동 스위치, 시간 변수 등 214개) | `data/` |

## 2_variable_selection: 984개 변수 → 31개
| 파일 | 하는 일 |
|---|---|
| `load.py` | 시나리오 CSV를 한 표로 읽음 (`AOP_VER=v2`면 v2 데이터) |
| `filter2.py` | 상수, 너무 작은 변화, 중복(\|r\| > 0.98) 제거 → 112개 후보 |
| `imp3.py` | **Extra Trees**: 고장 5종마다 "이 고장 vs 나머지"로 중요도 계산, RFECV로 개수 찾기 |
| `sets5.py` | 도메인 변수(강의 L13 증상) + 중요도 목록으로 세트 A~E 만들기 |

| 결과 (`results/`) | 내용 |
|---|---|
| `filter_v1_v2.csv` | 변수마다 통과/상수/중복 여부 |
| `imp_v1_v2.json` | 고장별 변수 중요도와 상위 10·20·50개 목록 |
| `imp_v2.log` | 실행 기록 (고장별 상위 5개 변수) |
| `sets_v2.json` | 세트 A~E 변수 목록. **최종은 세트 E(33개) − KLAMPO261, CAUTRDC = 31개** |

## 3_training: CNN 학습
| 파일 | 하는 일 |
|---|---|
| `common.py` | 공통 함수: 정규화(`fit_norm`), 노이즈(`add_noise`), 10초 창(`windows`), 라벨(`row_labels`), numpy 추론(`np_forward`), 확정 규칙(`apply_rule`), 채점(`score`) |
| `train.py` | **학습 본체.** 모델 구조(`make_model`), 학습(`model.fit`), 조기 종료(`EarlyStopping`), 저장 |
| `make_ens.py` | 시드 3개의 확률을 평균한 앙상블 결과 만들기 |

최종 모델 학습 명령:
```bash
AOP_VER=v2 python train.py E --seeds 0 1 2 --noise 0 0.005 0.01 0.02 \
  --drop KLAMPO261 CAUTRDC --normal-weight 3 --suffix=-n2w3
```

| 결과 | 내용 |
|---|---|
| `models/E-drop-n2w3_s0.npz` ~ `_s2.npz` | **학습된 모델 3개** (가중치 + 정규화 기준). 제출용 `model.npz`는 이 3개를 합친 것 |
| `models/E-drop-n2w3_s0.json` ~ `_s2.json` | 각 모델의 입력 변수와 학습 설정 |
| `models/train_log_E-drop-n2w3.json` | 모델별 요약: 돈 epoch, 저장한 epoch, val 손실·정확도, 학습 시간 |
| `learning_curves/learning_curves.json` | 3개 모델의 **epoch별** train/val 손실·정확도 (학습 곡선 숫자) |
| `learning_curves/E-drop-n2w3h_s*_hist.json` | 위와 같은 내용의 모델별 원본. 같은 설정으로 다시 학습해 기록했고, 가중치가 원래 모델과 완전히 같음을 확인함 |

학습 설정: Adam(학습률 0.001), 배치 256, 최대 200 epoch, 조기 종료(val 손실 15 epoch 개선 없으면 멈추고 최고 epoch로 되돌림)

| 모델 | 돈 epoch | 저장 epoch | val 손실 | val 정확도 |
|---|---|---|---|---|
| 시드 0 | 154 | 139 | 0.065 | 97.8% |
| 시드 1 | 86 | 71 | 0.124 | 96.1% |
| 시드 2 | 95 | 80 | 0.090 | 95.8% |

## 4_rule_and_checks: 확정 규칙 고르기와 점검
| 파일 | 하는 일 |
|---|---|
| `tune.py` | (p, N) 격자마다 val 점수 계산 (노이즈 0·1·2%) |
| `select_final.py` | 앙상블로 val + 공식 샘플 + 시작 시점 어긋남을 한 표로 비교 |
| `noise_stress.py` | 정상 운전에 노이즈 0~5%를 넣어 오경보율 측정 |
| `sample_eval.py` | 공식 샘플 2개 채점 |
| `checks.py` | 값 ×1.02 이동, 약한 AXBD 등 강의 점검 항목 |

| 결과 (`results/`) | 내용 |
|---|---|
| `select_final.csv` | (p, N)별 val·샘플 점수표 → **p = 0.9, N = 15**를 고른 근거 |
| `final_checks.txt` | 노이즈 스트레스, ×1.02, KLAMPO112·ZINST104 제외판 비교 |
| `score_samples.csv` | 공식 샘플 채점: LTDN 정답 13.83점, NORMAL 정상 유지 |

## 5_test: 마지막 1회 채점
| 파일 | 내용 |
|---|---|
| `make_test_set.py` | test 10개를 평가 형식 + 노이즈 1·2% 사본으로 만듦 (30개) |
| `final_test.txt` | `contest.py` 실행 기록 (check PASS, 샘플, test) |
| `score_test.csv` | test 30개 시나리오별 결과: **30/30 정답, 392.4/450점** |

## 6_submission: 제출 폴더 만들기
| 파일 | 내용 |
|---|---|
| `make_team.py` | 모델 3개를 `model.npz` 하나로 묶고, `config.json`·학습 기록과 함께 `TeamN/`을 만듦 |
| `diagnoser.py` | 대회 양식 코드: 1) 값 기록 → 2) 입력 만들기 → 3) CNN 3개 평균 → 4) 확정 규칙 |
| `README.md` | 제출용 1쪽 설명 |
| `train.ipynb` | 학습 재현 노트북 |

## RESULTS.md
전체 결과 보고서. **8장이 최종(v2) 결과**이고 1~7장은 처음 데이터(v1) 기록이다.
