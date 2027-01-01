#!/usr/bin/env python3
"""Exercise all four command-line profiles and ensure failures do not overwrite files."""
from pathlib import Path
import json,hashlib,subprocess,sys,tempfile
from recover import extract
root=Path(__file__).resolve().parent

def cli(program,*args,fail=False):
    p=subprocess.run([sys.executable,'-B',root/program,*args],capture_output=True)
    if (p.returncode==0)==fail:raise RuntimeError([program,args,p.returncode,p.stderr[-800:]])
    return p.stdout
def expect(ok):
    if not ok:raise RuntimeError('test failed')
samples=[
    ('page',b''),('page','一'.encode()),('page',b'\xef\xbb\xbf\r\n\t\x00\n'),('page','简体原样'.encode('gb18030')),
    ('page',b'A'*32768),('repeat',b'\r\n'.join(b'line=%06d!'%v for v in range(999,0,-1))),
    ('micro',b'z'*32769),('micro',('甲🐱𠀀\r\n乙'*4500).encode()),('micro',('乙\t汉字\r\n'*5000).encode('gb18030')),
    ('micro',b'XY'*200000),('model',('甲乙\n丙'*40500+'𠀀😀甲\r\n').encode()),('model',b'A'*400001)]
for i,(profile,raw) in enumerate(samples):
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp);src=t/'in';arc=t/'archive';out=t/'out'
        src.write_bytes(raw)
        r=json.loads(cli('encode.py',src,arc))
        data=arc.read_bytes()
        expect(r['profile']==profile and sum(r['parts'].values())==len(data) and r['sha256']==hashlib.sha256(raw).hexdigest())
        cli('decode.py',arc,out)
        expect(out.read_bytes()==raw)
        cli('encode.py',src,arc,fail=True)
        cli('decode.py',arc,out,fail=True)
        expect(out.read_bytes()==raw and arc.read_bytes()==data)
        out.unlink()
        entry=extract(arc,t/'fresh')
        subprocess.run([sys.executable,'-I','-S',entry,arc,out],check=True,cwd=t,stdout=subprocess.PIPE)
        expect(out.read_bytes()==raw);out.unlink()
        for bad in [data[:3],data[:-1],data[:-1]+bytes([data[-1]^1]),data+b'X']:
            arc.write_bytes(bad)
            cli('decode.py',arc,out,fail=True)
            expect(not out.exists())
        k=r['parts']['header']+2
        arc.write_bytes(data[:k]+bytes([data[k]^4])+data[k+1:])
        try:extract(arc,t/'bad')
        except (ValueError, __import__('zlib').error):pass
        else:raise RuntimeError('untrusted decoder was accepted')
        expect(not (t/'bad').exists())
        print('PASS',i,profile,len(raw),flush=True)
