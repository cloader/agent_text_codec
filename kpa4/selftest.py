#!/usr/bin/env python3
"""CLI round trips, archive-only source recovery and negative tests."""
import tempfile,sys,subprocess,hashlib,json,struct,zlib
from pathlib import Path
R=Path(__file__).resolve().parent
def execute(*cmd,ok=True):
    p=subprocess.run([sys.executable,'-B',*cmd],capture_output=True)
    if bool(p.returncode)==ok:raise RuntimeError(str(cmd)+'\n'+p.stderr.decode())
    return p.stdout
cases=[
 ('empty',b''),('zero',b'\0'*12000),('mono','雪'.encode()*14000),
 ('unicode',('\ufeffA\r\n汉字　字é𝄞👩🏾\u200d💻e\u0301\n9\u0000'+chr(0x10ffff)).encode()*67),
 ('gb','测试中文GB18030。\r\n𠮷'.encode('gb18030')*200),
 ('many', ''.join(chr(i) for i in range(7000,30000)).encode()),
 ('match',('龙123舟\nABC123西风→'*2048+'风'+'龙123舟\nABC123西风→'*2048).encode())]
with tempfile.TemporaryDirectory() as folder:
    t=Path(folder)
    for key,data in cases:
        s=t/key;s.write_bytes(data)
        a=t/(key+'.kpa4');o=t/(key+'.txt')
        meta=json.loads(execute(R/'encode.py',s,a))
        execute(R/'decode.py',a,o)
        if o.read_bytes()!=data or sum(meta['parts'].values())!=a.stat().st_size:raise ValueError(key)
        print('PASS roundtrip',key,len(data),meta['compressed_bytes'],flush=True)
        if key in ('gb','unicode'):
            local=t/(key+'.src')
            decoder=execute(R/'recover.py',a,local).decode().strip()
            execute(local/decoder,a,local/'restored')
            if (local/'restored').read_bytes()!=data:raise ValueError('bootstrap')
            print('PASS recovered decoder',decoder,flush=True)
    before=a.read_bytes()
    execute(R/'encode.py',s,a,ok=False)
    execute(R/'decode.py',a,o,ok=False)
    if a.read_bytes()!=before or o.read_bytes()!=data:raise RuntimeError('overwrite')
    print('PASS overwrite protection')
    s.write_bytes(b'\xff')
    execute(R/'encode.py',s,t/'bad-input',ok=False)
    print('PASS invalid text rejected')
    header=struct.Struct('<4sBBIIIIII32s32s')
    fields=list(header.unpack_from(before))
    original=before[header.size:]
    rep=zlib.compress(b'not this release')
    body=rep+original[fields[5]:]
    fields[5]=len(rep);fields[-1]=hashlib.sha256(body).digest()
    for name,damaged in [('truncated',before[:-1]),('extra',before+b'!'),
            ('flipped',before[:-1]+bytes([before[-1]^64])),('untrusted',header.pack(*fields)+body)]:
        a.write_bytes(damaged)
        execute(R/'decode.py',a,t/'bad-out',ok=False)
        if (t/'bad-out').exists():raise RuntimeError('damaged archive accepted')
        if name=='untrusted':execute(R/'recover.py',a,t/'bad-src',ok=False)
        print('PASS rejected',name)

