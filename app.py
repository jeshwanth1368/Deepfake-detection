"""Veriscope 2. Local single-user review tool."""
import hashlib, os, threading, webbrowser, sys, datetime, time
from pathlib import Path
try:
    import spaces
    from spaces.zero import zerogpu_mode_enabled, zerogpu_startup
    @spaces.GPU
    def _zero_gpu_hook():
        pass
except ImportError:
    zerogpu_mode_enabled=lambda:False
    zerogpu_startup=lambda:None
import av
from flask import Flask, request, render_template
from PIL import Image,ImageOps
from engine import VIDEO,AUDIO,lang,compare,scan,audio_scan
from portrait import portrait_score
from factcheck import lookup

def _trusted_hosts():
    raw=os.environ.get('TRUSTED_HOSTS')
    if raw is None:
        return None if ('PORT' in os.environ or 'SPACE_ID' in os.environ or os.environ.get('HOST')=='0.0.0.0') else ['localhost','127.0.0.1']
    if raw.strip()=='*':return None
    return [h.strip() for h in raw.split(',') if h.strip()]

app=Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=80*1024**2, TRUSTED_HOSTS=_trusted_hosts())
lock=threading.Lock()

@app.get('/')
def home():
    return render_template('index.html')

@app.errorhandler(413)
def large(error):
    return {'error':'Keep the entire upload below 80 MB.'},413

@app.after_request
def privacy(response):
    response.headers['Cache-Control']='no-store'
    response.headers['Referrer-Policy']='no-referrer'
    if 'SPACE_ID' in os.environ:
        response.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'self' https://huggingface.co"
    else:
        response.headers['X-Frame-Options']='DENY'
        response.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    return response

@app.post('/analyze')
def analyze():
    if request.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
        return {'error':'Use the local Veriscope page.'},403
    if request.headers.get('Origin') and request.headers['Origin'] not in ('http://'+request.host,'https://'+request.host):
        return {'error':'Open Veriscope on the application host.'},403
    try:
        with lock:return review()
    except (OSError,av.error.FFmpegError,Image.DecompressionBombError):
        return {'error':'Could not read that file. Try a standard MP4, WAV or JPEG.'},400
    except ValueError as exc:
        return {'error':str(exc)[:220]},400
    except Exception:
        app.logger.exception('Analysis error')
        return {'error':'Model or file error. Check the terminal, then restart the launcher.'},500

def review():
    started=time.monotonic()
    claim,reference,alternative,hint,caption=[request.form.get(k,'').strip() for k in
                                            ('claim','reference','alternative','keywords','caption')]
    source=request.files.get('media')
    ext=Path(source.filename).suffix.lower() if source else ''
    kind='text' if not source else 'video' if ext in VIDEO else 'audio' if ext in AUDIO else 'image'
    visual=kind in ('image','video')
    online='online' in request.form
    if not source and not (claim and (reference or online)):
        raise ValueError('Add media or enter a claim with a reference passage or online search.')
    if online and not claim:raise ValueError('Enter a claim before enabling online search.')
    if reference and not claim:raise ValueError('Add the claim that goes with the reference.')
    if (alternative or caption) and not visual:raise ValueError('Caption comparison needs an image or video.')
    if alternative and not (claim or caption):raise ValueError('Enter the first caption or claim.')
    if max(map(len,[claim,reference,alternative,hint,caption]))>5000:raise ValueError('Shorten the submitted text.')
    language=lang(claim+reference)
    out=dict(version='2.0',kind=kind,language=language,claim=claim,reference=reference,alternative=alternative,
             filename=Path(source.filename).name if source else '',warnings=[],
             time=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'))
    if source:
        stream=source.stream
        out['sha256']=hashlib.file_digest(stream,'sha256').hexdigest()
        stream.seek(0)
        if visual:
            first=caption or claim
            if lang(first+alternative)!='English':
                out['warnings'].append('CLIP skipped. Provide English captions to compare the scene. Your original text can still be checked.')
                first=''
            out['caption']=first
            out.update(scan(stream,kind=='video',[s for s in [first,alternative] if s] if first else [],'heat' in request.form))
            if kind=='image' and 'portrait' in request.form:
                stream.seek(0)
                with Image.open(stream) as im:
                    w,h=im.size
                    if min(w,h)<192 or max(w,h)/min(w,h)>1.2:
                        out['warnings'].append('Portrait check skipped. Use a square, tightly cropped face at least 192 pixels wide.')
                    else:out['portrait']=portrait_score(ImageOps.exif_transpose(im).convert('RGB'))
        if kind in ('audio','video'):
            try:out['audio']=audio_scan(stream)
            except (OSError,ValueError,av.error.FFmpegError):
                if kind=='audio':raise
                out['warnings'].append('Could not decode this video’s audio track.')
    if reference:
        out['text']=compare(reference,claim)
    if online:
        out['web']=lookup(claim,hint)
        for row in out['web']['sources']:
            try:row['relation']=compare(row['title']+' '+row['excerpt'],claim)
            except ValueError:row['relation']=None
    if language!='English' and (online or reference):
        out['warnings'].append('Multilingual comparison is experimental, particularly for Telugu. Check names, numbers and negation manually.')
    if claim and not reference and not online:
        out['warnings'].append('No evidence supplied. The claim’s factual accuracy was not checked.')
    out['elapsed']=round(time.monotonic()-started,1)
    return out

if __name__=='__main__':
    from werkzeug.serving import make_server
    host=os.environ.get('HOST','0.0.0.0' if ('PORT' in os.environ or 'SPACE_ID' in os.environ) else '127.0.0.1')
    port=int(os.environ.get('PORT',os.environ.get('GRADIO_SERVER_PORT',7860 if 'SPACE_ID' in os.environ else 5050)))
    if 'SPACE_ID' in os.environ:
        import setup_models
        setup_models.prepare_models()
    if zerogpu_mode_enabled():
        zerogpu_startup()
    try:server=make_server(host,port,app,threaded=True)
    except SystemExit:server=make_server(host,0,app,threaded=True)
    url=f'http://{host}:{server.server_port}'
    print('Veriscope is ready at',url,'  |  Press Ctrl+C to stop.',flush=True)
    if '--open' in sys.argv:threading.Timer(.5,lambda:webbrowser.open(url)).start()
    server.serve_forever()
