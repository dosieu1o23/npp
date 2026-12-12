import pandas as pd, numpy as np
pd.set_option('display.width',250)
S='/private/tmp/claude-501/s/728343595276/scratchpad'
O=pd.concat([pd.read_pickle(f'{S}/cv2_{k}_{s}.pkl') for k in range(5) for s in (0,1)]); O=O[O['기준']=='옛'].assign(기준='E8')
D=pd.concat([O]+[pd.read_pickle(f'{S}/cve10_{k}_{s}.pkl') for k in range(5) for s in (0,1)]); D['s']=D.sev.where(D.label!='POSRV[VO]',D.sev*100)
kk=['run','fold','seed','묶음','노이즈']; a,b=[D[D['기준']==x].set_index(kk).index for x in ('E8','E10')]; assert a.is_unique and b.is_unique and set(a)==set(b)
D['강도']=pd.cut(D.s,[-1,1.001,2.001,1000],labels=['1 이하','2','3 이상']); F=D[D.label!='NORMAL']; H=F[F['묶음']=='처음 보는 train']
f=lambda x:pd.Series({'run':x.run.nunique(),'점수':x['점수'].mean(),'미탐지':(x['결과']=='미탐지').sum(),'오진':(x['결과']=='오진').sum(),'오경보':(x['결과']=='오경보').sum(),'지연':x['지연'].mean()})
for by in [['묶음','seed','기준'],['강도','기준'],['label','기준']]: print((F if by[0]=='묶음' else H).groupby(by,observed=True).apply(f,include_groups=False).round(3).to_string())
print(H.groupby('기준').apply(f,include_groups=False).round(3).to_string()); print(H.groupby(['노이즈','기준'])['점수'].mean().unstack().round(3).to_string()); print(H.groupby(['seed','fold','기준'])['점수'].mean().unstack().round(2).to_string())
N=D[D.label=='NORMAL']; N=N.assign(fa=N['결과']=='오경보'); print(N.groupby(['묶음','seed','기준']).fa.agg(['sum','size']).unstack().to_string())
hn=D[D['묶음']=='처음 보는 train']; print('(b) 처음 보는 묶음 오경보 합', hn[hn['결과']=='오경보'].groupby('기준').size().to_dict())
p=H.groupby(['run','기준'])['점수'].mean().unstack(); d=p['E10']-p['E8']; rng=np.random.default_rng(0); b=[rng.choice(d,len(d)).mean() for _ in range(4000)]; print('run별 차이',round(d.mean(),3),'95%',np.round(np.percentile(b,[2.5,97.5]),3)); print(d.sort_values().round(1).head(6).to_dict(), d.sort_values().round(1).tail(6).to_dict())
