#!/usr/bin/env python3
"""Check exact measurements, header fields and recovery of both source files. No embedded code is run."""
from pathlib import Path
import sys,struct,json,hashlib,zlib,subprocess,tempfile
R=Path(__file__).resolve().parent
H=struct.Struct('<4sBBIIIIII32s32s')
def check(ok,reason):
    if not ok:raise ValueError(reason)
def sha(b):return hashlib.sha256(b).hexdigest()
def audit(archive,row):
    content=archive.read_bytes()
    magic,mode,enc,size,n,p,c,d,k,digest,body=H.unpack_from(content)
    check(magic==b'KPA4' and mode==7 and enc==int(row['encoding']=='gb18030'),'format')
    check(len(content)==H.size+p+c+d+k==row['compressed_bytes'] and sha(content)==row['archive_sha256'],'archive')
    check(row['parts']==dict(header=H.size,python_z=p,cpp_z=c,dictionary_z=d,payload=k),'accounting')
    check(sha(content[H.size:])==body.hex() and digest.hex()==row['sha256'] and size==row['original_bytes'] and n==row['tokens'],'header')
    dic=zlib.decompress(content[H.size+p+c:H.size+p+c+d])
    a=struct.unpack_from('<I',dic)[0]
    check(a==row['alphabet'] and sum(1<<(16-b) for b in dic[4:4+a])==65536,'tree')
    cursor=4+a;words=0
    for _ in range(a):
        length=dic[cursor];cursor+=1
        token=dic[cursor:cursor+length].decode()
        check(0<len(token)<=16,'token')
        words+=int(len(token)>1);cursor+=length
    check(words==row['phrases'] and cursor==len(dic),'lexicon')
    with tempfile.TemporaryDirectory() as t:
        fresh=Path(t)/'decoder'
        subprocess.run([sys.executable,'-B',R/'recover.py',archive,fresh],check=True,stdout=subprocess.DEVNULL)
        for name in ['decode.py','engine.cpp']:
            check((fresh/name).read_bytes()==(R/name).read_bytes(),name)
    print('PASS',archive.name,len(content),row['archive_sha256'])
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path,nargs='?',default=R.parents[1]/'samples/archives/kpa4')
    p.add_argument('--individual',action='store_true',help='use fresh per-file JSON receipts in archive folder')
    a=p.parse_args()
    if a.individual:
        for path in sorted(a.folder.glob('*.kpa4')):
            audit(path,json.loads(path.with_suffix('.json').read_text()))
    else:
        for r in json.loads((R.parents[1]/'experiments/kpa4.json').read_text()):
            audit(a.folder/Path(r['file']).with_suffix('.kpa4'),r)
