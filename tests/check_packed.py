#!/usr/bin/env python3
"""Check equal arithmetic streams for the 12-byte and the 8-byte Patricia node.
This is an implementation test, never part of a reported text compression score.
"""
import array,random,struct,subprocess,tempfile
from pathlib import Path
import sys
SRC = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))
from forge import Model,core
from framing import FLAGS,need
def samples(m,count):
    head=struct.pack('<I',m)+bytes([(m-1).bit_length()])*m+array.array('I',[0x4e00+j for j in range(m)]).tobytes()
    rng=random.Random(31337)
    for t in range(4):
        v=array.array('H')
        for k in range(count):
            symbol=rng.randrange(m)
            if t==1 and k>512 and k%510<262:symbol=v[k-463]
            if t==2 and rng.randrange(5):symbol=rng.randrange(7)
            if t==3:symbol=(symbol&15) | ((k//4500)%(m//16)<<4)
            v.append(symbol)
        yield head+v.tobytes()
def main():
    m=2048;n=165000
    raw=list(samples(m,n))
    with tempfile.TemporaryDirectory() as d:
        for limit in (23000000,73013,293):
            streams=[]
            for version in (5,6):
                exe=Path(d)/'encoder'
                text=core(Model(0,128,3,12,0,0,version,4),m)
                # Reduce the cap to force saturation and make displacement common.
                text=text.replace('23000000',str(limit)).replace('lg(n)+1,15,25','lg(n)-4,8,25')
                need(str(limit) in text,'unpatched test cap')
                subprocess.run(['g++',*FLAGS.split(),'-x','c++','-','-o',exe],input=text.encode(),check=True)
                streams.append([subprocess.check_output([exe,'e',str(n),'7'],input=r)for r in raw])
            need(streams[0]==streams[1],'arithmetic stream mismatch between node layouts')
            print('Equal arithmetic bytes at cap',limit,'across',len(raw),'symbol patterns',flush=True)
if __name__=='__main__':main()
