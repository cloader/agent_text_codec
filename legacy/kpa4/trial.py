"""Execute public entry points with a separate decoder directory. No training files at decode."""
from measure import *
def extract_decoder(root,arc,folder):
    for name in ('decode.py','engine.cpp'):
        shutil.copyfile(root/name,folder/name)
def trial(src,dest,extra=(),root=ROOT,role='KPA4',prior=None):
    digest=sha(src)
    if prior is None:
        out,es,em=run([sys.executable,'-B',root/'encode.py',src,dest,*extra])
        row=json.loads(out)
        check(row['sha256']==digest and row['compressed_bytes']==dest.stat().st_size==sum(row['parts'].values()) and row['archive_sha256']==sha(dest),'archive')
        row.update(encode_seconds=es,encode_rss_kib=em)
    else:
        row=dict(prior)
        check(row['sha256']==digest and row['compressed_bytes']==dest.stat().st_size and row['archive_sha256']==sha(dest),'previous archive')
        row.pop('encode_seconds',None);row.pop('encode_rss_kib',None)
    with tempfile.TemporaryDirectory() as td:
        t=Path(td)
        extract_decoder(root,dest,t)
        out,ds,dm=run([sys.executable,'-I','-S',t/'decode.py',dest.resolve(),t/'output'],cwd=t)
        check(json.loads(out)['sha256']==digest,'decoder report')
        verify(src,t/'output',digest)
    row.update(algorithm=role,file=src.name,decode_seconds=ds,decode_rss_kib=dm,verified=True)
    return row
if __name__=='__main__':
    print(json.dumps(trial(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:])))

