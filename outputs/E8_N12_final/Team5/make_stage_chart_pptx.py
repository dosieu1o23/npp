"""PowerPoint에서 편집 가능한 기본(네이티브) 꺾은선 차트 슬라이드 생성.

출력: stage_scores_chart.pptx
- 차트 데이터는 PowerPoint에서 [차트 디자인 > 데이터 편집]으로 수정 가능
- 학습 데이터 추가 단계의 회색 음영은 차트 뒤 사각형 (차트 크기를 바꾸면 위치를 같이 옮겨야 함)
"""
import copy
from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_MARKER_STYLE, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

FONT = "Malgun Gothic"
INK, INK2, GRID = RGBColor(0x19, 0x19, 0x19), RGBColor(0x66, 0x66, 0x66), RGBColor(0xE6, 0xE6, 0xE6)

stages = [  # (모델명, 변경 내용, 학습 데이터 추가 여부)
    ("baseline", "v2 데이터", True),
    ("A2", "+v3·v4 데이터", True),
    ("C2", "+v5 데이터\n입력 변수 +2", True),
    ("D_rule", "POSRV\n조기 확정 규칙", False),
    ("D_gate", "무잡음 구간\n조기 확정", False),
    ("E5", "스케일 증강", False),
    ("E8", "+ic1 데이터\n확정 시간 12 s", True),
    ("G2", "입력 변수 +4", False),
    ("E15", "+v7 데이터", True),
    ("E15_P2", "POSRV\n확정 시간 2 s", False),
]
series = [  # (이름, 점수, 만점, 색, 마커)
    ("v7 봉인 시험셋", [-19.8, -23.7, 0.7, 0.7, 1.1, 6.0, 40.4, 19.4, 79.1, 79.1], 105, "257DE0", XL_MARKER_STYLE.CIRCLE),
    ("v6 시험셋", [163.5, 147.9, 232.0, 259.7, 265.4, 267.9, 294.0, 294.2, 314.9, 340.0], 375, "F47230", XL_MARKER_STYLE.SQUARE),
    ("ic1 시험셋", [62.1, -50.0, 133.1, 135.1, 137.7, 139.0, 139.9, 140.6, 140.2, 140.3], 150, "00B894", XL_MARKER_STYLE.TRIANGLE),
    ("late 시험셋", [-13.5, -7.0, 104.9, 106.9, 116.8, 129.9, 133.3, 135.6, 140.6, 140.7], 150, "F2A600", XL_MARKER_STYLE.DIAMOND),
    ("기존 시험셋", [130.3, 130.8, 136.0, 138.0, 140.6, 141.1, 142.6, 142.7, 142.6, 142.8], 150, "EE7FAC", XL_MARKER_STYLE.X),
]

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
slide = prs.slides.add_slide(prs.slide_layouts[6])  # 빈 슬라이드

# 차트 위치와 차트 안 그림 영역(비율) — 음영 위치 계산에 같이 씀
CX, CY, CW, CH = Inches(0.5), Inches(0.35), Inches(12.33), Inches(6.35)
PX, PY, PW, PH = 0.07, 0.10, 0.91, 0.66  # 그림 영역 (차트 대비 비율)

# 1) 학습 데이터 추가 단계 음영 (차트 뒤)
n = len(stages)
col_w = CW * PW / n
for i, (_, _, is_data) in enumerate(stages):
    if is_data and i > 0:
        left = CX + CW * PX + col_w * i + col_w * 0.06
        r = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(int(left)), Emu(int(CY + CH * PY)),
                                   Emu(int(col_w * 0.88)), Emu(int(CH * PH)))
        r.fill.solid()
        r.fill.fore_color.rgb = RGBColor(0xF1, 0xF1, 0xF1)
        r.line.fill.background()
        r.shadow.inherit = False
        r.name = f"음영_{stages[i][0]}"

# 2) 네이티브 꺾은선 차트
cd = CategoryChartData(number_format="0.0")
cd.categories = [f"{m}\n{c}" for m, c, _ in stages]
for name, vals, full, *_ in series:
    cd.add_series(f"{name} (만점 {full})", [round(v / full * 100, 1) for v in vals])

gf = slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, CX, CY, CW, CH, cd)
gf.name = "단계별 점수 차트"
chart = gf.chart
chart.font.name = FONT
chart.font.size = Pt(11)
chart.font.color.rgb = INK

chart.has_legend = True
chart.legend.position = XL_LEGEND_POSITION.TOP
chart.legend.include_in_layout = False
chart.legend.font.size = Pt(11)

va = chart.value_axis
va.minimum_scale, va.maximum_scale, va.major_unit = -40, 100, 20
va.has_major_gridlines = True
va.major_gridlines.format.line.color.rgb = GRID
va.major_gridlines.format.line.width = Pt(0.75)
va.format.line.fill.background()
va.tick_labels.font.size = Pt(10)
va.tick_labels.font.color.rgb = INK2
va.tick_labels.number_format = "0"
va.tick_labels.number_format_is_linked = False
va.has_title = True
va.axis_title.text_frame.text = "만점 대비 점수 (%)"
tp = va.axis_title.text_frame.paragraphs[0]
tp.runs[0].font.size = Pt(11)
tp.runs[0].font.bold = False
tp.runs[0].font.name = FONT

ca = chart.category_axis
ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW  # 음수 구간이 있어도 라벨은 맨 아래
ca.format.line.color.rgb = RGBColor(0x9E, 0x9E, 0x9E)
ca.tick_labels.font.size = Pt(10)
ca.tick_labels.font.color.rgb = INK
ca.has_major_gridlines = False

for s, (name, _, _, hexcol, mk) in zip(chart.plots[0].series, series):
    col = RGBColor.from_string(hexcol)
    hot = name.startswith("v7")
    s.smooth = False
    s.format.line.color.rgb = col
    s.format.line.width = Pt(3.0 if hot else 2.0)
    s.marker.style = mk
    s.marker.size = 8 if hot else 7
    if mk == XL_MARKER_STYLE.X:
        s.marker.size = 7
        s.marker.format.fill.background()
        s.marker.format.line.color.rgb = col
        s.marker.format.line.width = Pt(1.5)
    else:
        s.marker.format.fill.solid()
        s.marker.format.fill.fore_color.rgb = col
        s.marker.format.line.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

# 그림 영역 수동 배치 (음영과 맞추기 위함)
plot_area = chart._chartSpace.find(qn("c:chart")).find(qn("c:plotArea"))
old = plot_area.find(qn("c:layout"))
if old is not None:
    plot_area.remove(old)
layout = etree.SubElement(plot_area, qn("c:layout"))
plot_area.remove(layout)
plot_area.insert(0, layout)
ml = etree.SubElement(layout, qn("c:manualLayout"))
for tag, val in (("layoutTarget", "inner"), ("xMode", "edge"), ("yMode", "edge"),
                 ("x", PX), ("y", PY), ("w", PW), ("h", PH)):
    etree.SubElement(ml, qn(f"c:{tag}")).set("val", str(val))

# 차트 배경 투명 (뒤 음영이 보이도록)
cs = chart._chartSpace
for parent in (cs, plot_area):
    sp = parent.find(qn("c:spPr"))
    if sp is None:
        sp = etree.SubElement(parent, qn("c:spPr"))
        if parent is cs:  # chartSpace에서 spPr은 txPr 앞
            txpr = cs.find(qn("c:txPr"))
            if txpr is not None:
                cs.remove(sp)
                txpr.addprevious(sp)
    for ch in list(sp):
        sp.remove(ch)
    etree.SubElement(sp, qn("a:noFill"))
    ln = etree.SubElement(sp, qn("a:ln"))
    etree.SubElement(ln, qn("a:noFill"))

# 3) 아래 주석
tb = slide.shapes.add_textbox(Inches(0.5), Inches(6.45), Inches(12.33), Inches(0.4))
tb.name = "주석"
tf = tb.text_frame
tf.text = ("세로축: 각 시험셋 만점 대비 점수(%), 곱셈 잡음 0·1·2 % 평균, 고장 run 기준.  "
           "회색 음영: 학습 데이터 추가 단계.")
p = tf.paragraphs[0]
p.alignment = PP_ALIGN.CENTER
p.runs[0].font.size = Pt(11)
p.runs[0].font.color.rgb = INK2
p.runs[0].font.name = FONT

prs.save("stage_scores_chart.pptx")
print("saved")
