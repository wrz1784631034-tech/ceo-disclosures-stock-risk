from pathlib import Path
import csv, json
p=Path(__file__).resolve().parent
def table(i):
    with (p/'tables'/f'table_{i:02d}.csv').open() as f:
        rows=list(csv.reader(f))
    assert len(set(map(len,rows)))==1
    return rows[1:]
for i in range(1,14): table(i)
a=table(1)
for j in range(1,6):
    assert sum(int(r[j].replace(',','')) for r in a[:-1])==int(a[-1][j].replace(',',''))
n=83
for _,drop,left in table(2)[1:]:
    n-=int(drop)
    assert n==int(left)
assert n==8 and len(table(3))==14 and len({r[1] for r in table(3)})==13
assert sum(int(r[1]) for r in table(12))==14
assert all(sum(map(int,r[2:]))==int(r[1]) for r in table(11))
assert sum(float(r[4])>100 for r in table(13))==5
for f in (p/'programs').glob('*.ipynb'):
    for cell in json.loads(f.read_text())['cells']:
        if cell['cell_type']=='code':
            assert not cell['outputs']
            compile(''.join(cell['source']),str(f),'exec')
print('Checked 13 tables, event counts, common fits, price summaries and clean notebook cells.')

