"""Linux wall-clock timing and peak single-process RSS for complete CLI calls."""
import os,sys,subprocess,hashlib,time,json,struct,shutil,tempfile,filecmp,concurrent.futures
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def check(ok,text):
    if not ok:raise ValueError(text)
def sha(p):
    with p.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()
def run(cmd,cwd=None):
    with tempfile.TemporaryFile() as f:
        t=time.monotonic()
        proc=subprocess.Popen([str(x) for x in cmd],stdout=f,cwd=cwd)
        _,st,r=os.wait4(proc.pid,0)
        elapsed=round(time.monotonic()-t,4)
        proc.returncode=os.waitstatus_to_exitcode(st)
        f.seek(0);out=f.read().decode()
        if proc.returncode:raise RuntimeError(f'{cmd} exit {proc.returncode} {out[-900:]}')
        return out,elapsed,r.ru_maxrss
def verify(src,out,digest):
    check(sha(out)==digest and filecmp.cmp(src,out,shallow=False),'roundtrip')
def cases(folder):
    for r in json.loads((ROOT.parents[1]/'samples/manifest.json').read_text()):
        path=folder/r['file']
        check(path.stat().st_size==r['bytes'] and sha(path)==r['sha256'],'wrong source '+str(path))
        yield path.resolve(),r
def batch(jobs,func,n):
    with concurrent.futures.ThreadPoolExecutor(n) as pool:list(pool.map(func,jobs))
def receipt(folder,name,data):
    with (folder/(name+'.json')).open('x') as f:
        print(json.dumps(data,ensure_ascii=False,indent=2),file=f)
    print(json.dumps(data,ensure_ascii=False),flush=True)

