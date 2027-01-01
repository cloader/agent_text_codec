#!/usr/bin/env python3
"""Check fixed-revision TXT lengths offline. Download fixed revisions only with --fetch."""
import argparse,hashlib,json,os,shutil,tempfile,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
TARGET=110<<20
def fetch_url(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'KPA9 corpus reproduction'}),timeout=240)
def records(meta,folder,local):
    if meta['dataset']=='wiki_zh':
        import pyarrow.parquet as pq
        src=local or folder/'part.parquet'
        if not local:
            with fetch_url(meta['source']) as r,src.open('xb') as f:shutil.copyfileobj(r,f)
        for batch in pq.ParquetFile(src).iter_batches(batch_size=1000,columns=['text']):
            yield from batch.column(0).to_pylist()
    else:
        with fetch_url(meta['source']) as r:
            for line in r:yield json.loads(line)['content']
def check(path,meta):
    if path.stat().st_size!=meta['bytes']:raise ValueError(f'wrong length {path}')
    print(meta['dataset'],meta['bytes'],'bytes')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('--manifest',type=Path,help='write fresh SHA-256 measurements to a new local JSON file')
    p.add_argument('--expected',type=Path,help='verify against a trusted, previously saved JSON manifest')
    p.add_argument('--fetch',action='store_true')
    p.add_argument('--wiki-parquet',type=Path,help='export pinned wiki locally')
    p.add_argument('--only',choices=['wiki_zh','news_sports','news_tech'])
    a=p.parse_args()
    if a.fetch or a.wiki_parquet:a.directory.mkdir(exist_ok=True,parents=True)
    if a.manifest and a.manifest.exists():p.error('manifest already exists')
    if a.expected:
        expected={r.get('file') or r['dataset']+'.txt':r for r in json.loads(a.expected.read_text())}
    rows=[]
    for meta in json.loads((ROOT/'sources.json').read_text()):
        k=meta['dataset']
        if a.only and a.only!=k:continue
        path=a.directory/(k+'.txt')
        if path.exists() or not (a.fetch or (a.wiki_parquet and k=='wiki_zh')):
            check(path,meta)
        else:
            with tempfile.TemporaryDirectory(dir=a.directory) as d:
                f=Path(d)/'extract'
                count=0
                with f.open('xb') as w:
                    for s in records(meta,Path(d),a.wiki_parquet):
                        if not isinstance(s,str) or not s.strip():continue
                        w.write((s+'\n\n').encode());count+=1
                        if w.tell()>=TARGET:break
                if count!=meta['records']:raise ValueError('wrong record count')
                check(f,meta)
                os.link(f,path)
        if a.manifest or a.expected:
            with path.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
            if a.expected and (sha!=expected[path.name]['sha256'] or meta['bytes']!=expected[path.name]['bytes']):
                raise ValueError('manifest mismatch: '+path.name)
            rows.append(dict(file=path.name,bytes=meta['bytes'],sha256=sha))
    if a.manifest:
        with a.manifest.open('x') as f:json.dump(rows,f,indent=2)
if __name__=='__main__':main()
