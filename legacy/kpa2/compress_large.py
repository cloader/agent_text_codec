#!/usr/bin/env python3
"""Create KPB2, shared decoder source plus independently verified 8 MiB UTF-8 blocks."""
import argparse,hashlib,json,os,struct,tempfile,time,zlib
from pathlib import Path
import codec2 as k,decode2 as d,decode_large as dl
CHUNK=8*1024*1024
ROOT=Path(__file__).resolve().parent
def chunks(f):
    tail=b""
    while True:
        data=tail+f.read(CHUNK-len(tail))
        if not data:break
        tail=b""
        try:data.decode("utf-8")
        except UnicodeDecodeError as e:
            if e.reason!="unexpected end of data" or e.end!=len(data):raise
            tail=data[e.start:];data=data[:e.start]
        if not data:raise ValueError("invalid trailing UTF-8")
        yield data
def create(src,out,order=4,variant=1):
    if out.exists():raise FileExistsError("output exists")
    w=zlib.compress((ROOT/"decode_large.py").read_bytes(),9)
    py=zlib.compress((ROOT/"decode2.py").read_bytes(),9)
    cpp=zlib.compress((ROOT/"decode2.cpp").read_bytes(),9)
    h=hashlib.sha256();total=count=0
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td);exe=k.compile_at(tmp);dec=d.compile_at(tmp)
        with src.open("rb") as f,tempfile.NamedTemporaryFile(dir=out.parent,prefix=".kpb2-compress-",delete=False) as g:
            temp=Path(g.name)
            try:
                g.write(b"\x00"*dl.H.size);g.write(w+py+cpp)
                for b in chunks(f):
                    h.update(b);total+=len(b);count+=1
                    arc,stats=k.compress(b,exe,tmp,[(order,variant)],dec)
                    hdr=arc[:d.HEADER.size];fields=d.HEADER.unpack(hdr)
                    assert fields[7]==len(py) and fields[8]==len(cpp)
                    compact=hdr+arc[d.HEADER.size+len(py)+len(cpp):]
                    g.write(dl.LEN.pack(len(compact)));g.write(compact)
                    print("encode block",count,total,len(compact),flush=True)
                if not count:raise ValueError("empty input")
                g.seek(0);g.write(dl.H.pack(b"KPB2",total,h.digest(),count,len(w),len(py),len(cpp)))
                g.flush();os.fsync(g.fileno());g.close()
                os.link(temp,out);temp.unlink()
            except BaseException:
                temp.unlink(missing_ok=True);raise
    return dict(source_bytes=total,sha256=h.hexdigest(),blocks=count,archive_bytes=out.stat().st_size,shared_source_bytes=len(w)+len(py)+len(cpp),order=order,variant=variant)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("input",type=Path);p.add_argument("output",type=Path);p.add_argument("--order",type=int,choices=range(5),default=4);p.add_argument("--variant",type=int,choices=range(3),default=1)
    a=p.parse_args();print(json.dumps(create(a.input,a.output,a.order,a.variant)),flush=True)
if __name__=="__main__":main()
