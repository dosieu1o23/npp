import json, pandas as pd
for e in ['E8_N12','E8_N12_s345','E12_es_val30','E12_es_val30_s345']:
    r=json.load(open(f'outputs/{e}/results.json')); u=[x for x in r['rule_selection']['grid'] if x['p']==.9 and x['N']==12][0]; d=pd.DataFrame(r['ic1_val']['per_run']); t=pd.DataFrame(r['test']['per_scenario'])
    v=pd.DataFrame(r['rule_selection']['val_per_run']).groupby('노이즈')['점수'].sum().round(1).tolist()
    print(e,'합',r['ic1_val']['val_plus_ic1'],'val',u['val 점수'],v,'ic1',r['ic1_val']['score'],'미탐지',u['미탐지'],'오진',u['오진'],'정상FA',u['정상 오경보 합'],'주입전',u['오경보(주입 전)'],'ic1',d['결과'].value_counts().to_dict(),'스트레스',list(r['rule_selection']['normal_noise_stress'].values()),'test',{k:x['점수'] for k,x in r['test']['score_by_group'].items()},t['결과'].value_counts().to_dict(),'ic1정상',r['test']['ic1_normal'].get('fa_short'),r['test']['ic1_normal'].get('fa_full'),r['contest_cli']['check'],r['diagnoser_check']['same_judgment'])
    for f in r['training']: print('   ',{k:f.get(k) for k in ['seed','epochs_run','best_epoch_saved','val_score','val_loss','train_seconds']})
