"""5단계: 도메인 변수 + 세트 A~E.
v2(2026-12-01): 환경변수 AOP_VER=v2면 filter_v1_v2.csv·imp_v1_v2.json → sets_v2.json.
세트 E(고장별 중요도 상위 10개 합집합 + 도메인)를 추가했다. Shin et al. 2024(NET 56:558)는 RFECV·평균 이상보다
고정 개수 선택이 학습하지 않은 조건에서 더 좋았다고 보고했다. C(상위 20)·D(상위 50)도 고정 개수 방식이다."""
import os, json, pandas as pd
VER = os.environ.get('AOP_VER', 'v1')
f = pd.read_csv(f'filter_v1_{VER}.csv').set_index('var')
r = json.load(open(f'imp_v1_{VER}.json'))
# 강의 L13 증상 + 증상 분석(데이터생산_요약 7절). 중복(|r|>0.98)으로 빠진 변수는 남은 대표 변수로 바꿈
DOMAIN = {
 'POSRV[VO]': ['ZINST58', 'ZINST47', 'KLAMPO112', 'ZINST66', 'ZINST55', 'KBHON'],   # 가압기 압력, PRT 온도(=PRT 압력), PORV 열림 표시등, 살수 유량, 히터
 'AXBD[LK]': ['ZINST39', 'ZINST63', 'ZINST66'],                                    # 충전 유량(=충전 밸브 개도), 가압기 수위, 살수 유량
 'LTDN[LK]': ['ZINST44', 'ZINST41', 'ZINST43', 'UCCWNR', 'WLETDNO', 'ZINST63'],     # RHX 출구온도, NRHX 출구온도, 충전 출구온도, L/D HX CCW 출구온도, 유출 유량
 'LTHX[LK]': ['ZINST41', 'ZINST36', 'ZINST30', 'WDEMI', 'ZINST63'],                 # NRHX 출구온도, 유출 배압(=유출 유량·PV145), VCT 수위, 탈염기 유량
 'TCS[VC]': ['ZINST104', 'ZINST101', 'ZINST1', 'ZINST49', 'ZINST59'],               # HP 터빈 제어밸브, 주증기 유량, 원자로 출력, SG 압력 대표, 냉각재 평균온도
}
# 고장과 물리적 연결이 없고 정상 운전 중 시간에 따라 단조 변화하는 변수(시계 역할 의심). 기본 세트에서 뺀다.
CLOCK = ['KZBANK4', 'WHDTCD', 'PHDTP', 'WRAW', 'ZINST112', 'ZINST109', 'WLPTEX']
# v2: 드리프트 표시 변수(WDEMI, ZINST30, ZINST55, KSARW 등)는 빼지 않는다. v2 정상 궤적이 공식 sample_NORMAL과
# 초 단위로 같아서(2026-12-01 확인) 평가에서도 같은 궤적을 따른다. 시계 의심은 v1 목록 그대로.
dom_all = sorted(set(sum(DOMAIN.values(), [])))
bad = [v for v in dom_all if f.loc[v].status != 'pass']
if bad:
    print('domain vars not pass (빠짐):', {v: (f.loc[v].status, f.loc[v].dup_of) for v in bad})
dom = [v for v in dom_all if v not in bad]
def union(key):
    s = set()
    for a in r: s |= set(r[a]['lists'][key])
    return s
sets = {'A': set(dom), 'B': union('rfecv') | set(dom), 'C': union('top20') | set(dom), 'D': union('top50') | set(dom),
        'E': union('top10') | set(dom)}
sets = {k: sorted(v - set(CLOCK), key=lambda x: (not x.startswith('ZINST'), x)) for k, v in sets.items()}
for k, v in sets.items(): print(k, len(v), v if len(v) < 40 else v[:40])
print('clock_suspect:', CLOCK)
json.dump({'domain': DOMAIN, 'clock_suspect': CLOCK, 'sets': sets}, open(f'sets_{VER}.json', 'w'), ensure_ascii=False, indent=1)
