# baseline_v2 (기준선)

12/6 리허설 제출 모델이다(v2 train 58개로 학습, 변수 31개, 확정 규칙 p=0.9·N=15).
실험별 저장 방식을 만들기 전의 결과라서 다른 실험 폴더와 조금 다르다.

- `learning_curves.png`, `confusion_matrix.png`, `test_probabilities.png`, `results.json`, `train.ipynb`:
  원래 실행(12/6, v2 분할: val 23개) 결과 그대로다(커밋 5638cfd).
- `results_rescored.json`: 같은 모델을 재학습 없이 새 분할(val 30 · test 10)로 다시 채점한 결과다.
  `outputs/experiments.csv`의 baseline_v2 줄은 이 숫자다.
- `Team5/`: 이 모델의 제출 형식 폴더(diagnoser.py + model/). 지금 제출 폴더 `Team5/`와 같다.
