"""Verify every external artifact. No system installs or admin privileges."""
import concurrent.futures,hashlib,json,shutil,sys,time,urllib.request,zipfile
from pathlib import Path
BASE=Path(__file__).resolve().parent
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def fetch(item):
    path,(url,checksum)=item
    if path.is_file() and digest(path)==checksum:return
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.part')
    label=path.relative_to(BASE)
    for attempt in range(3):
        try:
            print('Downloading',label,flush=True)
            request=urllib.request.Request(url,headers={'User-Agent':'Veriscope/2.0'})
            with urllib.request.urlopen(request,timeout=150) as r,tmp.open('wb') as out:
                mark=16
                while block:=r.read(512*1024):
                    out.write(block)
                    if out.tell()>=mark*1024**2:
                        print(label,mark,'MiB received',flush=True)
                        mark+=32
            if digest(tmp)!=checksum:raise ValueError('Publisher file changed or download incomplete. SHA-256 mismatch.')
            tmp.replace(path)
            print('Verified',label,flush=True)
            return
        except Exception as e:
            tmp.unlink(missing_ok=True)
            if attempt==2:raise RuntimeError(f'Cannot download {label} from {url}: {e}') from e
            print('Retrying',label,e,flush=True)
            time.sleep(2*(attempt+1))

def download(items):
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(fetch,items))

def prepare_windows():
    manifest=BASE/'windows.json'
    tag=BASE/'runtime'/'installed.txt'
    if tag.is_file() and tag.read_text()==digest(manifest):return
    libs=BASE/'runtime'/'Lib'/'site-packages'
    wheels=BASE/'packages'
    packages=json.loads(manifest.read_text())
    download([(wheels/name,spec) for name,spec in packages.items()])
    print('Preparing local Windows libraries...',flush=True)
    for wheel in packages:
        with zipfile.ZipFile(wheels/wheel) as archive:
            for item in archive.infolist():
                if item.is_dir():continue
                if '.data/data/' in item.filename:
                    sub=item.filename.split('.data/data/',1)[-1]
                    if '/' in sub:continue
                    target=BASE/'runtime'/sub
                    if target.exists():continue
                    with archive.open(item) as src,target.open('wb') as dst:shutil.copyfileobj(src,dst)
                else:archive.extract(item,libs)
    tag.write_text(digest(manifest))

def prepare_models():
    manifest=json.loads((BASE/'manifest.json').read_text())
    download([(BASE/name,spec) for name,spec in manifest.items()])
    print('All model checksums verified.',flush=True)

if __name__=='__main__':
    if '--windows' in sys.argv:prepare_windows()
    prepare_models()
