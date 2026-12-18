"""Specialized secondary StyleGAN face screening. No person identification."""
from pathlib import Path
from functools import lru_cache
from PIL import Image
import numpy as np

def features(im):
    a=np.asarray(im.convert('L').resize((256,256),Image.Resampling.LANCZOS),dtype=np.float32)
    a=a[16:-16,16:-16]
    # Residual texture statistics by pixel offset and local correlations in smooth regions.
    d=a[2:,:]-2*a[1:-1,:]+a[:-2,:]
    b=(d[:,2:]-2*d[:,1:-1]+d[:,:-2])[7:215,7:215]
    r=np.clip(b,-12,12)
    phase=r.reshape(13,16,13,16)
    q=np.minimum(abs(r),6)
    moments=np.array([(r*np.roll(r,(x,y),axis=(0,1))).mean() for x in range(9) for y in range(-3,12)])
    ac=np.fft.ifft2(abs(np.fft.fft2(q-q.mean()))**2).real[:17,:17]/q.size
    return np.concatenate([phase.mean((0,2)).ravel(),np.abs(phase).mean((0,2)).ravel(),
       ac.ravel(),moments, np.histogram(b,range(-14,16),density=True)[0],
       np.abs(np.fft.fft2(phase.mean((0,2)))).ravel()])
@lru_cache(None)
def weights():
    with np.load(Path(__file__).parent/'portrait.npz',allow_pickle=False) as data:
        return dict(data)

def portrait_score(im):
    w=weights()
    z=((features(im)-w['mean'])/w['scale'])@w['coef']+w['bias']
    if not np.isfinite(z):raise ValueError('This image cannot be scored as a portrait. Clear the face option and retry.')
    return round(100/(1+np.exp(-float(np.clip(z,-30,30)))),1)
