#!/usr/bin/env python3
"""v2 검증 실행 결과를 서버에서 한 번에 확인한다 (읽기 전용: CNS·raw_v2를 건드리지 않음).

사용 (aop_data 폴더에서):
    python3 scripts/check_v2.py            # raw_v2/에 있는 시나리오 전부
    python3 scripts/check_v2.py --limit 6  # 계획 순서 앞 6개만
결과: 화면 출력 + logs/check_v2_report.md. 마지막 줄 "판정: OK / 확인 필요".

확인 항목
 1. QC: 행 수, bad_rows=0, gaps=0, dup=0, 길이(max_s 또는 트립+15)
 2. NORMAL_r01 vs 공식 sample_NORMAL(5~55행 평균, 아래 REF에 내장):
    |차이|>0.01 이고 >1%·max(|a|,|b|) 인 변수 수. 기대 15개 안팎(진동 변수뿐), 30개 넘으면 확인 필요
 3. 주입: inject_obs_s 가 계획 inject_s 근처(SET: ±2초, MALF: 증상이 늦을 수 있어 이후면 OK)
 4. 수동 전환: POSRV는 KSWO115, TCS는 KLDM·KLAMPO250이 preop_s(주입 5초 전) ±3초에 0→1
    (KSWO228은 기록 목록에 없어서 결과 변수로 확인)
 5. 시작 상태: 모든 시나리오의 첫 행 KSWO115=KLDM=KPORVM=BPORV=0, BHTV≈0.87
"""
import argparse, csv, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AOP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import paramlog_rows as P  # noqa: E402

REF = json.loads(r'''{"KCNTOMS":155.0,"KRXTRIP":0.0,"KTBTRIP":0.0,"KMALFU":0.0,"KTIMSC":1.0,"TDELTA":0.2,"KPORVM":0.0,"KLJ13":0.0,"KSWO115":0.0,"KLDM":0.0,"KLJ38":0.0,"BPORV":0.0,"BHTV":0.87,"ZINST1":99.880784,"ZINST2":-3.35,"ZINST3":0.0,"ZINST4":-0.4,"ZINST5":0.0,"ZINST6":308.131765,"ZINST7":307.968235,"ZINST8":737.248039,"ZINST9":0.0,"ZINST10":99.43,"ZINST11":2621.910196,"ZINST12":1.09,"ZINST13":1.130588,"ZINST14":-1.0,"ZINST15":0.161961,"ZINST17":0.0,"ZINST18":100.0,"ZINST19":27.0,"ZINST20":0.0,"ZINST21":7.8,"ZINST22":2.08,"ZINST23":1.0,"ZINST24":1.0,"ZINST25":34.61,"ZINST26":0.25,"ZINST27":20.0,"ZINST28":0.0,"ZINST29":0.0,"ZINST30":84.591176,"ZINST31":1.837647,"ZINST32":1.82,"ZINST33":0.0,"ZINST34":0.68,"ZINST35":0.55,"ZINST36":29.573922,"ZINST37":8.92,"ZINST38":20.498824,"ZINST39":15.978824,"ZINST40":0.547255,"ZINST41":54.615098,"ZINST42":44.9,"ZINST43":270.561765,"ZINST44":151.658824,"ZINST45":0.97,"ZINST46":325.600784,"ZINST47":40.01,"ZINST48":0.29,"ZINST49":290.886471,"ZINST50":290.887451,"ZINST51":289.227255,"ZINST52":325.600392,"ZINST53":325.610392,"ZINST54":325.600196,"ZINST55":0.0,"ZINST56":1.053922,"ZINST57":55.235294,"ZINST58":159.15098,"ZINST59":308.243922,"ZINST60":308.248824,"ZINST61":307.412941,"ZINST62":342.952157,"ZINST63":56.288431,"ZINST64":38.260196,"ZINST65":159.15098,"ZINST66":8.448039,"ZINST67":1.01,"ZINST68":1.010392,"ZINST69":1.06,"ZINST70":89.171765,"ZINST71":89.168431,"ZINST72":89.286863,"ZINST73":64.322745,"ZINST74":64.318824,"ZINST75":64.313529,"ZINST76":50.004706,"ZINST77":50.000392,"ZINST78":50.128235,"ZINST79":100.45098,"ZINST80":100.456667,"ZINST81":98.783333,"ZINST82":1643.988039,"ZINST83":1644.635098,"ZINST84":1628.744902,"ZINST85":456.945882,"ZINST86":456.847059,"ZINST87":450.967843,"ZINST88":29.0,"ZINST89":0.0,"ZINST90":48.0,"ZINST91":0.52,"ZINST92":0.68,"ZINST93":0.438039,"ZINST94":0.72,"ZINST95":0.517647,"ZINST96":0.68,"ZINST97":41.0,"ZINST98":78.37,"ZINST99":63.855882,"ZINST100":151.629412,"ZINST101":85.112157,"ZINST102":0.0,"ZINST103":83.457255,"ZINST104":0.57,"ZINST105":154.885882,"ZINST106":1.0,"ZINST107":721.088627,"ZINST108":39.532157,"ZINST109":32.102353,"ZINST110":1.0,"ZINST111":9.35,"ZINST112":79.87549,"ZINST113":0.0,"ZINST114":0.97,"ZINST115":20.0,"ZINST116":0.0,"ZINST117":60.0,"ZINST118":120.0,"ZINST119":22.0,"ZINST120":120.0,"ZINST121":3.298824,"ZINST122":0.0,"KSRNC":0.0,"KCRMOD":1.0,"KBNKSEL":4.0,"KRODSEL":4.0,"KZBANK1":228.0,"KZBANK2":228.0,"KZBANK3":228.0,"KZBANK4":220.039216,"KZBANK5":228.0,"KZBANK6":228.0,"KZBANK7":228.0,"KZBANK8":228.0,"KMOVBNK":4.0,"KRDSELM":0.0,"CBORON":0.0,"UCOOL":291.249608,"VOID":0.0,"QTHNOR":0.67,"CIOD":0.8,"CRETIV":0.0,"CXENON":0.81,"DECH":0.99,"DENEUO":119332.552941,"DNEUTR":0.0,"DECH1":0.33,"QPRONOR":0.68549,"QPROREL":1.0,"QPROLD":1.0,"SIGMAA":0.02,"FPULSRM":1.0,"FSRMDPM":0.0,"XPIRM":-3.35,"XPSRM":0.0,"CIODMPC":99.43,"CXEMPCM":2621.910196,"CXENOR":1.02,"UFUELM":737.248039,"ZBANK":228.0,"CAUTRDC":-0.156863,"CVRDC":1.986275,"TCIRCD":17.588235,"TRDSEL":0.0,"UAVLEGS":308.131765,"TRBUNC":195090.484314,"CAXOFF":-0.4,"ZREAC":6.46,"CSURDPM":130.29,"DNBMRG":1.353333,"KOILP1":0.0,"KOILP2":0.0,"KOILP3":0.0,"KRCP1":1.0,"KRCP2":1.0,"KRCP3":1.0,"KCHV108":0.0,"KOILTM":24.0,"KOHV108":0.0,"UAVLEGM":307.968039,"BV101":0.0,"BV201":0.0,"BV301":0.0,"BV102":0.0,"BV202":0.0,"BV302":0.0,"BFWBYP":0.517647,"BFWMAI":0.85,"BFWBYI":0.52,"ZSGLER":0.0,"ZSGLEI":0.0,"ZSGLS":0.0,"ZSGNOR1":0.5,"ZSGNOR2":0.5,"ZSGNOR3":0.5,"BHV39":1.0,"WHV311A":25.0,"WHV311B":24.0,"PSG1":6302676.45098,"PSG2":6303253.431373,"PSG3":6303492.176471,"UCOLEG1":289.226667,"UCOLEG2":290.887647,"UCOLEG3":290.886275,"UHOLEG1":325.600392,"UHOLEG2":325.610784,"UHOLEG3":325.600392,"PACCTK":4400000.0,"UAVLEG1":307.412745,"UAVLEG2":308.248627,"UAVLEG3":308.243725,"UDHOCO1":36.375098,"UDHOCO2":34.722745,"UDHOCO3":34.715098,"UUPPPL":325.600392,"WSGRCP1":4543.847647,"WSGRCP2":4620.82098,"WSGRCP3":4620.550784,"ZSGW1":12.839804,"ZSGW2":12.821569,"ZSGW3":12.821569,"USUBMA":17.885686,"WSPRCS1":1.130196,"WSPRCS2":1.180392,"CBACCT":0.0,"UCOLEGM":290.333529,"UHOLEGM":325.604314,"WSURGE":-2.352353,"ZSGN1":1.628627,"ZSGN2":1.624118,"ZSGN3":1.624706,"WSTMFWE":-4.238039,"ZSGIN1":39.0,"ZSGIN2":40.0,"ZSGIN3":42.0,"ZSGIW":41.0,"WACCA":0.0,"WACCB":0.0,"PSGWM":6302675.509804,"PTINWM":6257987.686275,"WMLOCA":0.0,"KPHON":0.0,"KBHON":0.0,"KPRZSPM":0.0,"KPBHM":0.0,"KPRTDB":0.0,"PPRZW":15596350.784314,"BHV6":1.0,"BPRZSP":0.073333,"BPSV10":0.0,"PPRZCI":0.0,"PPRZCO":196735.54902,"QPRZP":0.0,"QPRZB":0.0,"QPRZH":0.0,"QPRZ":0.0,"WSPRAY":2.346863,"ZPRZNO":0.56,"PPRZN":15596735.294118,"PPRT":126869.6,"PPRZ":15596350.784314,"UPRZ":342.95098,"UPRT":40.01,"ZPRZ":5.63,"PPRZLP":196735.54902,"WPORV":0.0,"HPRT":0.0,"WPRT":0.0,"ZPRZUN":3.83,"UPRTL":40.01,"QPRT":0.0,"EPRTL":22230.94,"ZPRTL":1.2,"HPORV":0.0,"WPRZSV":0.0,"HPRZSV":0.0,"EPRTBL":20.0,"VPRTG":14.71,"WPRTBL":22.0,"BPORVA":0.0,"BPORVB":0.0,"BPORVC":0.0,"KRHRP":0.0,"KCHRGP1":1.0,"KCHRGP2":0.0,"KCHRGP3":0.0,"KLDBPM":0.0,"KCFCVM":0.0,"KFV610":0.0,"KFV611":0.0,"KFV612":0.0,"KFV613":0.0,"KHV43":0.0,"KMUST":0.0,"KMUMS":3.0,"KPSEL":3.0,"KV243":0.0,"KOLV459":0.0,"KDTV143":1.0,"KHLV614":1.0,"KOLV616":0.0,"KCHV1":0.0,"KCHV30":0.0,"KCLV459":0.0,"KBTV143":0.0,"KVLV614":0.0,"KCLV616":0.0,"KOHV102":0.0,"KOHV201":0.0,"KCHV102":0.0,"KCHV201":1.0,"KOLV615":0.0,"KOHV22":0.0,"KCLV615":0.0,"KCHV22":0.0,"KOHV1":0.0,"KOHV105":0.0,"KMAUTO":0.0,"KAHV102":0.0,"KBHV102":0.0,"KAHV201":0.0,"KBHV201":1.0,"KTLV459":0.0,"KTHV1":0.0,"KAHV1":0.0,"KBHV1":0.0,"KALV459":0.0,"KBLV459":0.0,"KALV615":0.0,"KBLV615":0.0,"KALV616":0.0,"KBLV616":0.0,"CBINTR":8.114706,"CBVOLM":30257.160784,"CBRWIN":2153.7,"CBVCT":0.0,"CBV243":0.0,"CBRWST":0.0,"BHV1":1.0,"BHV2":1.0,"BHV3":0.0,"BHV102":0.0,"BHV105":0.0,"BFV122":0.547255,"BFV122I":0.553333,"BTV143":1.0,"BHV18":0.0,"BHV201":0.0,"BHV22":0.0,"BHV30":1.0,"BHV40":0.0,"BHV41":0.0,"BHV50":1.0,"BHV603":1.0,"BFV605":0.0,"BHV8":1.0,"BLV459":1.0,"BLV614":0.883529,"BLV615":0.0,"BLV616":1.0,"BPSV5":0.0,"BPV145":0.66,"BPV145I":0.66,"CBCVCS":0.0,"CBSISH":0.0,"CBSISC":0.0,"CBRHR":0.0,"EBOAC":97040.69,"EDEWT":39917.09,"PLETDB":2898263.54902,"PLDBINT":2410000.0,"PRCPSD1":36.2,"PRCPSD2":36.2,"PRCPSD3":36.2,"UCHGIN":48.553333,"UCHGUT":270.561765,"URHXUT":151.658824,"UNRHXUT":54.615098,"USWHXUT":26.001569,"UCCWNR":39.761569,"UCCWEX":27.0,"UCCWSW":29.134706,"UCCWRH":27.0,"USISC":0.0,"USISH":32.0,"URHRUT":20.0,"UEHXUT":68.58,"VRWST":3446668.0,"WBOAC":0.55,"WCMINI":3.78,"WCHGNO":4.438039,"WDEWT":8.92,"WEXLD":0.0,"WHV105":0.0,"WHV22":0.0,"WLETDEX":0.0,"WLETDNO":5.694314,"WNETLD":5.694314,"WRCPSI1":0.5,"WRCPSI2":0.5,"WRCPSI3":0.5,"WRCPSR1":0.19,"WRCPSR2":0.19,"WRCPSR3":0.19,"WRHRHX":0.0,"WSISC1":0.0,"WSISC2":0.0,"WSISC3":0.0,"WSISH1":0.0,"WSISH2":0.0,"WSWHX":5.29,"WRHRA":0.0,"WRHRB":0.0,"WRHRCVCS":0.0,"WRHRTL":0.0,"WRHRWST":0.0,"WRHRSUMP":0.0,"ZRWST":100.0,"ZVCT":84.591176,"ZPRZSP":0.55,"WRHRRE":0.0,"URHRRE":20.0,"WLV615":0.0,"WDEMI":0.661569,"WLV616":5.38902,"WFV611":0.0,"WFV612":0.0,"WV243":0.0,"CBFV611":0.0,"CBFV612":0.0,"WSGLEAK":0.0,"WCHARGT":9.735294,"WPSV5":0.0,"PVCT":1.837647,"WAUXSP":0.0,"WNETCH":5.385098,"WRHRBP":0.0,"WRHRCL1":0.0,"WRHRCL2":0.0,"WRHRCL3":0.0,"WRHRCS":0.0,"BHV142":0.0,"URHRIN":20.0,"WRHRCVC":0.0,"WRHRSMP":0.0,"PLETIN":15301173.333333,"WLETD":0.0,"WNETUT":0.0,"BHV14":0.0,"WHV14":0.0,"WRHREC":0.0,"WHV18":0.0,"CBKAERI":0.0,"KCCWSP":1.0,"KCTMTSP":0.0,"KINSTA":1.0,"KH2RCB":0.0,"KAIROK":1.0,"KSLOW":0.0,"KFAST":1.0,"KCSAS":0.0,"KCISOA":0.0,"KCISOB":0.0,"KCVSH":0.0,"PINSTA":8.8,"UCCWIN":27.0,"VSUMP":1.0,"BHV101":0.0,"WHV101":0.0,"WCSRWST":0.0,"WCSSUMP":0.0,"CBSMIN":0.0,"CBSUMP":0.0,"UCCWUT":0.0,"ZSUMP":0.0,"UCTMT":34.61,"HUCTMT":1.0,"PCTMT":24652.7,"DCTMT":120.0,"H2CONC":0.0,"XPEINP":2821755588.235294,"XSEINP":3668322901.960784,"XPEOUT":2822756058.823529,"XSEOUT":3668092843.137255,"XPMBAL":-0.31,"XSMBAL":0.636863,"XPEBAL":-1190714.454902,"XSEBAL":229891.556078,"XPMINJ":7.695686,"XSMINJ":1318.470784,"XPMOUT":8.004902,"XSMOUT":1317.833529,"ECVAG":106381.4,"ECVSG":3223.3,"ECVWL":143479.0,"HCVWL":145370.3,"PCVRT":122652.7,"TCVLOC":-1.0,"UCVRG":34.61,"UCVRL":34.61,"YCVHG":1.0,"YCVH2":0.0,"YCVRAD":118.8,"YCVRR":0.0,"ZCVLP":0.2,"HCSRWST":137600.0,"HCSSUMP":137600.0,"QCSLOC":0.0,"WCSLOC":0.0,"PCVSG":5273.46,"DRADRE":0.0,"KSTMDMP":0.0,"KSHPCM":0.0,"KOLV314":0.0,"KCLV314":0.0,"HRHTR":2958225.941176,"WRHDRNA":128.818039,"WRHDRNB":3.86,"HRHDRN":1226068.882353,"HTIN":2783427.254902,"BHV501":0.1,"BHV502":0.02,"PRHTR":1380147.019608,"WLPTEX":225.609608,"PTIN":6257989.490196,"BRHSV":1.0,"BRHCV":1.0,"BLV314":1.0,"BLV514":0.03,"WLPT":1085.736863,"URHTUB":277.322745,"URHTR":194.767255,"WRHSTM":132.733137,"PRHDRN":6145376.823529,"HRHDT":832874.541176,"URHDT":194.767255,"BHV108":1.0,"BHV208":1.0,"BHV308":1.0,"WRHDT":124.862353,"WTIN":1360.095686,"WLPTC":847.720588,"WHTBY":0.0,"BHTBY":0.0,"BSDMP":0.0,"PMSS":7680000.0,"WSTM1":448.63902,"WSTM2":454.511373,"WSTM3":456.942157,"BTV418":0.0,"HSDMP":2783427.254902,"WSDMP":0.0,"WRHDRN":132.684902,"BSDMPT":0.0,"UERRI":0.0,"UTIN":278.276863,"UPTIN":1.0,"WSGLD":0.0,"BDMPER":-7.57,"BDMPIE":0.0,"WBHFWP":0.0,"DSECON":0.0,"BSGBD":0.0,"KOIL":1.0,"KTGR":0.0,"KSPDM":0.0,"KONLINE":1.0,"KELECF":0.0,"KSYNCF":0.0,"KTBREST":1.0,"KTSC":0.0,"KTLC":1.0,"KRUNBK":0.0,"QLOAD":0.93,"QNET":926704947.058824,"PLPTIN":65533.806275,"PHPTIN":4441295.431373,"WHPRH":1210.317843,"WHPT":1224.361765,"BHV033":1.0,"BLTV":1.0,"FRQGEN":60.0,"FACCS":180.0,"FTUBS":1800.0,"FTURB":1800.0,"QLDSET":0.91,"QLRSET":0.01,"BHSV":1.0,"BLSV":1.0,"FACCTB":-0.01,"FERR":0.0,"FAERR":0.0,"FAINTG":0.0,"FDEV":0.0,"QLRATE":0.0,"QLERR":0.0,"QLRERR":0.0,"QLRINTG":0.0,"QLDEV":0.0,"BFDEV":0.0,"BLDEV":0.0,"BDEV":0.0,"BIDEV":0.0,"FTUG":0.0,"KN1EAO":1.0,"KGENB":1.0,"KN1EAA":0.0,"KNETB":1.0,"K1EAO":1.0,"K1EAA":1.0,"KDGAS":0.0,"K1EBO":1.0,"K1EBA":1.0,"KDGBS":0.0,"KN1EBO":1.0,"KN1EBA":0.0,"KAUXNB":1.0,"KEXCTB":1.0,"KB1EA":1.0,"KB1EB":1.0,"KBN1EA":1.0,"KBN1EB":1.0,"KTLOVS":1000.0,"KTSIS":1000.0,"KLOVS":0.0,"KBNE138":1.0,"KTLOVSC":5001.0,"KTSISC":5001.0,"VNET":220.0,"YNET":3299.712941,"VRUNNG":120.0,"VINCOM":120.0,"FNET":60.0,"KGSL":1.0,"KFWP1":1.0,"KFWP2":1.0,"KFWP3":1.0,"KAIRP":1.0,"KAEJ":1.0,"KCDP1":1.0,"KCDP2":1.0,"KCDP3":1.0,"KCWP":1.0,"KSWP":0.0,"KVXT":0.0,"KOLV48":0.0,"KCLV48":1.0,"KOLV177":1.0,"KCLV177":0.0,"BHV301":1.0,"BHV302":1.0,"FSWP":0.0,"WSWP":0.0,"WAFWTK":0.0,"WTKAFW":0.0,"BFV13":0.0,"BLV48":0.0,"FCDP1":0.92,"FCDP2":0.92,"FCDP3":0.92,"PCOND":5017.54098,"PCDP":3869223.862745,"PCDPO":3874241.431373,"WTKCD":50.0,"UCNDTK":27.482353,"WAEJ":0.4,"WVXT":0.0,"HVXT":0.0,"WAIRP":0.1,"WGSL":0.16,"FCWP":1.0,"WCWAT":45000.0,"UCWIN":20.0,"UCWOUT":29.881569,"ECOND":798754.301961,"UCNDS":34.25451,"PCNDS":4727.382353,"PVAC":721.088627,"ZCOND":0.8,"FEICDP":1.0,"ZCNDTK":9.35,"BLV177":1.0,"ECNDTK":3178487.509804,"EAFWTK":3304317.0,"ZAFWTK":9.72,"UAFWTK":20.0,"BLV2":0.42,"WRAW":42.035098,"BV123":0.0,"BCMINV":636.42,"PNCGAS":280.687451,"WLPHINA":547.617843,"WLPHINB":547.617843,"WLPHBYA":0.0,"WLPHBYB":0.0,"WFWPBY":0.02,"UCOND":32.102353,"UHDTK":173.26549,"WFWPOUT":1366.48451,"WLPHOUT":1095.254902,"WHPHINA":683.243333,"WHPHINB":683.243333,"WHPHBYA":0.0,"WHPHBYB":0.0,"WFDW":1366.569608,"WHDTP":271.236667,"BLV103":0.0,"BLV203":0.0,"ULPHA":20.0,"ULPHB":20.0,"ULPHOA":155.217059,"ULPHOB":155.217059,"ZLPHA":1.09,"ZLPHB":1.09,"WLPTEXA":112.804706,"WLPTEXB":112.804706,"ULPDRNA":25.49,"ULPDRNB":25.49,"ULPHCD":25.5,"ULPHOUT":154.885882,"UFWPOUT":158.533922,"UHPHA":20.0,"UHPHB":20.0,"UHPHOA":207.082353,"UHPHOB":96.83,"UHPDRNA":156.143137,"UHPDRNB":166.844706,"UHPHCD":0.0,"WLPDRNA":112.852157,"WLPDRNB":112.852157,"WLPHCD":225.721176,"ZHPHA":1.05,"ZHPHB":1.0,"UFDW":151.629412,"UHPHDT":156.594902,"WHPTEX":14.043333,"WHPTEXA":11.702745,"WHPTEXB":2.34,"WHPDTA":140.450392,"WHPDTB":6.2,"WHPHDT":146.648431,"WHPHTCA":0.0,"WHPHTCB":0.0,"WHPHCD":0.0,"WHPSRQA":117.038824,"WHPSRQB":117.038824,"WHPDRNA":140.450392,"WHPDRNB":6.2,"TMPOMS":0.03,"WRHFWP":12.404118,"DELTAT":0.2,"BFV478":0.845098,"BFV488":0.898824,"BFV498":0.85,"BFV479":0.517647,"BFV489":0.438039,"BFV499":0.52,"BHV311":0.96,"BHV313":1.0,"BHV314":1.0,"BHV315":1.0,"FAFWP1":1.0,"FAFWP2":1.0,"FAFWP3":1.0,"PAWTB":189615.229412,"PCDTB":193242.1,"PSWP":0.0,"WAFWP1":0.0,"WAFWP2":0.0,"WAFWP3":0.0,"WAFW1":0.0,"WAFW2":0.0,"WAFW3":0.0,"WAFW12":296.38,"WAFW23":297.75,"WAFWT":0.0,"PAFWPS":193242.0,"PAFWPD":193242.0,"PAFWPT":0.0,"BFV2":0.0,"BFV11":0.0,"BFV20":0.0,"FFWP1":0.84,"FFWP2":0.84,"FFWP3":0.84,"FHTRDP":0.63,"PHDTK":1338865.705882,"BHV51":1.0,"BHV60":1.0,"BHV71":1.0,"BHV72":1.0,"PFWP":5525984.627451,"PLPHOUT":2652855.490196,"PHPHOUT":7223058.156863,"PFWPOUT":8178833.862745,"PHTRDP":2606300.0,"PHDTP":3287425.372549,"WRECIR":0.0,"WCDTK":0.01,"WCDHTR":1095.236078,"WFWLN1":452.42902,"WFWLN2":456.842745,"WFWLN3":456.663922,"WFWCNT1":280.998627,"WFWCNT2":307.482157,"WFWCNT3":282.55902,"WFWBYP1":171.430392,"WFWBYP2":149.360588,"WFWBYP3":174.104902,"WFWP":1366.502157,"WCDPO":1095.247451,"WCPLN1":365.198824,"WCPLN2":365.198824,"WCPLN3":365.198824,"WFPLN1":455.184118,"WFPLN2":455.184118,"WFPLN3":455.184118,"ZHDTK":3.0,"FEIFWP":0.84,"FEIHDP":0.63,"ZHDTKL":3.0,"WAFWTB":5.0,"BHV51BY":0.0,"BHV60BY":0.0,"BHV71BY":0.0,"BHV72BY":0.0,"DFFSGL":0.0,"DFFFW":-0.44,"BLV19":0.0,"EHDTK":599998.570588,"UHDTCD":173.26549,"UHDTP":173.26549,"WHDTCD":0.0,"UAFW":20.0,"HAFWTB":2783098.45098,"WAFWS1":7.25,"WAFWS2":12.0,"WAFWS3":10.25,"UFWLN1":150.97,"UFWLN2":150.97,"UFWLN3":150.97,"WAWIER":0.0,"CNTFW":0.0,"RKCMV":10000.0,"RKFMV":10000.0,"WCPMIN":0.01,"WCDP":1038.5,"WFPMIN":0.03,"PAFWP":0.0,"WGLST":0.0,"KLARML":0.0,"KLARMR":0.0,"KRIL":228.0,"KRILM":160.0,"KFWISO":0.0,"KMSISO":0.0,"KSAFEI":0.0,"KFIRST":0.0,"KPRHFT":0.0,"KBNETM":0.0,"KSARW":1.0,"KSMAW":0.0,"PWRHFX":1.0,"PSGLP":6302676.45098,"QOVER":1.09,"UNORDT":1.03,"UOVER":1.130588,"UAVLMO":307.968235,"UMAXDT":35.270588,"QPRATE":0.0,"TDTOLD":0.2,"TDELTAM":0.2,"TIMSIM":0.0,"KLAMPO9":0.0,"KLAMPO95":0.0,"KLAMPO110":0.0,"KLAMPO111":1.0,"KLAMPO112":0.0,"KLAMPO117":0.0,"KLAMPO118":0.0,"KLAMPO119":0.0,"KLAMPO194":1.0,"KLAMPO195":0.0,"KLAMPO250":0.0,"KLAMPO251":0.0,"KLAMPO252":0.0,"KLAMPO253":0.490196,"KLAMPO254":0.490196,"KLAMPO255":0.0,"KLAMPO256":0.490196,"KLAMPO257":0.0,"KLAMPO258":0.0,"KLAMPO259":0.0,"KLAMPO260":0.0,"KLAMPO261":0.0,"KLAMPO262":0.0,"KLAMPO263":0.0,"KLAMPO264":0.0,"KLAMPO265":0.0,"KLAMPO266":0.0,"KLAMPO268":0.0,"KLAMPO269":0.0,"KLAMPO270":0.0,"KLAMPO271":0.490196,"KLAMPO272":0.0,"KLAMPO273":0.0,"KLAMPO274":0.0,"KLAMPO275":0.0,"KLAMPO276":0.0,"KLAMPO277":0.0,"KLAMPO278":0.0,"KLAMPO279":0.0,"KLAMPO280":0.0,"KLAMPO281":0.0,"KLAMPO282":0.0,"KLAMPO283":0.0,"KLAMPO284":0.0,"KLAMPO285":0.0,"KLAMPO286":0.0,"KLAMPO287":0.0,"KLAMPO288":0.0,"KLAMPO289":0.0,"KLAMPO290":0.0,"KLAMPO291":0.0,"KLAMPO292":0.0,"KLAMPO295":0.0,"KLAMPO296":0.0,"KLAMPO297":0.0,"KLAMPO298":0.490196,"KLAMPO301":0.0,"KLAMPO302":0.0,"KLAMPO303":0.0,"KLAMPO304":0.0,"KLAMPO305":0.0,"KLAMPO306":0.0,"KLAMPO307":0.0,"KLAMPO308":0.0,"KLAMPO309":0.0,"KLAMPO310":0.0,"KLAMPO311":0.0,"KLAMPO312":0.0,"KLAMPO313":0.0,"KLAMPO314":0.0,"KLAMPO315":0.0,"KLAMPO316":0.0,"KLAMPO317":0.0,"KLAMPO318":0.0,"KLAMPO319":0.0,"KLAMPO320":0.0,"KLAMPO321":0.0,"KLAMPO322":0.0,"KLAMPO323":0.0,"KLAMPO324":0.0,"KLAMPO325":0.0,"KLAMPO326":0.0,"KLAMPO327":0.0,"KLAMPO328":0.0,"KLAMPO329":0.0,"KLAMPO330":0.0,"KLAMPO331":0.0,"KLAMPO332":0.0,"KLAMPO333":0.0,"KLAMPO334":0.0,"KLAMPO335":0.0,"KLAMPO336":0.0,"KLAMPO337":0.0,"KLAMPO338":0.0,"KLAMPO339":0.0,"KLAMPO340":0.0,"KLAMPO341":0.0}''')
OSC = {"KLAMPO253", "KLAMPO254", "KLAMPO256", "KLAMPO271", "KLAMPO298", "WSPRAY", "WSURGE",
       "CAUTRDC", "ZINST66", "TCIRCD"}


def num(s):
    try:
        return float(s)
    except ValueError:
        return float("nan")


def load(name, names):
    paths = sorted(glob.glob(os.path.join(AOP, "raw_v2", name + ".part*.log")))
    main = os.path.join(AOP, "raw_v2", name + ".log")
    if os.path.exists(main):
        paths.append(main)
    allrows = []
    for p in paths:
        allrows += P.rows(p)
    good = [[num(x) for x in v] for _, v in allrows if len(v) == len(names)]
    return len(allrows), good


def first_on(t, col):
    for i, x in enumerate(col):
        if x >= 0.5:
            return t[i]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=os.path.join(AOP, "scenarios_plan_v2.csv"))
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    names = P.var_names()
    IX = {n: i for i, n in enumerate(names)}
    plan = list(csv.DictReader(open(a.plan)))
    plan.sort(key=lambda r: int(r["order"]))
    if a.limit:
        plan = plan[:a.limit]
    out, problems = [], []

    def say(s=""):
        print(s)
        out.append(s)

    say("# v2 검증 보고")
    say("")
    say("| 시나리오 | 행 | bad | gaps | dup | 길이 s | 트립 s | 주입 계획→관측 | 전환 계획→관측 | 판정 |")
    say("|---|---|---|---|---|---|---|---|---|---|")
    normal = None
    for sc in plan:
        name = sc["name"]
        if not os.path.exists(os.path.join(AOP, "raw_v2", name + ".log")):
            say("| %s | (없음) | | | | | | | | 미실행 |" % name)
            continue
        nrow, g = load(name, names)
        kc = [v[IX["KCNTOMS"]] for v in g]
        t = [(k - kc[0]) / 5.0 for k in kc]
        d = [b - a2 for a2, b in zip(kc, kc[1:])]
        bad, gaps, dup = nrow - len(g), sum(1 for x in d if x > 6), sum(1 for x in d if x <= 0)
        trip = first_on(t, [v[IX["KRXTRIP"]] for v in g])
        dur = t[-1] if t else 0
        msg = []
        if bad or gaps or dup:
            msg.append("행 문제")
        want = trip + 15 if trip is not None else float(sc["max_s"])
        if abs(dur - want) > 3:
            msg.append("길이 %.0f≠%.0f" % (dur, want))
        v0 = g[0]
        if any(v0[IX[n]] != 0 for n in ("KSWO115", "KLDM", "KPORVM", "BPORV") if n in IX) \
                or abs(v0[IX["BHTV"]] - 0.87) > 0.011:
            msg.append("시작 상태 다름")
        inj = ""
        if sc["label"] != "NORMAL":
            ip = float(sc["inject_s"])
            obs = None
            if sc["method"] == "SET":
                tv = float(sc["value"])
                col = [v[IX[sc["target"]]] for v in g]
                obs = next((t[i] for i, x in enumerate(col) if abs(x - tv) <= 0.006 and t[i] > 5), None)
                ok = obs is not None and abs(obs - ip) <= 2
            else:
                cand = {"38": ["WCHGNO", "ZINST39", "PPRZ"], "37": ["UNRHXUT", "ZINST41", "WLETDNO"],
                        "36": ["URHXUT", "ZINST44", "UCHGUT"]}.get(sc["target"], [])
                for nm in cand:
                    if nm not in IX:
                        continue
                    y = [v[IX[nm]] for v in g]
                    base = [y[i] for i in range(len(t)) if ip - 10 <= t[i] < ip - 1]
                    if len(base) < 3:
                        continue
                    ref = base[-1]
                    sl = (base[-1] - base[0]) / max(1, len(base) - 1)
                    i0 = max(i for i in range(len(t)) if t[i] < ip - 1)
                    sc_ = max(abs(ref) * 0.01, 0.05)
                    for i in range(i0 + 1, len(t)):
                        if abs(y[i] - (ref + sl * (i - i0))) > sc_:
                            obs = t[i] if obs is None else min(obs, t[i])
                            break
                ok = obs is not None and obs >= ip - 2
            inj = "%g→%s" % (ip, "없음" if obs is None else "%g" % obs)
            if not ok:
                msg.append("주입 확인 필요")
        sw = ""
        if sc.get("preop"):
            ps = float(sc["preop_s"])
            # KSWO228은 기록 목록에 없다 → TCS는 KLDM·KLAMPO250(MANUAL 표시)으로 확인
            vs = ["KSWO115"] if "KSWO115" in sc["preop"] else ["KLDM", "KLAMPO250"]
            parts = []
            for var in vs:
                on = first_on(t, [v[IX[var]] for v in g]) if var in IX else None
                parts.append("%s→%s" % (var, on))
                if on is None or abs(on - ps) > 3:
                    msg.append("%s 전환 확인 필요" % var)
            sw = "%g: %s" % (ps, ", ".join(parts))
        say("| %s | %d | %d | %d | %d | %.0f | %s | %s | %s | %s |" % (
            name, nrow, bad, gaps, dup, dur, "" if trip is None else "%g" % trip, inj, sw,
            "OK" if not msg else ", ".join(msg)))
        if msg:
            problems.append("%s: %s" % (name, ", ".join(msg)))
        if name == "NORMAL_r01":
            normal = g

    say("")
    say("## NORMAL_r01 vs 공식 sample_NORMAL (5~55행 평균)")
    if normal is None or len(normal) < 56:
        say("NORMAL_r01 없음 또는 56행 미만 → 비교 못 함")
        problems.append("NORMAL 비교 못 함")
    else:
        diff = []
        for n, b in REF.items():
            if n not in IX:
                continue
            col = [normal[i][IX[n]] for i in range(5, 56)]
            m = sum(col) / len(col)
            if abs(m - b) > 0.01 and abs(m - b) > 0.01 * max(abs(m), abs(b)):
                diff.append((n, m, b))
        other = [x for x in diff if x[0] not in OSC]
        say("1%% 넘게 다른 변수 %d개 (기대 15개 안팎). 알려진 진동 변수 밖: %d개" % (len(diff), len(other)))
        say("")
        say("| 변수 | NORMAL_r01 | 샘플 | 진동 변수 |")
        say("|---|---|---|---|")
        for n, m, b in sorted(diff, key=lambda x: -abs(x[1] - x[2]) / max(abs(x[1]), abs(x[2]), 1e-9)):
            say("| %s | %.4g | %.4g | %s |" % (n, m, b, "예" if n in OSC else ""))
        if len(diff) > 30:
            problems.append("NORMAL이 샘플과 %d개 다름 (30개 초과)" % len(diff))
    say("")
    say("판정: " + ("OK — 전체 실행을 해도 됨" if not problems else "확인 필요 → " + "; ".join(problems)))
    rp = os.path.join(AOP, "logs", "check_v2_report.md")
    with open(rp, "w") as f:
        f.write("\n".join(out) + "\n")
    print("\n보고서: %s" % os.path.relpath(rp, AOP))


if __name__ == "__main__":
    main()
