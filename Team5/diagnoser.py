# -*- coding: utf-8 -*-
"""
AI사고진단 경진대회 제출 코드 (Team5, 5조)

매초 하는 일
  1) 이번 초의 변수 값 31개를 기록한다.
  2) 최근 10초를 모델 입력으로 만든다.   → (10초, 62채널) = 변수 31개 × [값, 5초 전과의 차이]
  3) CNN 3개에 넣고 확률을 평균한다.      → 라벨 6개의 확률
  4) 확정 규칙을 적용한다.               → 같은 고장이 확률 0.9 이상으로 15초 연속 1위면 확정

필요한 파일
  model/config.json : 입력 변수, 창 길이, 확정 규칙 등 설정 (사람이 읽는 파일)
  model/model.npz   : 학습된 숫자 (정규화 기준 + CNN 3개의 가중치)

TensorFlow 없이 numpy만 쓴다. 파일은 __init__에서 한 번만 읽는다.
새 시나리오 진단: python diagnoser.py 시나리오.csv [초별결과.csv] → 첫 판정과 30초 간격 확률 요약
"""
import json
import os

import numpy as np

LABELS = ['NORMAL', 'POSRV[VO]', 'AXBD[LK]', 'LTDN[LK]', 'LTHX[LK]', 'TCS[VC]']


# ============================================================
# CNN 계산에 쓰는 기본 함수
# ============================================================
def relu(x):
    """음수는 0으로."""
    return np.maximum(x, 0.0)


def softmax(z):
    """점수 6개 → 합이 1인 확률 6개."""
    e = np.exp(z - z.max())
    return e / e.sum()


def conv1d(x, w, b):
    """1차원 합성곱 (패딩 없음).
    x: (시간, 입력 채널)   w: (커널 3, 입력 채널, 출력 채널)   b: (출력 채널,)
    시간 축으로 3칸씩 훑으므로 출력 시간 길이는 2만큼 줄어든다 (10 → 8 → 6)."""
    k = w.shape[0]
    n_out = x.shape[0] - k + 1
    out = np.empty((n_out, w.shape[2]))
    for t in range(n_out):
        out[t] = b + sum(x[t + j] @ w[j] for j in range(k))
    return out


def dense(x, w, b):
    """완전연결층. x: (입력,)  w: (입력, 출력)  b: (출력,)"""
    return x @ w + b


def cnn_predict(m, x):
    """CNN 하나의 예측. m = 가중치 묶음, x = (10, 62) 입력 → 확률 (6,)"""
    h = relu(conv1d(x, m['conv1_w'], m['conv1_b']))   # (10, 62) → (8, 32)
    h = relu(conv1d(h, m['conv2_w'], m['conv2_b']))   # (8, 32)  → (6, 32)
    h = h.mean(axis=0)                                 # (6, 32)  → (32,)   시간 방향 평균
    h = relu(dense(h, m['dense1_w'], m['dense1_b']))  # (32,)    → (20,)
    return softmax(dense(h, m['out_w'], m['out_b']))   # (20,)    → (6,)    라벨별 확률


# ============================================================
# 대회 양식 클래스
# ============================================================
class Diagnoser:
    def __init__(self, folder):
        """대회 시작 전 1회. 설정과 가중치를 읽는다."""
        cfg = json.load(open(os.path.join(folder, 'model', 'config.json'), encoding='utf-8'))
        self.var_names = cfg['input']['variables']        # 입력 변수 31개
        self.window = cfg['input']['window_sec']          # 10초 창
        self.lag = cfg['input']['change_lag_sec']         # 변화량 = 지금 값 − 5초 전 값
        self.p_min = cfg['confirm_rule']['min_prob']      # 0.9
        self.n_sec = cfg['confirm_rule']['consecutive_sec']   # 15

        w = np.load(os.path.join(folder, 'model', 'model.npz'))
        # 정규화: (값 − norm_low) / norm_scale. train 데이터의 최소·최대에 범위 10%씩 여유를 둔 값
        self.norm_low = w['norm_low']
        self.norm_scale = w['norm_scale']
        # CNN 여러 개: 'm1_conv1_w' 같은 이름을 모델 번호별로 나눠 담는다
        self.models = []
        for i in range(1, cfg['model']['n_models'] + 1):
            pre = f'm{i}_'
            self.models.append({k[len(pre):]: w[k] for k in w.files if k.startswith(pre)})
        self.reset()

    def variables(self):
        return list(self.var_names)

    def reset(self):
        """시나리오 시작마다. 기억을 모두 지운다."""
        self.history = []          # 지금까지 받은 값 (최근 15초만 유지)
        self.streak_label = None   # 연속 1위 중인 고장 라벨
        self.streak_sec = 0        # 그 라벨이 연속 1위인 초 수
        self.decided = None        # 확정된 라벨 (한 번 정하면 끝까지 유지)
        self.prob = None           # 방금 계산한 확률 (probs()용)

    def step(self, x):
        # 1) 이번 초의 값 기록
        self.history.append([float(x[name]) for name in self.var_names])
        self.history = self.history[-(self.window + self.lag):]

        # 2) 모델 입력 만들기
        inp = self._make_input()

        # 3) CNN 3개 확률 평균
        self.prob = np.mean([cnn_predict(m, inp) for m in self.models], axis=0)

        # 4) 확정 규칙
        if self.decided is None:
            self._update_decision(self.prob)
        return self.decided or 'NORMAL'

    def probs(self):
        """(선택) 화면 그래프용 확률. 채점과 무관."""
        if self.prob is None:
            return None
        return {label: float(np.clip(p, 0.0, 1.0)) for label, p in zip(LABELS, self.prob)}

    # ------------------------------------------------------------
    def _make_input(self):
        """최근 10초 → (10, 62) 입력.
        시나리오 시작 직후라 15초가 안 쌓였으면, 시작 전에도 첫 값이 계속됐다고 보고 앞을 채운다
        (그래서 시작 직후의 변화량은 0). 학습 때와 똑같은 방식이다."""
        a = np.array(self.history)
        need = self.window + self.lag                            # 15초
        if len(a) < need:
            a = np.vstack([np.repeat(a[:1], need - len(a), axis=0), a])
        now = a[self.lag:]                                       # 최근 10초 값
        before = a[:-self.lag]                                   # 각각 5초 전 값
        value = (now - self.norm_low) / self.norm_scale          # (10, 31)
        change = (now - before) / self.norm_scale                # (10, 31)
        return np.hstack([value, change])                        # (10, 62)

    def _update_decision(self, prob):
        """같은 고장 라벨이 확률 ≥ 0.9로 1위인 초가 15초 이어지면 확정."""
        top = int(prob.argmax())
        if top != 0 and prob[top] >= self.p_min:            # 고장 라벨이 기준 이상으로 1위
            if LABELS[top] == self.streak_label:
                self.streak_sec += 1
            else:
                self.streak_label, self.streak_sec = LABELS[top], 1
        else:                                               # 조건이 깨지면 처음부터
            self.streak_label, self.streak_sec = None, 0
        if self.streak_sec >= self.n_sec:
            self.decided = self.streak_label


# ============================================================
# 새 시나리오 진단: python diagnoser.py 시나리오.csv [초별결과.csv]
# ============================================================
if __name__ == '__main__':
    import sys
    import pandas as pd
    if len(sys.argv) < 2:
        sys.exit('사용: python diagnoser.py 시나리오.csv [초별결과.csv]')
    d = Diagnoser(os.path.dirname(os.path.abspath(__file__)))
    data = pd.read_csv(sys.argv[1])
    data.columns = [str(c).strip() for c in data.columns]
    missing = [v for v in d.variables() if v not in data.columns]
    if missing:
        sys.exit('CSV에 없는 변수: ' + ', '.join(missing))
    rows, first = [], None
    for t, rec in enumerate(data[d.variables()].to_dict('records')):
        judged = d.step(rec)
        p = d.probs()
        if first is None and judged != 'NORMAL':
            first = (t, judged)
        rows.append({'time_s': t, **{f'P({k})': round(v, 4) for k, v in p.items()},
                     'top': max(p, key=p.get), 'judgment': judged})
    table = pd.DataFrame(rows)
    print(f'{len(rows)}초 진단. 첫 판정: ' + (f'{first[0]}초 {first[1]}' if first else '없음 (끝까지 NORMAL)'))
    print(table.iloc[::30].to_string(index=False))           # 30초 간격 요약
    if len(sys.argv) > 2:                                    # 초별 전체 결과는 경로를 줄 때만 저장
        table.to_csv(sys.argv[2], index=False, encoding='utf-8-sig')
        print('초별 결과 저장:', sys.argv[2])
