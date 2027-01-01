#!/usr/bin/env python3
"""Low-level unit tests over token arrays. No training or benchmark corpus required."""
from __future__ import annotations
from pathlib import Path
import array,hashlib,os,random,struct,subprocess,tempfile
import sys
SRC = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))
from forge import Model,core
from framing import HEADER,FLAGS,need,program,perm_check
def flatten_tree():
    paths=[1,1]
    for i in range(1,16):
        paths=[i+1,i+1]+paths[1:]
    return bytes(paths)
def tokens(m):
    rng=random.Random(1977)
    symbols=[0,1,m-1,0,1,m-1,0]
    for i in range(41000):
        if i%640<150 and i>640:symbols.append(symbols[-635])
        else:symbols.append(rng.choice([0,0,1,m-1,rng.randrange(m)]))
    return symbols
def run(model,level,asan=False):
    with tempfile.TemporaryDirectory() as temporary:
        tmp=Path(temporary)
        lengths=flatten_tree()
        m=len(lengths)
        data=tokens(m)
        points=array.array('I',[0x4f60,0x300d,10,48,57,97,65,32,0x10ffff,0]+[0x4e00]*7)
        tags=bytes([1,3,6,7,7,9,9,0,16,21,15,63,8,3,2,10,4])
        head=struct.pack('<I',m)+lengths+points.tobytes()+(tags if model.focus else b'')
        if model.extra>>10:
            from spelling import sides
            head+=sides([chr(x) if j<10 else chr(points[j-10])+chr(x) for j,x in enumerate(points)])
        payload=array.array('H',data).tobytes()
        def build(decoder):
            code=core(model,m,decoder)
            flags=FLAGS.split()
            if decoder and level:flags=[p for p in flags if not p.startswith('-march=')]+['-mno-avx512f']
            if asan:flags+=['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-fno-sanitize-recover=all']
            dest=tmp/('read' if decoder else 'write')
            subprocess.run(['g++',*flags,'-x','c++','-','-o',dest],input=code.encode(),check=True)
            return dest
        enc=build(False)
        dec=build(True)
        env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0')
        stream=subprocess.check_output([enc,'e',str(len(data)),'7'],input=head+payload,env=env)
        decoded=subprocess.check_output([dec,str(len(data))],input=head+stream,env=env)
        need(decoded==payload,'different binary outputs')
        short=subprocess.run([dec,str(len(data))],input=head+stream[:-1],stdout=subprocess.DEVNULL,env=env)
        need(short.returncode!=0,'accepted truncated arithmetic stream')
        print('OK',model.label(),'cross-AVX2' if level else 'native','ASan/UBSan' if asan else 'optimized',flush=True)
def tests():
    need(HEADER.size==50,'KOLM header width')
    for i in range(7):
        code=program([0,256,8,0,1,3,0,0,i,20000,1000000,1,10000,int(bool(i))*100,30000,400])
        compile(code.decode(),'archive.py','exec')
    for m in ['0-128-8-0-0-0-1-0','1-1111-8-1-2-1-0-0','0-192-4-1-3-0-1-2','0-192-4-1-3-8-0-3']:
        try:Model.parse(m)
        except ValueError:continue
        raise AssertionError('accepted an invalid profile')
    from framing import squash
    for mode in (1,2,3,4,5,6):
        valid=struct.pack('<IB',2,1) if mode%3==1 else squash(array.array('I',[1,4294967295 if not mode%3 else 0]).tobytes())
        perm_check(valid,mode)
        bad=struct.pack('<IB',2,3) if mode%3==1 else squash(bytes(8))
        try:perm_check(bad,mode)
        except ValueError:continue
        raise AssertionError('accepted a malformed ordering')
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sanitize',action='store_true')
    p.add_argument('--cross',action='store_true',help='also decode with only AVX2')
    p.add_argument('--models',nargs='+',default=['0-256-8-0-1-3-0-20','1-192-4-1-3-2-2-55','2-288-6-2-5-5-3-12','3-160-3-4-4-4-1-24'])
    args=p.parse_args()
    tests()
    for line in args.models:run(Model.parse(line),args.cross,args.sanitize)
