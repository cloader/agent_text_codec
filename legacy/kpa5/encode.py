#!/usr/bin/env python3
"""KPA5. Encode plain UTF-8 or reversibly mapped GB18030 text."""
import argparse,bz2,hashlib,json,re,struct,zlib
from pathlib import Path
from model import HERE,need,put,sha

def numeric(raw):
    """Infer a fixed-width decimal progression separated by a repeating byte string."""
    if len(raw)>8<<20:return
    it=re.finditer(rb'[0-9]+',raw)
    first,second=next(it,None),next(it,None)
    if not second:return
    w=len(first[0])
    if not 1<=w<=18 or len(second[0])!=w:return
    start=int(first[0]);step=int(second[0])-start
    pre=raw[:first.start()];gap=raw[first.end():second.start()]
    count=2;end=second.end()
    for number in it:
        if count>=65536 or len(number[0])!=w or raw[end:number.start()]!=gap or int(number[0])!=start+count*step:return
        end=number.end();count+=1
    if count<3:return
    code=zlib.compress((HERE/'repeat.py').read_bytes(),9)
    body=pre+gap+raw[end:]
    head=struct.pack('<4sH32sIIIqqI',b'K5RT',len(code),sha(raw),len(pre),len(gap),w,start,step,count)
    return head+code+body,dict(header=len(head),python_z=len(code),native_z=0,dictionary_z=len(body),payload=0)

def page(raw):
    """Literal-only fallback for very short inputs."""
    need(len(raw)<=65536,'page limit')
    code=zlib.compress((HERE/'page.py').read_bytes(),9)
    payload=bz2.compress(raw,9)
    head=struct.pack('<4sH32sI',b'K5LP',len(code),sha(raw),zlib.crc32(payload))
    return head+code+payload,dict(header=len(head),python_z=len(code),native_z=0,dictionary_z=0,payload=len(payload))

def encode(src,dst,profile='auto'):
    need(not dst.exists(),'output exists')
    size=src.stat().st_size
    need(size<=192<<20,'input too large')
    if profile=='auto' and size>8<<20:profile='model'
    if profile!='model':
        raw=src.read_bytes()
        try:
            text=raw.decode('utf8');enc=0
        except UnicodeDecodeError:
            text=raw.decode('gb18030');enc=1
            need(text.encode('gb18030')==raw,'lossy mapping')
        need(len(text)<=64000000,'input cap')
        if profile=='auto':
            template=numeric(raw)
            if template and (size>65536 or len(template[0])<len(page(raw)[0])):profile='repeat'
            elif size<=32768:profile='page'
            elif size<=400000 and len(set(text))<=65535:profile='micro'
            else:profile='model'
    if profile=='model':
        from large import compress
        limit=min(4500,size//5600)
        r=compress(src,dst,limit,2 if limit>=4000 else 1,0,10,'left',2)
        r['parts']['native_z']=r['parts'].pop('cpp_z')
        return dict(profile=profile,**r)
    if profile=='repeat':
        result=numeric(raw)
        need(result,'no regular decimal template found')
        archive,parts=result
    elif profile=='page':archive,parts=page(raw)
    elif profile=='micro':
        from micro_encode import build
        archive,parts=build(raw,text,enc,4)
    else:raise ValueError(profile)
    need(len(archive)==sum(parts.values()),'accounting')
    put(dst,archive)
    return dict(profile=profile,encoding=['utf-8','gb18030'][enc],original_bytes=size,
                sha256=sha(raw).hex(),compressed_bytes=len(archive),archive_sha256=sha(archive).hex(),parts=parts)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--profile',choices=['auto','model','micro','repeat','page'],default='auto')
    a=p.parse_args()
    print(json.dumps(encode(a.input,a.output,a.profile)))
