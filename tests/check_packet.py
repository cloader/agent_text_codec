"""CLI invariants tested with an existing complete public long document."""
import os,sys,subprocess,json,struct,tempfile,filecmp,hashlib,argparse
from pathlib import Path
SRC = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))
from framing import HEADER,need,digest
HERE=Path(__file__).resolve().parent
cmd=[sys.executable,'-B',SRC/'kpa_file.py']
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packet',type=Path)
    parser.add_argument('source',type=Path)
    a=parser.parse_args()
    packet=a.packet.resolve()
    original=a.source.resolve()
    blob=packet.read_bytes()
    with tempfile.TemporaryDirectory() as temp:
        t=Path(temp)
        def run(args,ok=True):
            p=subprocess.run(cmd+list(args),cwd=t,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            if ok:
                need(p.returncode==0,p.stderr.decode(errors='replace')[:500])
                return json.loads(p.stdout)
            need(p.returncode!=0,'unexpected success')
        meta=run(['inspect',packet])
        need(meta['archive_sha256']==digest(packet) and meta['sha256']==digest(original),'wrong archive')
        m=run(['extract',packet,'parts'])
        need(meta==m,'extract mismatch')
        need(HEADER.size==50 and blob[50:]==(t/'parts/program.py').read_bytes()+(t/'parts/payload.bin').read_bytes(),'framing')
        need(m['compressed_bytes']==len(blob)==sum(m['parts'].values()),'costs')
        run(['extract',packet,'parts'],False)
        protected=t/'already-there';protected.write_bytes(b'preserve')
        run(['decompress',packet,protected],False)
        need(protected.read_bytes()==b'preserve','overwritten')
        def reject(pos):
            b=bytearray(blob);b[pos]^=1
            inp=t/'corrupted.kolm';inp.write_bytes(b)
            run(['inspect',inp],False)
        for off in (0,4,5,46,50,50+m['parts']['python']+5):reject(off)
        c=t/'bad.kolm';c.write_bytes(blob[:-2])
        run(['decompress',c,t/'output','--offline'],False)
        need(not (t/'output').exists(),'committed invalid stream')
        # Empty and deliberately malformed headers above are parser tests.
        # No synthetic or short document enters the compression experiment.
        print('Checked the 50-byte framing, native source, program, no-overwrite and truncated stream protections')
if __name__=='__main__':main()
