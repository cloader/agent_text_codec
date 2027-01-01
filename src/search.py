#!/usr/bin/env python3
"""Search one full file. Keep the smallest verified program. Receipts stay local.
Usage: python3 search.py INPUT LOCAL_DIRECTORY [--plan PLAN] [--offline]
"""
from __future__ import annotations
import argparse,concurrent.futures,filecmp,hashlib,json,os,shutil,sys,tempfile,time,subprocess
from pathlib import Path
from framing import HERE,need,digest,manifest,write_json,open_checked
from forge import Model,FOCUS
from roles import inspect_text
from plans import automatic,wrap_hints,diverse_pairs

CLI=HERE/'kpa_file.py'
def measure(cmd,where):
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        t=time.monotonic()
        p=subprocess.Popen(cmd,cwd=where,stdout=out,stderr=err,start_new_session=True)
        _,status,res=os.wait4(p.pid,0)
        elapsed=time.monotonic()-t
        p.returncode=os.waitstatus_to_exitcode(status)
        if p.returncode:
            err.seek(0)
            raise RuntimeError('command failed (%d): '%p.returncode+err.read().decode(errors='replace')[-1500:])
        out.seek(0)
        answer=json.loads(out.read())
    return answer,dict(seconds=round(elapsed,4),cpu_s=round(res.ru_utime+res.ru_stime,4),rss_kib=res.ru_maxrss)
def command(*args):return [sys.executable,'-B',str(CLI),*map(str,args)]
def fields(pre,stats):return {pre+'_'+k:v for k,v in stats.items()}
def ident(recipe,model):
    need(recipe.isascii() and recipe.isalpha() and len(recipe)<30,'recipe name')
    return recipe+'--'+model.label()
def check_item(src,reference,row,archive):
    need(row['sha256']==reference and row['original_bytes']==src.stat().st_size,'wrong input')
    need(row['compressed_bytes']==archive.stat().st_size==sum(row['parts'].values())
         and row['archive_sha256']==digest(archive),'wrong archive')
def local_source(src,folder):
    size=src.stat().st_size
    need(400000<size<=192<<20,'short and oversize inputs excluded')
    h=digest(src)
    signature=folder/'source.json'
    if signature.exists():
        info=manifest(signature)
        need(info['sha256']==h and info['bytes']==size,'source changed')
    else:
        info=inspect_text(src)
        info.update(sha256=h,file=src.name)
        write_json(signature,info)
    return info

class Case:
    def __init__(self,src,folder,guard=False):
        self.src=Path(src).resolve()
        self.folder=Path(folder).resolve()
        self.folder.mkdir(exist_ok=True,parents=True)
        self.guard=guard
        self.info=local_source(self.src,self.folder)
        self.sha=self.info['sha256']
    def dirs(self,recipe,model):
        name=ident(recipe,model)
        out=self.folder/'full'/name
        out.mkdir(parents=True,exist_ok=True)
        return out,self.folder/'learned'/recipe
    def pilot(self,recipe,model,count,offset=0,check=False):
        key=ident(recipe,model)+'--'+str(offset)+'-'+str(count)+('-d' if check else '')
        root=self.folder/'pilots'
        root.mkdir(exist_ok=True)
        done=root/(key+'.json')
        if done.exists():return manifest(done)
        args=command('pilot',self.src,'--recipe',recipe,'--model',model.label(),
                     '--count',count,'--offset',offset,'--cache',self.folder/'learned'/recipe)
        if check:args.append('--check')
        data,resource=measure(args,root)
        info={**data,**fields('screen',resource)}
        write_json(done,info)
        return info
    def compress(self,recipe,model):
        out,cache=self.dirs(recipe,model)
        arc=out/'archive.kolm'
        flag=out/'encoded.json'
        if flag.exists():
            rec=manifest(flag)
            check_item(self.src,self.sha,rec,arc)
            return rec
        if arc.exists():
            # An interrupted process may have atomically committed the archive
            # but not its elapsed time. Verify the sources before accepting it.
            result=open_checked(arc)[0]
            need(result['model']==model.label() and result['sha256']==self.sha,'unmatched prior artifact')
            result.update(recipe=recipe,archive_sha256=digest(arc),interrupted=True)
            data={k:None for k in ('seconds','cpu_s','rss_kib')}
        else:
            args=command('compress',self.src,arc,'--recipe',recipe,'--model',model.label(),'--cache',cache)
            result,data=measure(args,out)
        rec={**result,**fields('encode',data)}
        check_item(self.src,self.sha,rec,arc)
        write_json(flag,rec)
        return rec
    def verify(self,recipe,model):
        out,_=self.dirs(recipe,model)
        arc=out/'archive.kolm'
        flag=out/'verified.json'
        if flag.exists():
            rec=manifest(flag)
            check_item(self.src,self.sha,rec,arc)
            need(rec['verified'] and (not self.guard or rec['offline']),'incompatible receipt')
            return rec
        rec=self.compress(recipe,model)
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/'restored'
            args=command('decompress',arc,dest)
            if self.guard:args.append('--offline')
            readback,resource=measure(args,td)
            need(readback['parts']==rec['parts'] and readback['sha256']==self.sha,'unmatched report')
            need(dest.stat().st_size==self.src.stat().st_size and digest(dest)==self.sha
                 and filecmp.cmp(dest,self.src,shallow=False),'full verification failed')
        row={**rec,**fields('decode',resource), 'offline':self.guard,'verified':True}
        write_json(flag,row)
        return row
    def accept(self,rec):
        import fcntl
        with (self.folder/'.selection.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            return self._accept(rec)
    def _accept(self,rec):
        model=Model.parse(rec['model'])
        out,_=self.dirs(rec['recipe'],model)
        arc=out/'archive.kolm'
        need(rec['verified'],'unverified candidate')
        check_item(self.src,self.sha,rec,arc)
        # Keep the receipt as the index. Each usable candidate remains immutable.
        current=self.folder/'best.json'
        if current.exists():
            old=manifest(current)
            need(old['verified'] and old['sha256']==self.sha,'stale best')
            if old['compressed_bytes']<=rec['compressed_bytes']:return False
        with tempfile.TemporaryDirectory(dir=self.folder) as td:
            x=Path(td)/'new'
            write_json(x,rec)
            x.replace(current)
        return True
    def export(self,dest):
        rec=manifest(self.folder/'best.json')
        src=self.dirs(rec['recipe'],Model.parse(rec['model']))[0]/'archive.kolm'
        check_item(self.src,self.sha,rec,src)
        with src.open('rb') as f,Path(dest).open('xb') as out:shutil.copyfileobj(f,out)
        need(digest(dest)==rec['archive_sha256'],'export mismatch')
    def attempt(self,recipe,model):
        value=self.verify(recipe,model)
        self.accept(value)
        return value

def pairs(items):
    keys=[]
    for recipe,m in items:
        if isinstance(m,str):m=Model.parse(m)
        pair=(recipe,m)
        if pair not in keys:keys.append(pair)
    return keys
def search(case,plan,seconds=0):
    """A soft wall budget: finish an active trial, never start another after expiry."""
    start=time.monotonic()
    def may_run():return not seconds or time.monotonic()-start<seconds
    def event(step,name,ok=True):
        print(json.dumps(dict(stage=step,trial=name,ok=ok),ensure_ascii=False),flush=True)
    failures=case.folder/'failures.jsonl'
    def attempt(stage,pair,fn):
        label=ident(*pair)
        try:
            data=fn(*pair)
            event(stage,label)
            return data
        except Exception as e:
            with failures.open('a') as f:
                print(json.dumps(dict(stage=stage,trial=label,error=repr(e)),ensure_ascii=False),file=f)
            event(stage,label,False)
    full={}
    def finish(pair):
        if pair in full:return full[pair]
        row=attempt('full',pair,case.attempt)
        if row:full[pair]=row['compressed_bytes']
        return row
    for pair in pairs(plan['initial']):
        if not may_run() and (case.folder/'best.json').exists():break
        finish(pair)
    costs=[]
    for pair in pairs(plan.get('pilots',[])):
        if not may_run():break
        row=attempt('pilot',pair,lambda r,m:case.pilot(r,m,plan['count']))
        if row:costs.append((row['estimated'],pair))
    costs.sort(key=lambda x:x[0])
    ranking=diverse_pairs(costs,pairs(plan['initial'])) if plan.get('diverse') else [p for _,p in costs]
    chosen=ranking[:plan.get('finalists',1)]
    for pair in pairs(chosen+plan.get('additional',[])):
        if not may_run():break
        finish(pair)
    def screen(batch,start,n):
        results=[]
        for pair in batch:
            if not may_run():return []
            row=attempt('pilot',pair,lambda r,m:case.pilot(r,m,n,start))
            if not row:return []
            results.append(row['estimated'])
        return results
    if may_run() and full and plan.get('further')=='book':
        from plans import book_contexts,book_wider,book_rates
        # Use the same reference predictor for all transformations.
        base=pairs(plan['initial'])[0][1]
        structures=[p for p in full if p[1]==base]
        if structures:
            recipe=min(structures,key=full.get)[0]
            for item in book_contexts(case.info,recipe):
                if not may_run():break
                finish(item)
            for pair in book_wider(min(full,key=full.get)):
                if not may_run():break
                finish(pair)
            for pair in book_rates(min(full,key=full.get)):
                if not may_run():break
                finish(pair)
    if may_run() and full and plan.get('further')=='novel':
        from plans import story_screens,story_finals
        if manifest(case.folder/'best.json')['tokens']>=2020000:
            q=story_screens(pairs(plan['initial'])[0][1])
            values=screen(q,1240000,780000)
            if values:
                for pair in story_finals(q,values):
                    if not may_run():break
                    finish(pair)
    from plans import form_screens,form_finals
    if may_run() and full and plan.get('further') in ('book','novel'):
        eligible=[p for p in full if p[1].base==0 and p[1].extra<1024]
        if eligible:
            origin=min(eligible,key=full.get)
            forms=form_screens(origin)
            if plan['further']=='book':
                for pair in forms[1:]:
                    if not may_run():break
                    finish(pair)
            elif manifest(case.folder/'best.json')['tokens']>=3860000:
                data=screen(forms,2700000,1160000)
                if data:
                    for pair in form_finals(forms,data):
                        if not may_run():break
                        finish(pair)
    early_group={}
    if may_run() and plan.get('further')=='corpus' and len(chosen)>=2:
        from plans import extra_screens,combined_screens,corpus_finals
        ref=pairs(plan['initial'])[0]
        first,lex=chosen[:2]
        if (ref in full and first in full and lex in full and first[0]=='native' and
                lex[0]!='native' and manifest(case.folder/'best.json')['tokens']>=7700000):
            trial=extra_screens(case.info,ref[1])
            costs=screen(trial,3200000,1050000)
            if costs:
                method=trial[min(range(1,len(trial)),key=lambda j:costs[j])][1]
                group=combined_screens(case.info,ref[1],first[1],method)
                values=screen(group,6400000,1300000)
                if values:
                    finals=corpus_finals(lex[0],full[ref],full[lex],group,values)
                    for pair in finals:
                        if not may_run():break
                        finish(pair)
                    early_group=full.copy()
                    if may_run() and manifest(case.folder/'best.json')['tokens']>=11100000:
                        from plans import training_screens,trained_finals
                        pool=training_screens(method.extra)
                        metrics=screen(pool,9500000,1600000)
                        if metrics:
                            from plans import modest_finals,bounded_finals,packed_finals
                            wide=trained_finals(finals[0],pool,metrics)
                            nodes=packed_finals(finals[1],pool,metrics)
                            for pair in wide+modest_finals(finals[1],pool,metrics)+bounded_finals(finals[1],pool,metrics)+nodes:
                                if not may_run():break
                                finish(pair)
                            if may_run() and nodes[-1] in full and manifest(case.folder/'best.json')['tokens']>=14900000:
                                proposals=form_screens(nodes[-1])
                                results=screen(proposals,13500000,1400000)
                                larger=[p for p in [finals[0],*wide] if p[1].base==0 and p in full]
                                if results and larger:
                                    for pair in form_finals(proposals,results,[min(larger,key=full.get)]):
                                        if not may_run():break
                                        finish(pair)
    if may_run() and full and plan.get('further')=='corpus':
        from plans import copy_candidates,fuse_best
        base=pairs(plan['initial'])[0][1]
        if ('native',base) in full:
            for pair in copy_candidates(base):
                if not may_run():break
                finish(pair)
            final=fuse_best(full,base)
            if early_group:
                early_group.update((p,full[p])for p in copy_candidates(base) if p in full)
                final=fuse_best(early_group,base)+final
            for pair in pairs(final):
                if not may_run():break
                finish(pair)
    need((case.folder/'best.json').exists(),'no verified candidate')
    return manifest(case.folder/'best.json')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('folder',type=Path)
    p.add_argument('--offline',action='store_true')
    how=p.add_mutually_exclusive_group()
    how.add_argument('--plan',type=Path)
    how.add_argument('--deep',action='store_true',help='test extra layout or corpus-specific combinations')
    p.add_argument('--output',type=Path)
    p.add_argument('--minutes',type=float,default=0,help='soft limit. Zero runs the full plan')
    a=p.parse_args()
    need(a.minutes>=0,'invalid duration')
    case=Case(a.input,a.folder,a.offline)
    plan=manifest(a.plan) if a.plan else automatic(case.info,wrap_hints(case.src),a.deep)
    result=search(case,plan,a.minutes*60)
    if a.output:case.export(a.output)
    print('Verified. Local result is in best.json.')
if __name__=='__main__':main()
