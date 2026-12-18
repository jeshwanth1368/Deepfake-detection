from pathlib import Path
from collections import Counter
import csv
for name in ['image','portrait','audio']:
    with (Path(__file__).parent/(name+'.csv')).open() as f:
        rows=list(csv.DictReader(f))
    valid=[r for r in rows if r['prediction']!='skip']
    correct=sum(r['prediction']==r['label'] for r in valid)
    print(name,correct,'/',len(valid),round(100*correct/len(valid),1),'percent, skipped',len(rows)-len(valid))
    print('counts by (actual, predicted)',Counter((r['label'],r['prediction']) for r in valid))
