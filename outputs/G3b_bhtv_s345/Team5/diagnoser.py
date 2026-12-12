# -*- coding: utf-8 -*-
"""
AI사고진단 경진대회 제출 코드 (Team5, 5조)

매초 하는 일
  1) 이번 초의 CNS 변수 값을 기록한다. config에 파생 변수(input.derived, 예: D_CHG_NET = WCHGNO − WNETCH)가
     있으면 여기서 계산한다.
  2) 최근 10초를 모델 입력으로 만든다.   → (10초, 2F채널) = 입력 변수 F개 × [값, 5초 전과의 차이]
     값 채널은 기본이 (값 − train 최소 기준) / 범위다. config input.value_channel = 'relative'이면
     "시나리오 처음 10초 평균(기준값)과의 차이"로 바꾼다(센서가 통째로 치우치거나 배율이 걸려도 기준값에 같이 들어가 빠진다).
  3) CNN 3개에 넣고 확률을 평균한다.      → 라벨 6개의 확률
  4) 확정 규칙을 적용한다.               → 같은 고장이 확률 0.9 이상으로 12초 연속 1위면 확정
     config에 confirm_rule.fast가 있으면 예외를 둔다(예: POSRV는 확률 0.99 이상으로 3초 연속 1위여도 확정.
     POSRV가 크게 열리면 12초가 되기 전에 원자로가 트립해 평가가 끝나기 때문이다).
     config에 confirm_rule.clean이 있으면 처음 60초로 노이즈 유무를 한 번 판단한다(대회는 60~180초에 고장을
     주입하므로 이 60초는 반드시 정상이다). 어느 변수에도 노이즈가 없으면(깨끗) 60초부터는 확률 0.9 이상으로
     3초 연속 1위여도 확정한다(깨끗한 데이터에서는 확률이 흔들리지 않아 12초를 기다릴 이유가 없다).
  config에 위 키(raw_variables·derived·value_channel·fast·clean)가 없으면 예전 진단기와 똑같이 계산한다.

필요한 파일
  model/config.json : 입력 변수, 창 길이, 확정 규칙 등 설정 (사람이 읽는 파일)
  model/model.npz   : 학습된 숫자 (정규화 기준 + CNN 3개의 가중치, clean이 있으면 노이즈 판별 문턱)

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
    """CNN 하나의 예측. m = 가중치 묶음, x = (10, 2F) 입력 → 확률 (6,)"""
    h = relu(conv1d(x, m['conv1_w'], m['conv1_b']))   # (10, 2F) → (8, 32)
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
        self.var_names = cfg['input']['variables']        # 모델 입력 변수 (파생 변수 포함, 순서 고정)
        # 대회에서 받을 CNS 변수. 없으면(예전 config) 입력 변수 그대로
        self.raw_names = cfg['input'].get('raw_variables', self.var_names)
        # 파생 변수: {이름: [a, b]} → 값 = a − b
        self.derived = {k: tuple(v) for k, v in cfg['input'].get('derived', {}).items()}
        self.window = cfg['input']['window_sec']          # 10초 창
        self.lag = cfg['input']['change_lag_sec']         # 변화량 = 지금 값 − 5초 전 값
        # 값 채널: 'relative' = 기준값(시나리오 처음 base_sec초 평균)과의 차이, 없으면(예전 config) 'absolute'
        self.value_mode = cfg['input'].get('value_channel', 'absolute')
        self.base_sec = cfg['input'].get('base_sec', 10)
        self.p_min = cfg['confirm_rule']['min_prob']      # 0.9
        self.n_sec = cfg['confirm_rule']['consecutive_sec']   # 12
        # 빠른 확정 예외 {라벨: (최소 확률, 연속 초)}. 없으면(예전 config) 예외 없음
        self.fast = {k: (v['min_prob'], v['consecutive_sec']) for k, v in cfg['confirm_rule'].get('fast', {}).items()}
        # 깨끗할 때 규칙 {gate_sec, min_prob, consecutive_sec}. 없으면(예전 config) 쓰지 않음
        self.clean_rule = cfg['confirm_rule'].get('clean')

        w = np.load(os.path.join(folder, 'model', 'model.npz'))
        # 정규화: (값 − norm_low) / norm_scale. train 데이터의 최소·최대에 범위 10%씩 여유를 둔 값
        self.norm_low = w['norm_low']
        self.norm_scale = w['norm_scale']
        if self.clean_rule is not None:
            # 노이즈 판별(변수별): 처음 gate_sec초의 노이즈 크기가 gate_lim을 넘는 변수가 하나라도 있으면 노이즈 있음
            self.gate_lim = w['gate_lim']
            self.gate_ref = w['gate_ref']     # 값이 0 근처인 변수(경보·히터)의 크기 기준 = train 범위의 1 %
        # CNN 여러 개: 'm1_conv1_w' 같은 이름을 모델 번호별로 나눠 담는다
        self.models = []
        for i in range(1, cfg['model']['n_models'] + 1):
            pre = f'm{i}_'
            self.models.append({k[len(pre):]: w[k] for k in w.files if k.startswith(pre)})
        self.reset()

    def variables(self):
        """대회에 요청할 CNS 변수 (파생 변수는 여기서 계산하므로 빼고 재료만)."""
        return list(self.raw_names)

    def reset(self):
        """시나리오 시작마다. 기억을 모두 지운다."""
        self.history = []          # 지금까지 받은 값 (최근 15초만 유지)
        self.base_sum = None       # 기준값 계산용: 처음 base_sec초 값의 합
        self.base_n = 0            # 그 초 수
        self.streak_label = None   # 연속 1위 중인 고장 라벨
        self.streak_sec = 0        # 그 라벨이 연속 1위인 초 수
        self.fast_label = None     # 빠른 확정 예외 라벨이 높은 확률로 연속 1위 중이면 그 라벨
        self.fast_sec = 0          # 그 초 수
        self.t = -1                # 지금 시각 (시나리오 시작부터 초, 0부터)
        self.first_rows = []       # 처음 gate_sec초의 값 (노이즈 판별용)
        self.clean = False         # 처음 gate_sec초에 노이즈가 없었는가 (gate_sec초가 모여야 정해짐)
        self.clean_label = None    # 깨끗할 때 규칙: 확률 ≥ min_prob로 연속 1위 중인 고장 라벨
        self.clean_sec = 0         # 그 초 수 (처음부터 센다. 확정은 gate_sec초부터)
        self.decided = None        # 확정된 라벨 (한 번 정하면 끝까지 유지)
        self.prob = None           # 방금 계산한 확률 (probs()용)

    def step(self, x):
        # 1) 이번 초의 값 기록 (파생 변수 포함), 기준값 갱신
        self._push(x)
        self.t += 1
        # 1-2) 처음 gate_sec초가 다 모이면 노이즈 유무를 한 번 판단
        if self.clean_rule is not None and self.t == self.clean_rule['gate_sec'] - 1:
            self.clean = self._is_clean(np.array(self.first_rows))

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
    def _push(self, x):
        """이번 초의 값을 기록하고, 처음 base_sec초 동안은 기준값 합에 더한다."""
        row = np.array(self._read(x))
        if self.base_n < self.base_sec:
            self.base_sum = row.copy() if self.base_sum is None else self.base_sum + row
            self.base_n += 1
        self.history.append(row)
        self.history = self.history[-(self.window + self.lag):]
        if self.clean_rule is not None and len(self.first_rows) < self.clean_rule['gate_sec']:
            self.first_rows.append(row)

    def _is_clean(self, x):
        """처음 gate_sec초 (T, F) → 어느 변수에도 노이즈가 없으면 True.
        변수별 노이즈 크기 = 2차 차분의 표준편차(MAD로 추정: 밸브·경보가 한 번 바뀌는 계단에는 둔감)
        / (√6 × max(|평균|, gate_ref)). 곱셈 노이즈 σ이면 약 σ가 된다. 한 변수라도 gate_lim을 넘으면 노이즈 있음."""
        d2 = np.diff(x, 2, axis=0)
        s = np.median(np.abs(d2 - np.median(d2, axis=0)), axis=0) * 1.4826
        sigma = s / (np.sqrt(6) * np.maximum(np.abs(x).mean(axis=0), self.gate_ref))
        return not bool((sigma > self.gate_lim).any())

    def _read(self, x):
        """{CNS 변수: 값} → 모델 입력 변수 순서의 값 목록. 파생 변수는 a − b로 계산."""
        out = []
        for name in self.var_names:
            if name in self.derived:
                a, b = self.derived[name]
                out.append(float(x[a]) - float(x[b]))
            else:
                out.append(float(x[name]))
        return out

    def _make_input(self):
        """최근 10초 → (10, 2F) 입력.
        시나리오 시작 직후라 15초가 안 쌓였으면, 시작 전에도 첫 값이 계속됐다고 보고 앞을 채운다
        (그래서 시작 직후의 변화량은 0). 학습 때와 똑같은 방식이다."""
        a = np.array(self.history)
        need = self.window + self.lag                            # 15초
        if len(a) < need:
            a = np.vstack([np.repeat(a[:1], need - len(a), axis=0), a])
        now = a[self.lag:]                                       # 최근 10초 값
        before = a[:-self.lag]                                   # 각각 5초 전 값
        if self.value_mode == 'relative':                        # 기준값(처음 10초 평균)과의 차이
            value = (now - self.base_sum / self.base_n) / self.norm_scale   # (10, F)
        else:
            value = (now - self.norm_low) / self.norm_scale      # (10, F)
        change = (now - before) / self.norm_scale                # (10, F)
        return np.hstack([value, change])                        # (10, 2F)

    def _update_decision(self, prob):
        """같은 고장 라벨이 확률 ≥ 0.9로 1위인 초가 12초(config의 consecutive_sec) 이어지면 확정.
        예외: fast에 있는 라벨(POSRV)은 확률 ≥ 0.99로 1위인 초가 3초 이어져도 확정.
        깨끗할 때(clean): gate_sec초부터는 확률 ≥ 0.9로 1위인 초가 3초 이어져도 확정."""
        top = int(prob.argmax())
        f = self.fast.get(LABELS[top])
        if f is not None and prob[top] >= f[0]:             # 예외 라벨이 높은 확률로 1위
            if LABELS[top] == self.fast_label:
                self.fast_sec += 1
            else:
                self.fast_label, self.fast_sec = LABELS[top], 1
        else:
            self.fast_label, self.fast_sec = None, 0
        if top != 0 and prob[top] >= self.p_min:            # 고장 라벨이 기준 이상으로 1위
            if LABELS[top] == self.streak_label:
                self.streak_sec += 1
            else:
                self.streak_label, self.streak_sec = LABELS[top], 1
        else:                                               # 조건이 깨지면 처음부터
            self.streak_label, self.streak_sec = None, 0
        c = self.clean_rule
        if c is not None and top != 0 and prob[top] >= c['min_prob']:   # 깨끗할 때 규칙의 연속 (판별 전에도 센다)
            if LABELS[top] == self.clean_label:
                self.clean_sec += 1
            else:
                self.clean_label, self.clean_sec = LABELS[top], 1
        else:
            self.clean_label, self.clean_sec = None, 0
        if self.streak_sec >= self.n_sec:
            self.decided = self.streak_label
        elif f is not None and self.fast_sec >= f[1]:
            self.decided = self.fast_label
        elif self.clean and self.t >= c['gate_sec'] and self.clean_sec >= c['consecutive_sec']:
            self.decided = self.clean_label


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
