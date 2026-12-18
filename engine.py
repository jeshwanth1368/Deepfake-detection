"""Local media inference. All time values are in seconds."""
import base64, io, math, os, re
from functools import lru_cache
from pathlib import Path
import av
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps, ImageFilter
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parent
Image.MAX_IMAGE_PIXELS = 24000000
VIDEO={'.mp4','.avi','.webm','.mov','.mkv','.m4v'}
AUDIO={'.flac','.m4a','.wav','.mp3','.ogg','.opus','.aac'}
LABELS=['Supports','Neutral','Contradicts']
RATE=16000
WINDOW=64000
os.environ['TOKENIZERS_PARALLELISM']='false'
ort.disable_telemetry_events()

@lru_cache(None)
def model(name):
    options=ort.SessionOptions()
    options.intra_op_num_threads=min(3,os.cpu_count() or 1)
    options.add_session_config_entry('session.intra_op.allow_spinning','0')
    # Prevent U8S8 MatMulInteger saturation overflow on x64 AVX2 CPUs without VNNI.
    options.add_session_config_entry('session.x64quantprecision','1')
    return ort.InferenceSession(str(ROOT/'models'/name/'model_quantized.onnx'),
                                options,providers=['CPUExecutionProvider'])

@lru_cache(None)
def tokenizer(name):
    t=Tokenizer.from_file(str(ROOT/'models'/name/'tokenizer.json'))
    t.no_truncation()
    t.enable_padding(pad_id=0)
    return t

def tokens(name,sentences):
    enc=tokenizer(name).encode_batch(sentences)
    limit=77 if name=='clip' else 512
    if max(len(e.ids) for e in enc)>limit:
        raise ValueError('Shorten the English caption (77 tokens).' if name=='clip' else
                         'Shorten the claim or passage (512 tokens combined).')
    args=dict(input_ids=np.array([e.ids for e in enc],np.int64),
              attention_mask=np.array([e.attention_mask for e in enc],np.int64))
    if name=='nli':
        args['token_type_ids']=np.array([e.type_ids for e in enc],np.int64)
    return args

def scores(logits):
    if not np.isfinite(logits).all():
        raise ValueError('The model returned an invalid score. Try another clip.')
    v=np.exp(logits-logits.max())
    return [round(float(a)*100,1) for a in v/v.sum()]

def lang(s):
    if re.search('[\u0c00-\u0c7f]',s):return 'Telugu'
    if re.search('[\u0900-\u097f]',s):return 'Hindi'
    return 'English'

def compare(reference,claim):
    name='nli' if lang(reference+claim)=='English' else 'multi'
    values=scores(model(name).run(None,tokens(name,[(reference,claim)]))[0][0])
    return dict(zip(LABELS,values))

def align(img,args):
    im=ImageOps.fit(img,(224,224),method=Image.Resampling.BICUBIC)
    x=(np.asarray(im)/255-[.48145466,.4578275,.40821073])/[.26862954,.26130258,.27577711]
    t,v=model('clip').run(['text_embeds','image_embeds'],
                           dict(args,pixel_values=x.transpose(2,0,1)[None].astype('float32')))
    return [round(float(x),3) for x in (t@v[0])/(np.linalg.norm(t,axis=1)*np.linalg.norm(v[0]))]

def thumb(im,size=(460,320)):
    small=im.copy()
    small.thumbnail(size)
    buf=io.BytesIO()
    small.save(buf,'JPEG',quality=86)
    return base64.b64encode(buf.getvalue()).decode('ascii')

def visual_score(im):
    pixels=np.asarray(im.resize((224,224),Image.Resampling.BILINEAR),dtype='float32')/127.5-1
    logits=model('').run(None,{'pixel_values':pixels.transpose(2,0,1)[None]})[0][0]
    return scores(logits)[1]

def sensitivity(im,score):
    # Positive drop in the deepfake score after local blurring.
    small=im.resize((224,224),Image.Resampling.BILINEAR)
    blurred=small.filter(ImageFilter.GaussianBlur(8))
    drops=[]
    for y in range(0,224,56):
        for x in range(0,224,56):
            box=(x,y,x+56,y+56)
            altered=small.copy()
            altered.paste(blurred.crop(box),box)
            drops.append(round(score-visual_score(altered),1))
    overlay=im.copy()
    overlay.thumbnail((620,500))
    strength=np.clip(np.array(drops).reshape(4,4)/max(10,max(drops)),0,1)
    mask=Image.fromarray((strength*180).astype('uint8')).resize(overlay.size,Image.Resampling.BILINEAR)
    overlay.paste((255,77,19),(0,0,*overlay.size),mask)
    return {'image':thumb(overlay,(620,500)),'drops':drops,'peak':max(0,max(drops))}

def container(stream):
    stream.seek(0)
    return av.open(stream,mode='r',options={'protocol_whitelist':'pipe','format_whitelist':
        'mov,mp4,m4a,3gp,3g2,mj2,avi,matroska,webm,mp3,flac,wav,ogg,aac'})

def frames(stream,is_video):
    if not is_video:
        with Image.open(stream,formats=['JPEG','PNG','WEBP']) as im:
            if im.width*im.height>24000000 or getattr(im,'is_animated',False):
                raise ValueError('Use a still image up to 24 megapixels.')
            yield ImageOps.exif_transpose(im).convert('RGB'),None
        return
    with container(stream) as src:
        if not src.streams.video:raise ValueError('No video stream found. Use an audio extension for sound alone.')
        st=src.streams.video[0]
        if st.width*st.height>9000000:raise ValueError('Use video up to 4K.')
        duration=float(st.duration*st.time_base) if st.duration else (src.duration or 0)/av.time_base
        if not 0<duration<=600:raise ValueError('Use a video with a known duration up to 10 minutes.')
        start=st.start_time or 0
        count=min(10,st.frames or 10)
        prev=None
        for t in (np.arange(count)+.5)*duration/count:
            if t and duration>8:
                src.seek(start+int(t/st.time_base),stream=st,backward=True)
            for frame in src.decode(st):
                if frame.pts is None:continue
                at=float((frame.pts-start)*st.time_base)
                if at+.001<t or prev==frame.pts:continue
                if frame.width*frame.height>9000000:raise ValueError('Video exceeds 4K.')
                prev=frame.pts
                im=frame.to_image()
                rotation=getattr(frame,'rotation',0)
                if rotation:im=im.rotate(rotation,expand=True)
                yield im,round(at,3)
                break

def scan(stream,video,captions,heat):
    rows=[]
    args=tokens('clip',captions) if captions else None
    best=None
    for im,seconds in frames(stream,video):
        score=visual_score(im)
        sim=align(im,args) if args else []
        rows.append(dict(seconds=seconds,deepfake=score,cosine=sim,thumb=thumb(im)))
        if heat and (best is None or score>best[0]):
            best=(score,im,len(rows)-1)
    if not rows:raise ValueError('No readable frames. Try a standard H.264 MP4.')
    data={'samples':rows}
    if best is not None:
        data['map']=dict(sensitivity(best[1],best[0]),index=best[2])
    return data

def audio_data(stream):
    with container(stream) as src:
        if not src.streams.audio:return None
        rate=av.AudioResampler(format='flt',layout='mono',rate=RATE)
        chunks=[]
        total=0
        for f in src.decode(audio=0):
            for part in rate.resample(f):
                chunks.append(part.to_ndarray().flatten())
                total+=part.samples
            if total>=RATE*60:break
        for part in rate.resample(None):chunks.append(part.to_ndarray().flatten())
        return np.concatenate(chunks)[:60*RATE] if chunks else None

def speech_fraction(x):
    vad=model('speech')
    state=np.zeros((2,1,128),np.float32)
    context=np.zeros(64,np.float32)
    frames=[]
    for j in range(0,len(x)-511,512):
        chunk=x[j:j+512]
        samples=np.concatenate((context,chunk))[None]
        prob,state=vad.run(None,dict(input=samples,state=state,sr=np.array(RATE,np.int64)))
        context=chunk[-64:]
        frames.append(float(prob[0,0])>=.5)
    return float(np.mean(frames)) if frames else 0

def audio_scan(stream):
    x=audio_data(stream)
    if x is None:return dict(note='No audio track detected.',windows=[])
    if len(x)<RATE or not np.isfinite(x).all():
        return dict(note='At least one second of clear speech is needed.',windows=[])
    rows=[]
    starts=np.linspace(0,max(0,len(x)-WINDOW),min(4,math.ceil(len(x)/WINDOW)),dtype=int)
    for pos in starts:
        part=x[pos:pos+WINDOW]
        frac=speech_fraction(part)
        row=dict(start=round(pos/RATE,2),end=round((pos+len(part))/RATE,2),speech=round(frac*100),spoof=None)
        if frac>=.25:
            inp=((part-part.mean())/np.sqrt(part.var()+1e-7))[None]
            logits=model('audio').run(None,{'input_values':inp})[0][0]/1.9555
            row['spoof']=scores(logits)[0]
        rows.append(row)
    return dict(seconds=round(len(x)/RATE,2),windows=rows,
                note='English speech model. Noise, other languages and unfamiliar synthesis can cause errors.' if any(r['spoof'] is not None for r in rows)
                else 'Insufficient speech in sampled windows. No voice verdict.')
