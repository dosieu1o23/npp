"""runs/ CSV를 하나로 읽는다. 행 i = i초. 학습 구간은 평가 종료 행(end_row)까지.
버전: 환경변수 AOP_VER (기본 v1). v2 = startA 직후 상태에서 다시 만든 데이터(2026-12-01).
  v1: ../data/metadata.csv, ../data/runs/, split_v1.csv → all_runs.pkl, meta.pkl
  v2: ../data/metadata_v2.csv, ../data/runs_v2/, split_v2.csv → all_runs_v2.pkl, meta_v2.pkl"""
import os, numpy as np, pandas as pd
DATA = '../data'
VER = os.environ.get('AOP_VER', 'v1')
SUF = '' if VER == 'v1' else '_' + VER
def load_all():
    m = pd.read_csv(f'{DATA}/metadata{SUF}.csv')
    sp = pd.read_csv(f'split_{VER}.csv')[['file', 'split']]
    m = m.merge(sp, on='file')
    frames = []
    for r in m.itertuples():
        d = pd.read_csv(f'{DATA}/runs{SUF}/{r.file}.csv')
        end = int(np.floor(r.end_row)) if pd.notna(r.end_row) else len(d) - 1
        d = d.iloc[:end + 1].copy()
        d.insert(0, 't', np.arange(len(d)))
        d.insert(0, 'run', r.file)
        frames.append(d)
    X = pd.concat(frames, ignore_index=True)
    shift = (m.inject_s - m.inject_row)
    m['onset_row'] = m.onset_noise1_s - shift
    return X, m.set_index('file')
if __name__ == '__main__':
    X, m = load_all()
    X.to_pickle(f'all_runs{SUF}.pkl')
    m.to_pickle(f'meta{SUF}.pkl')
    print(VER, X.shape, X.run.nunique(), m.split.value_counts().to_dict())
