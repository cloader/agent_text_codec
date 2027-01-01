"""Encoder for a single learned recipe. Search code is absent from each archive."""
from __future__ import annotations
from pathlib import Path
import time,sys,tempfile,subprocess,os
from framing import need,manifest,digest,FLAGS,atomic,squash,pack,hashbytes
from forge import Model,core
from source import prepare
from roles import classes
def native_encode(folder,meta,model,span=None,verify_excerpt=False):
    root=Path(folder)
    alphabet=meta['alphabet']
    role=classes(root,meta,model.focus)
    head=(root/'head').read_bytes()+role
    if model.extra>>10:
        from roles import labels
        from spelling import sides
        entries,_=labels((root/'book').read_bytes(),meta['permutation_bytes'])
        head+=sides(entries)
    cpp=core(model,alphabet,decoder=True).encode('utf8')
    n=meta['tokens'];start=0
    if span is not None:
        start,count=span
        need(0<=start<n and count>=1,'invalid pilot window')
        n=min(count,n-start)
    with tempfile.TemporaryDirectory() as d:
        engine=Path(d)/'encoder'
        unit=core(model,alphabet).encode()
        subprocess.run(['g++',*FLAGS.split(),'-x','c++','-','-o',engine],input=unit,check=True)
        with (root/'tokens').open('rb') as t,tempfile.TemporaryFile() as src:
            src.write(head)
            t.seek(2*start);remaining=n*2
            while remaining:
                x=t.read(min(remaining,1<<20));need(x,'truncated token stream')
                src.write(x);remaining-=len(x)
            src.seek(0)
            payload=subprocess.check_output([engine,'e',str(n),'7'],stdin=src)
        if verify_excerpt:
            decoder=Path(d)/'decode'
            subprocess.run(['g++',*FLAGS.split(),'-x','c++','-','-o',decoder],input=cpp,check=True)
            test=subprocess.check_output([decoder,str(n)],input=head+payload)
            with (root/'tokens').open('rb') as t:
                t.seek(start*2);need(t.read(n*2)==test,'invalid trial')
    return cpp,squash(role) if role else b'',payload,n
def encode(path,target,variant,model,cache=None,window=None,check=False):
    path,target=Path(path),Path(target)
    if window is None:need(not os.path.lexists(target),'destination exists')
    with tempfile.TemporaryDirectory() as td:
        directory=Path(cache) if cache else Path(td)
        before=time.monotonic()
        meta=prepare(path,directory,variant)
        setup=time.monotonic()-before
        source,role,stream,n=native_encode(directory,meta,model,window,check)
        data,parts=pack(meta,model,source,(directory/'book').read_bytes(),role,stream)
        if window is not None:
            # This is a cost heuristic only. No incomplete input can leave a pilot as an archive.
            return dict(recipe=variant,model=model.label(),tokens=n,offset=window[0],full_tokens=meta['tokens'],
                        estimated=round(sum(parts.values())-len(stream)+len(stream)*meta['tokens']/n,2),
                        payload=len(stream),fixed=sum(parts.values())-len(stream),excerpt_checked=bool(check))
        need(n==meta['tokens'] and meta['sha256']==digest(path),'source changed')
        atomic(target,data)
        return dict(recipe=variant,model=model.label(),tokens=n,alphabet=meta['alphabet'],order=meta['order_mode'],
                    phrases=meta['phrases'],original_bytes=meta['bytes'],sha256=meta['sha256'],parts=parts,
                    archive_sha256=hashbytes(data).hex(),compressed_bytes=len(data),setup_seconds=round(setup,4))
