# 1208_v5b: v5b·v5c 데이터를 더한 학습 (outputs/1207 노트북 기준)

- `outputs/1207/train.ipynb`(12/7 제출본 학습 노트북)에서 **데이터만 바꾼** 실험이다. 학습 설정(변수, 하이퍼파라미터, 확정 규칙, early stopping)은 1207과 같다.
- 바꾼 것: 노트북 위치에 맞춘 경로 세 곳(`ROOT = BASE.parents[1]`, `TEAM = BASE`, Colab `%cd`)과 설명. v5b·v5c는 `add/data/aop_v5/`에 결과가 있으면 자동으로 들어간다(`USE_V5B`).
- 데이터: v2 91 + v3·v4 34 + v5 15 + v5b·v5c 72 = 214개 (v5c 6개는 `split_v5b.csv`에서 `source = v5c`, 모두 train).
  - v5b·v5c 분할: train 62, test 10(d2000 위상). **val 30개는 1207과 같아서 val 점수는 바로 비교할 수 있다.** test 합계는 v5b 10개가 더해져 이전 숫자와 직접 비교하지 않는다.
- 실행: Colab CPU에서 이 폴더로 이동해 위에서부터 실행한다(첫 셀의 `%cd` 경로를 Drive 위치에 맞춘다). 결과는 이 폴더의 `model/`, `outputs/`에 생긴다.
- `diagnoser.py`, `Team5_variables.txt`는 1207에서 복사했다.
