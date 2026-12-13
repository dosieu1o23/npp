"""report_수정본.docx(G2) → v7 최종 모델(E15_v7 + POSRV 2초) 발표자료. 압축 푼 폴더(rep/)의 document.xml을 고친다.
python edit_report.py <rep 폴더> <summary.csv> <stage_scores.png>"""
import re, sys, shutil, struct, csv
from pathlib import Path

REP, SUMMARY, FIG5 = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
DOC = REP / 'word' / 'document.xml'
x = DOC.read_text(encoding='utf-8')
P_RE = re.compile(r'<w:p\b[^>]*?(?:/>|>.*?</w:p>)', re.S)
T_RE = re.compile(r'<w:t(?:\s[^>]*)?>([^<]*)</w:t>')


def text(p):
    return ''.join(T_RE.findall(p))


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def find_par(sub):
    hits = [m for m in P_RE.finditer(x) if sub in text(m.group(0))]
    assert len(hits) == 1, (sub, len(hits))
    return hits[0]


def rebuild(p, new):
    """문단의 글을 new로 바꾼다. pPr과 첫 run의 rPr을 유지한다."""
    ppr = re.search(r'<w:pPr>.*?</w:pPr>', p, re.S)
    rpr = re.search(r'<w:r\b[^>]*>(<w:rPr>.*?</w:rPr>)', p, re.S)
    head = re.match(r'<w:p\b[^>]*>', p).group(0)
    return head + (ppr.group(0) if ppr else '') + f'<w:r>{rpr.group(1) if rpr else ""}<w:t xml:space="preserve">{esc(new)}</w:t></w:r></w:p>'


def set_par(sub, new):
    global x
    m = find_par(sub)
    x = x[:m.start()] + rebuild(m.group(0), new) + x[m.end():]


def replace_in_par(sub, old, new):
    """문단 안의 한 run 글자만 바꾼다(서식 유지). old가 한 run 안에 있어야 한다."""
    global x
    m = find_par(sub); p = m.group(0)
    assert p.count(esc(old)) == 1, (sub, old)
    x = x[:m.start()] + p.replace(esc(old), esc(new)) + x[m.end():]


def after_par(sub, xml):
    global x
    m = find_par(sub)
    x = x[:m.end()] + xml + x[m.end():]


def table_after(caption):
    i = x.index(caption); s = x.index('<w:tbl>', i); e = x.index('</w:tbl>', s) + 8
    return s, e


def add_rows(caption, rows):
    """표의 마지막 행을 본떠 행을 더한다."""
    global x
    s, e = table_after(caption); t = x[s:e]
    last = re.findall(r'<w:tr\b.*?</w:tr>', t, re.S)[-1]
    new = ''
    for vals in rows:
        r = last; cells = re.findall(r'<w:tc>.*?</w:tc>', r, re.S)
        assert len(cells) == len(vals)
        for c, v in zip(cells, vals):
            pp = P_RE.search(c).group(0)
            r = r.replace(c, c.replace(pp, rebuild(pp, v)), 1)
        new += r
    t = t.replace('</w:tbl>', new + '</w:tbl>')
    x = x[:s] + t + x[e:]


def new_table(like_caption, widths, rows, header_bold=True):
    """like_caption 표의 서식(tblPr·셀 문단)으로 새 표 XML을 만든다."""
    s, e = table_after(like_caption); t = x[s:e]
    tblpr = re.search(r'<w:tblPr>.*?</w:tblPr>', t, re.S).group(0)
    trs = re.findall(r'<w:tr\b.*?</w:tr>', t, re.S)
    hdr_p = P_RE.search(trs[0]).group(0); body_p = P_RE.search(trs[1]).group(0)
    hdr_trpr = re.search(r'<w:trPr>.*?</w:trPr>', trs[0], re.S).group(0)
    body_trpr = re.search(r'<w:trPr>.*?</w:trPr>', trs[1], re.S).group(0)
    out = '<w:tbl>' + tblpr + '<w:tblGrid>' + ''.join(f'<w:gridCol w:w="{w}"/>' for w in widths) + '</w:tblGrid>'
    for i, vals in enumerate(rows):
        pp, trpr = (hdr_p, hdr_trpr) if i == 0 else (body_p, body_trpr)
        out += '<w:tr>' + trpr
        for j, (w, v) in enumerate(zip(widths, vals)):
            par = rebuild(pp, v)
            par = re.sub(r'\s?w14:paraId="[^"]+"', '', par); par = re.sub(r'\s?w14:textId="[^"]+"', '', par)
            if j > 0:
                par = par.replace('<w:jc w:val="left"/>', '<w:jc w:val="center"/>')
            if i == len(rows) - 1:   # 마지막(최종) 행 굵게
                par = par.replace('<w:color w:val="auto"/><w:sz', '<w:b/><w:color w:val="auto"/><w:sz')
            out += f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>{par}</w:tc>'
        out += '</w:tr>'
    return out + '</w:tbl>'


def clone_par(sub, new):
    p = find_par(sub).group(0)
    p = re.sub(r'\s?w14:paraId="[^"]+"', '', rebuild(p, new)); return re.sub(r'\s?w14:textId="[^"]+"', '', p)


# ---------- 1.1 데이터 ----------
set_par('최종 모델의 데이터셋은 총 299개', '최종 모델의 데이터셋은 총 329개 시나리오(학습 241, 검증 52, 테스트 36)로, CNS 시뮬레이터에서 생성한 기록 및 정상 구간을 추출한 시나리오로 구성하였다. 고장 시나리오는 주입 후 300초 또는 원자로 트립 시점까지 1초 간격으로 기록하였다. 정상 시나리오는 장시간 운전 기록도 활용하였다. 이와 별도로 모델 선택용 어려운 검증 40개와 최종 확인용 봉인 테스트 8개를 생성하였다(1.3절).')
add_rows('표 1. 데이터 생성 방법', [['장시간 운전 후의 상태', '장시간 운전한 뒤(ic1 약 560~1380초, startA 약 330~1200초)에 약한 고장을 주입하고, ic1 장시간 정상 구간을 함께 학습(v7)']])
set_par('고장은 60~180초 구간에서', '고장은 주로 60~180초 구간에서 고장 강도와 주입 시점을 다양하게 설정하여 주입하였다. 특히 낮은 강도의 고장은 구분하기 어렵다고 판단하여 주입 조건을 보다 세분화하였다. v7에서는 기존 모델이 놓치거나 오경보한 조건(장시간 운전 후의 약한 고장, 온도 변화가 작은 LTDN)을 겨냥하여 29개를 추가하였다.')
s_, e_ = table_after('표 2. 고장 유형별 주입 강도'); t_ = x[s_:e_]
row = [r for r in re.findall(r'<w:tr\b.*?</w:tr>', t_, re.S) if 'LTDN[LK] (%)' in text(r)][0]
assert row.count('8, 10, 15') == 1
x = x[:s_] + t_.replace(row, row.replace('8, 10, 15', '8, 10, 11, 13, 15, 18')) + x[e_:]

# ---------- 1.3 분할 ----------
set_par('시나리오 단위로 학습 211개', '시나리오 단위로 학습 241개(기본 153개, v7 30개, ic1 고장 57개, ic1 정상 1개), 검증 52개, 테스트 36개를 구성하였다. v7 30개는 장시간 운전 후 주입한 고장 29개와 ic1 장시간 정상 구간(900~1790초) 1개이다. 동일 고장 조건의 startA/ic1 쌍은 동일한 분할에 배정하였다. 검증은 기본 30개와 ic1 고장 22개로 구성하며, 기본 30개 중 v2의 23개를 조기 종료에 사용하였다. 별도 ic1 정상 1개는 학습에도 포함되어 독립 테스트 점수에서 제외하였다.')
after_par('시나리오 단위로 학습 241개', clone_par('시나리오 단위로 학습 241개', '기존 검증은 대부분의 고장을 15점 가까이 맞혀 모델 간 차이를 가리기 어려웠다. 그래서 어려운 검증 40개(v6 28개, v7 12개: 늦게 주입한 약한 고장 37개, 정상 3개)를 모델 선택에 추가로 사용하였다. 봉인 테스트 8개(v7, 고장 7개·정상 1개)는 학습과 모델 선택에 사용하지 않고, 마지막에 최종 후보 두 모델을 한 번씩만 평가하였다.'))

# ---------- 1.4 모델 ----------
set_par('모델당 파라미터 수는 11,026개', '1D-CNN은 짧은 시계열의 국소 변화 패턴을 추출하기에 적합하다. 모델당 파라미터 수는 11,026개이며, NumPy 진단기의 step() 평균 실행 시간은 0.19 ms였다(실험 기록 기준). 5초, 10초, 20초 입력 윈도우를 비교하여 10초를 선정하였다.')
set_par('노이즈가 없는 v2 검증 시나리오 23개의 손실이', '노이즈가 없는 v2 검증 시나리오 23개의 손실이 15 epoch 동안 개선되지 않으면 조기 종료하였다. 세 모델은 각각 119·58·70 epoch에서 종료되었고, 최저 검증 손실에 해당하는 104·43·55 epoch의 가중치를 복원하였다.')

# ---------- 1.5 확정 규칙 ----------
set_par('≥ 0.99로 3초', '≥ 0.99로 2초')
set_par('강도가 높은 POSRV 고장에서는', '강도가 높은 POSRV 고장에서는 기본 확정 시간인 12초 이전에 원자로 트립이 발생하여 미탐지가 발생할 수 있다. 이를 줄이기 위해 높은 확률 임계값(0.99)과 짧은 지속 시간(2초)을 적용하였다. 3초에서는 주입 약 3초 뒤 트립하는 강한 POSRV를 놓쳤다.')
set_par('최종 G2 모델에서 기본 확정 시간', '최종 모델에서 기본 확정 시간 15초와 12초의 검증 점수는 각각 376.4점과 380.4점이었다(기본 검증 30개, 노이즈 0·1·2% 평균). 10초는 382.9점이었으나, 앞선 E8 모델의 추가 노이즈 실험에서 정상 오경보가 증가한 경험을 고려하여 12초를 유지하였다. 12초 역시 높은 노이즈에서 오경보 위험이 남는다.')
set_par('POSRV가 아닌 구간에서 확률 0.99 이상이 3초', 'POSRV가 아닌 구간(학습 723개, 검증 90개, 테스트 111개 시퀀스 등)에서 POSRV 확률 0.99 이상이 2초 연속 유지된 사례는 없었다. 노이즈 판별에는 초기 60초의 변수별 2차 차분 MAD(중앙절대편차)를 사용하였다. 이를 1.4826/√6 및 변수 크기로 보정하고, 깨끗한 학습·검증 데이터의 최대치에 3배 여유(최소 0.0005)를 둔 임계값을 모든 변수가 만족하면 무노이즈로 판정하였다. 학습 241개, 기본 검증 30개, 테스트 36개에서 0%와 1·2% 조건을 모두 구분하였다. 초기 60초에도 기본 및 POSRV 규칙은 작동한다.')
set_par('그림 3. 시간에 따른 라벨별 확률', '그림 3. 시간에 따른 라벨별 확률 (v2 test 10개, 노이즈 0%). 검은 점선 = 주입, 빨간 선 = 확정. 시작 직후 LTDN 확률이 약 0.33까지 오르지만 0.9 미만이라 확정되지 않는다')

# ---------- 1.6 성능 ----------
s, e = table_after('표 5. 테스트 데이터의 노이즈 수준별 진단 성능')
t = x[s:e]
for old, new in [('434.0 / 450', '438.9 / 450'), ('9.2초', '4.4초'), ('415.1 / 450', '418.1 / 450'), ('17.8초', '12.8초'),
                 ('407.9 / 450', '414.5 / 450'), ('22.2초', '14.2초'), ('1257 / 1350', '1271 / 1350'), ('16.4초', '10.5초')]:
    assert t.count(old) == 1, old; t = t.replace(old, new)
x = x[:s] + t + x[e:]
set_par('그림 4. 윈도우 단위 confusion matrix', '그림 4. 윈도우 단위 confusion matrix (test, 노이즈 0%, 정확도 99.9%)')
set_par('노이즈 0%에서 전체 14,654개 윈도우 중', '노이즈 0%에서 전체 14,654개 윈도우 중 14개가 오분류되었으며, 모두 고장 직후 윈도우를 NORMAL로 분류한 사례였다(LTDN 4개, LTHX 4개, TCS 6개). G2 모델에서 오분류가 많았던 AXBD(187개)와 TCS(132개)의 Recall은 각각 89.0%·92.6%에서 100%·99.7%로 높아졌다. (윈도우 정확도와 시나리오 단위 확정 성능은 서로 다른 지표이다.)')

# ---------- 2. 개선 과정 ----------
set_par('데이터, 입력 변수, 진단 확정 규칙 및 증강 방법을 단계적으로', '데이터, 입력 변수, 진단 확정 규칙 및 증강 방법을 단계적으로 변경하였다. 기본 검증 30개(만점 405점)와 ic1 검증 22개(330점)의 합을 모델 선정 지표로 사용하였고(후반 실험), v7 단계에서는 어려운 검증 고장 37개(555점)를 함께 사용하였다. 노이즈 0·1·2% 평균 점수와 정상 오경보를 함께 고려하였으며, 테스트 점수는 별도로 기록하였다.')
add_rows('표 6. 모델 개선 단계별 검증 점수', [['데이터 추가 (v7)', '장시간 운전 후 주입한 약한 고장 29개와 ic1 장시간 정상 구간 학습', '380.0'],
                                      ['확정 규칙 변경', 'POSRV 0.99 × 2초', '380.4']])
set_par('표 6은 개발 단계별 기본 검증 점수이며', '표 6은 개발 단계별 기본 검증 점수이며, 확정 규칙과 실행 환경이 달라진 단계의 차이를 단일 변경 효과로 해석하기는 어렵다. 최종 모델의 기본 검증은 380.4/405점, ic1 검증은 305.3/330점으로 합계 685.7/735점이었다(G2 682.5점). 어려운 검증 고장 37개에서는 G2 354.1점에서 v7 데이터 추가 후 458.1점, POSRV 2초 적용 후 483.3/555점이 되었고, 미탐지는 15건에서 2건, 정상 오경보는 3건에서 0건으로 줄었다. 시드 3·4·5로 다시 학습한 앙상블에서도 같은 경향이었다(339.4점 → 469.0점, POSRV 3초 기준). 학습률 스케줄, dropout, 파생 변수 추가 등은 점수 하락 또는 오경보 증가로 기각하였다.')

# 표 7 + 그림 5
rows = {(r['모델'], r['묶음']): r for r in csv.DictReader(open(SUMMARY, encoding='utf-8-sig'))}
STAGES = [('baseline_v2', '기준'), ('C2_v5_dchg', '데이터 및 변수 추가'), ('D_rule', 'POSRV 0.99 × 3초'), ('D_gate', '노이즈 없음 0.9 × 3초'),
          ('E5_gain', '배율 증강'), ('E8_ic1_normal', 'snapshot1 데이터 학습'), ('E8_N12', '12초'), ('G2_vars_add', '변수 4개 추가 (G2)'),
          ('E15_v7', 'v7 데이터 추가'), ('E15_v7_P2', 'POSRV 0.99 × 2초 (최종)')]
SETS = [('원래 test', '원래 test (150)'), ('late', 'late (150)'), ('ic1 test', 'ic1 test (150)'), ('v6', 'v6 (375)'), ('v7 T', 'v7 T (105)')]


def cell(e, st):
    r = rows[(e, st)]; sc = float(r['점수']); mi = int(r['미탐지']); fa = int(r['정상 오경보'])
    v = f'{sc:.1f}'.replace('-', '−')
    return v + (f' ({mi}/{fa})' if mi or fa else '')


tbl7 = new_table('표 6. 모델 개선 단계별 검증 점수', [2314, 1374, 1374, 1374, 1374, 1374],
                 [['단계'] + [n for _, n in SETS]] + [[name] + [cell(e, st) for st, _ in SETS] for e, name in STAGES])
cap7 = clone_par('표 6. 모델 개선 단계별 검증 점수', '표 7. 개선 단계별 모델의 평가 데이터 점수 (노이즈 0·1·2% 평균, 괄호는 미탐지/오경보 건수, 3조건 합)')
intro7 = clone_par('표 6은 개발 단계별 기본 검증 점수이며', '개선 효과를 확인하기 위해 표 6의 각 단계 모델을 같은 평가 데이터와 같은 노이즈 사본으로 다시 평가하였다(표 7, 그림 5). 각 모델은 해당 단계의 확정 규칙을 그대로 사용하였다. 원래 test는 v2 고장 10개, late는 기록이 늦게 시작한 16개(고장 10, 정상 6), ic1 test는 ic1 고장 10개와 ic1 정상 1개, v6는 어려운 검증 중 v6 28개(고장 25, 정상 3), v7 T는 봉인 테스트 8개(고장 7, 정상 1)이다. 오경보에는 정상 시나리오와 고장 주입 전의 오경보를 모두 포함하였다.')
r = lambda e, st, k='점수': float(rows[(e, st)][k])
dl = lambda e: float(rows[(e, '합계(원래 test+late+ic1)')]['평균 지연(초)'])
after7 = clone_par('표 6은 개발 단계별 기본 검증 점수이며', f'원래 test는 데이터 및 변수 추가 단계부터 136점 이상으로 이후 개선이 거의 드러나지 않는다. 개선은 늦게 시작한 기록(late {str(round(r("baseline_v2","late"),1)).replace("-","−")}점 → {r("E15_v7_P2","late"):.1f}점), ic1 초기 상태(ic1 test {r("baseline_v2","ic1 test"):.1f}점 → {r("E15_v7_P2","ic1 test"):.1f}점), 장시간 운전 후의 고장(v6 {r("baseline_v2","v6"):.1f}점 → {r("E15_v7_P2","v6"):.1f}점)에서 나타났다. 원래 test·late·ic1 test의 평균 확정 지연은 {dl("baseline_v2"):.1f}초에서 {dl("E15_v7_P2"):.1f}초로 줄었다. G2는 v7 T에서 ic1 장시간 정상 상태를 TCS로 오경보하고 늦게 주입한 약한 고장을 놓쳤으나(미탐지 9건, 오경보 3건), v7 데이터를 학습한 모델은 미탐지 2건, 오경보 0건이었다. 단, v6는 v7 설계에 사용하였고 v7 T는 v7과 같은 약점을 겨냥한 데이터이므로 이 두 묶음에서는 v7 모델이 유리하다. 봉인 테스트는 최종 후보 두 모델(v7 모델과 G2, 모두 POSRV 2초)을 한 번씩만 평가하여 최종 모델을 결정하였으며(79.1점 대 44.2점), 다른 단계 모델의 v7 T 점수는 결정 후 기록용으로 계산하였다.')

# 그림 5: 그림 4 문단을 본떠 새 그림
fig4 = [m for m in P_RE.finditer(x) if 'r:embed="rId11"' in m.group(0)]
assert len(fig4) == 1
fp = fig4[0].group(0)
w, h = struct.unpack('>II', open(FIG5, 'rb').read()[16:24])
cx = 5831840; cy = int(cx * h / w)
fp5 = re.sub(r'<wp:extent cx="\d+" cy="\d+"/>', f'<wp:extent cx="{cx}" cy="{cy}"/>', fp)
fp5 = re.sub(r'<a:ext cx="\d+" cy="\d+"/>', f'<a:ext cx="{cx}" cy="{cy}"/>', fp5)
fp5 = fp5.replace('r:embed="rId11"', 'r:embed="rId90"')
fp5 = re.sub(r'(<wp:docPr id=")\d+(" name=")[^"]*', r'\g<1>90\g<2>그림 5', fp5)
fp5 = re.sub(r'(<pic:cNvPr id=")\d+(" name=")[^"]*', r'\g<1>90\g<2>stage_scores.png', fp5)
fp5 = re.sub(r'\s?w14:paraId="[^"]+"', '', fp5); fp5 = re.sub(r'\s?w14:textId="[^"]+"', '', fp5)
cap5 = clone_par('그림 4. 윈도우 단위 confusion matrix', '그림 5. 개선 단계별 모델의 평가 데이터 점수 (만점 대비 %, 노이즈 0·1·2% 평균)')
after_par('표 6은 개발 단계별 기본 검증 점수이며', intro7 + cap7 + tbl7 + after7 + fp5 + cap5)

rels = REP / 'word' / '_rels' / 'document.xml.rels'
rx = rels.read_text(encoding='utf-8')
rx = rx.replace('</Relationships>', '<Relationship Id="rId90" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image5.png"/></Relationships>')
rels.write_text(rx, encoding='utf-8')
shutil.copy(FIG5, REP / 'word' / 'media' / 'image5.png')

# ---------- 3. 장단점 ----------
set_par('기존 테스트 36개(고장 30개, 정상 6개)에 노이즈 3조건을', '기존 테스트 36개(고장 30개, 정상 6개)에 노이즈 3조건을 적용한 결과, 고장 90건 모두 정진단하였으며 미탐지·오진·오경보는 0건이었다. POSRV 평균 확정 지연은 2.1초였다. 장시간 운전 후의 정상 상태와 늦게 주입한 약한 고장에서도 어려운 검증 고장 37개 483.3/555점, 봉인 테스트 고장 7개 79.1/105점을 기록하였으며, 두 데이터 모두 정상 오경보는 0건이었다.')
set_par('노이즈가 증가하면 평균 진단 지연이', '노이즈가 증가하면 평균 진단 지연이 4.4초에서 12.8~14.2초로 증가하였다. AXBD의 평균 확정 지연은 16.0초(최대 32초)로 G2(40.8초, 최대 188초)보다 줄었으나 여전히 가장 길었다. 늦게 시작한 기록의 평균 지연은 11.1초로 G2(29.0초)보다 줄어 기본 테스트(8.7초)와 비슷해졌다.')
set_par('추가로 생성한 어려운 검증 데이터에서는', '남은 약점은 장시간 운전 후 주입한 강도 2%의 AXBD로, 봉인 테스트에서 노이즈 0·1%일 때 확정하지 못했다. 또한 공식 정상 샘플에 3% 곱셈 노이즈를 준 사본에서는 충전 유량이 가장 낮은 구간(약 230~315초)에서 AXBD 오경보가 드물게 발생하였다(사본 200개 중 1개, 시드 3·4·5 앙상블은 6개). 이 구간의 순 충전 유량(WNETCH) 노이즈가 약한 AXBD의 변화량과 비슷한 크기이기 때문이다. 따라서 높은 노이즈 조건과 저강도 AXBD에 대한 데이터 확충과 검증이 필요하다.')

DOC.write_text(x, encoding='utf-8')
print('ok', len(x))
