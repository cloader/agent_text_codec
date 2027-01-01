#!/usr/bin/env python3
"""Check reversible layout and reference strategies on the seven shipped original books.
Only local constant decoder segments from framing.py are executed here.
These are format tests, not measurements of archive size.
"""
from __future__ import annotations
import io,struct,hashlib,json
from pathlib import Path
import sys
SRC = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))
from layout import MODE,REFS,fit,reuse
from framing import FIXED,VARIABLE,REF_HEAD,REF_TAIL,unpack,perm_check,need,squash
HERE=Path(__file__).resolve().parent
def layouts(original):
    trials=0
    for style in MODE:
        compact,aux,scheme=fit(original,style)
        if not scheme:
            need(compact==original and not aux,'layout fallback')
            continue
        perm_check(aux,scheme)
        q=iter(unpack(aux,16<<20))
        scope=dict(y=compact.encode(),W=next(q),Q=q)
        exec((FIXED if scheme==16 else VARIABLE).replace('@ENC@','utf8'),scope)
        need(scope['y']==original.encode() and next(q,None)is None,'layout mismatch')
        trials+=1
    return trials
def references(original):
    trials=0
    for style in REFS:
        compact,aux=reuse(original,style)
        if not aux:
            need(compact==original,'reference fallback')
            continue
        perm_check(aux,64)
        r=io.BytesIO(aux).read
        scope=dict(y=compact.encode(),r=r,z=lambda n:unpack(r(n),16<<20),J=len(aux),h=struct)
        exec((REF_HEAD+REF_TAIL).replace('@ENC@','utf8'),scope)
        need(scope['y']==original.encode() and scope['J']==0 and not r(1),'failed references')
        trials+=1
    return trials
def errors():
    # Gap zero at the start cannot refer to a prior segment.
    bad=squash(bytes(1)+struct.pack('<IIHH',0,1,0,0))
    rows=[(b'abc',64),(len(bad).to_bytes(4,'little')+bad,64),(squash(bytes([35,7])),16),
          (squash(bytes([20,6])),32),(b'',128)]
    for aux,scheme in rows:
        try:perm_check(aux,scheme)
        except ValueError:pass
        else:raise AssertionError('invalid layout accepted')
def main():
    files=json.loads((SRC.parent/'samples/manifest.json').read_text())
    files=[q for q in files if q['bytes']>400000]
    n=m=0
    for record in files:
        b=(SRC.parent/'samples'/record['file']).read_bytes()
        need(len(b)==record['bytes']>400000 and hashlib.sha256(b).hexdigest()==record['sha256'],'bad source')
        s=b.decode()
        n+=layouts(s);m+=references(s)
    errors()
    print('Verified',len(files),'books,',n,'reflow tables and',m,'copy tables. Invalid metadata rejected.')
if __name__=='__main__':main()
