import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_rows',300)
S='/private/tmp/claude-501/s/728343595276/scratchpad'
D=pd.concat([pd.read_pickle(f'{S}/cv{k}.pkl') for k in range(5)]); D['s']=D.sev.where(D.label!='POSRV[VO]',D.sev*100)
D['강도']=pd.cut(D.s,[-1,1,2,3,5,10,1000],labels=['1 이하','2','3','4~5','6~10','11+'])
F=D[D.label!='NORMAL']
print(F.groupby('묶음').agg(run=('run','nunique'),점수=('점수','mean'),미탐지=('결과',lambda x:(x=='미탐지').mean()),오진=('결과',lambda x:(x=='오진').mean()),오경보=('결과',lambda x:(x=='오경보').mean()),지연=('지연','mean')).round(3).to_string())
H=F[F['묶음']=='처음 보는 train']
print('-- 처음 보는 train, 강도별'); print(H.groupby('강도',observed=True).agg(run=('run','nunique'),점수=('점수','mean'),미탐지=('결과',lambda x:(x=='미탐지').mean()),오진=('결과',lambda x:(x=='오진').mean()),오경보=('결과',lambda x:(x=='오경보').mean()),지연=('지연','mean')).round(3).to_string())
print('강도 3 이상/2/1', {k:(x.run.nunique(),round(x['점수'].mean(),2),round((x['결과']!='정답').mean(),3)) for k,x in [('3+',H[H.s>=3]),('2',H[(H.s>1)&(H.s<=2)]),('1',H[H.s<=1])]})
print(H.groupby(['label','강도'],observed=True)['점수'].mean().unstack().round(1).to_string()); print(H.groupby(['ver'])['점수'].agg(['mean','size']).round(2).to_string()); print(H.groupby('노이즈')['점수'].mean().round(2).to_dict())
b=H[H['결과']!='정답'].groupby(['run','label'])['결과'].agg(lambda v:v.value_counts().to_dict()); print('정답 아닌 처음 보는 run', len(b),'개 /',H.run.nunique()); print(b.to_string())
N=D[(D.label=='NORMAL')]; print('정상',N.groupby('묶음')['결과'].value_counts().to_dict()); print(N[N['결과']=='오경보'][['묶음','fold','run','노이즈','판정']].to_string())
V=F[F['묶음']=='val']; print('val', V.groupby('fold')['점수'].sum().div(3).round(1).to_dict())
o=H[(H['결과']=='오경보')|(H['결과']=='오진')]; print(o[['fold','run','노이즈','결과','판정']].to_string())
