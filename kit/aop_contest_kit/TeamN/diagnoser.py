# -*- coding: utf-8 -*-
"""AI사고진단 팀 경진대회 제출 양식. 클래스 이름과 메서드 4개의 형식(인자, 반환값)을 지킬 것. probs()는 선택."""

LABELS = ['NORMAL', 'POSRV[VO]', 'AXBD[LK]', 'LTDN[LK]', 'LTHX[LK]', 'TCS[VC]']


class Diagnoser:
    def __init__(self, folder):
        """경진대회 시작 전 1회 호출. folder = TeamN 폴더 경로 (파일은 이 경로 기준으로 열 것)."""
        # Keras 모델은 tf.function으로 감싸 부를 것 (매초 model.predict()보다 약 20배 빠름). 예:
        # model = tf.keras.models.load_model(os.path.join(folder, 'model', 'model.keras'))
        # self.predict = tf.function(lambda x: model(x, training=False))

    def variables(self):
        """사용할 CNS 변수 이름 리스트를 반환."""
        return []

    def reset(self):
        """시나리오 시작마다 호출."""

    def step(self, x):
        """매초 호출. x = {변수 이름: 값} (1초분, CNS 원래 단위).
        LABELS 중 하나(문자열)를 반환. 진단을 확정하기 전에는 'NORMAL'. 1회 실행은 1초 이내."""
        return 'NORMAL'

    def probs(self):
        """(선택) step() 바로 뒤에 호출. 방금 step()의 라벨별 확률 {라벨: 확률(0~1)}을 반환, 없으면 None.
        경진대회 화면의 그래프에만 쓰고 채점에는 쓰지 않음. 실행 시간은 step()에 합산 (합쳐서 1초 이내)."""
        return None
