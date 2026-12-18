"""Small exploratory evaluation. Run from project root with pyarrow installed."""
import io, random, sys, csv, statistics, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pyarrow.parquet as pq
from PIL import Image
from engine import visual_score,audio_scan
name=sys.argv[1]
directory=Path(sys.argv[2])
files=['face0','face1'] if name=='image' else ['audio']
rng=random.Random(42)
with open('eval/'+name+'.csv','w',newline='') as out:
    writer=csv.writer(out)
    writer.writerow(['shard','row','label','score','prediction'])
    for shard in files:
        table=pq.ParquetFile(directory/(shard+'.parquet')).read()
        labels=table['label'].to_pylist()
        for category in [0,1]:
            excluded={40,7,1,47,17,65,64,58,97,56} if name=='audio' else set()
            if name=='audio':
                excluded.update(int(r['row']) for r in csv.DictReader(open('eval/development_audio.csv')))
            for i in rng.sample([i for i,v in enumerate(labels) if v==category and i not in excluded],10 if name=='image' else 25):
                stream=io.BytesIO(table[name][i].as_py()['bytes'])
                if name=='image':
                    score=visual_score(Image.open(stream).convert('RGB'))
                    fake=category
                else:
                    rows=audio_scan(stream)['windows']
                    vals=[r['spoof'] for r in rows if r['spoof'] is not None]
                    score=statistics.mean(vals) if vals else None
                    fake=1-category
                row=(shard,i,fake,score,int(score>=(20 if name=="audio" else 50)) if score is not None else 'skip')
                print(row,flush=True)
                writer.writerow(row)
                out.flush()
