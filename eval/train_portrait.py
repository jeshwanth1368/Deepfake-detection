"""Reproduce with numpy, pyarrow and scikit-learn. Expects training.parquet, face0/1.parquet."""
import io, sys, random, csv, hashlib
from pathlib import Path
import pyarrow.parquet as pq
from PIL import Image
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base))
from portrait import features,portrait_score
rng=random.Random(119)
def samples(name,n):
    table=pq.ParquetFile(Path(sys.argv[1])/(name+'.parquet')).read()
    labels=table['label'].to_pylist()
    for k in (0,1):
        for i in rng.sample([i for i,x in enumerate(labels) if x==k],n):
            data=table['image'][i].as_py()['bytes']
            yield i,k,Image.open(io.BytesIO(data)),hashlib.sha256(data).hexdigest()

def train():
    xs,ys,seen=[],[],set()
    for i,k,im,h in samples("training",3000):
        xs.append(features(im))
        ys.append(k)
        seen.add(h)
    scaler=StandardScaler().fit(xs)
    clf=LogisticRegression(C=.1,max_iter=500,random_state=0).fit(scaler.transform(xs),ys)
    np.savez(base/'portrait.npz',mean=scaler.mean_,scale=scaler.scale_,coef=clf.coef_[0],bias=clf.intercept_[0])
    return seen

excluded=set()
for previous in ("initial_portrait.csv","image.csv"):
    for r in csv.DictReader((base/"eval"/previous).open()):excluded.add((r["shard"],int(r["row"])))
seen=train()
with open(base/'eval/portrait.csv','w',newline='') as out:
    writer=csv.writer(out)
    writer.writerow(['shard','row','label','score','prediction'])
    for shard in ['face0','face1']:
        for i,k,im,h in samples(shard,300):
            if h in seen or (shard,i) in excluded:continue
            score=portrait_score(im)
            writer.writerow([shard,i,k,score,int(score>=50)])
