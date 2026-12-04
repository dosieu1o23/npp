import csv, os, sys
import numpy as np
D = sys.argv[1]; run = sys.argv[2]; vars_ = sys.argv[3].split(',')
def load(name):
    with open(os.path.join(D, 'runs_v2', name + '.csv'), newline='') as f:
        r = csv.reader(f); h = next(r)
        a = np.array([[float(x) for x in row] for row in r])
    return h, a
h, n1 = load('NORMAL_r01'); _, n2 = load('NORMAL_r02'); _, a = load(run)
meta = {m['file']: m for m in csv.DictReader(open(os.path.join(D, 'metadata_v2.csv'), encoding='utf-8'))}
inj = int(float(meta[run]['inject_row']))
print(run, 'inject_row', inj)
offs = [-20, -5, 0, 2, 5, 10, 15, 20, 30, 45, 60, 90]
print('%-9s %-8s ' % ('var', 'kind') + ' '.join('%8d' % o for o in offs))
for v in vars_:
    if v not in h: print(v, 'missing'); continue
    j = h.index(v)
    for kind, arr in (('run', a), ('n1', n1), ('n2', n2)):
        print('%-9s %-8s ' % (v, kind) + ' '.join('%8.3f' % arr[inj + o, j] if inj + o < len(arr) else '       -' for o in offs))
