"""KPA5 compact exclusion model and first-appearance symbol list."""
import array,zlib
from micro import R,H,core,sha,test
def build(data,text,enc,order):
    test(len(text)<=1500000)
    text=text[::-1]
    book=''.join(dict.fromkeys(text))
    test(len(book)<=65535)
    lut={c:i for i,c in enumerate(book)}
    ids=array.array('H',map(lut.__getitem__,text)).tobytes()
    payload=core('e',len(text),len(book),order,ids)
    try:
        meta=book.encode('gb18030')
        if meta.decode('gb18030')!=book:raise ValueError
        meta=b'\x01'+meta
    except ValueError:
        meta=b'\x00'+book.encode('utf-16le')
    py,c,d=[zlib.compress(b,9) for b in [(R/'micro.py').read_bytes(),(R/'micro.c').read_bytes(),meta]]
    parts=dict(header=H.size,python_z=len(py),native_z=len(c),dictionary_z=len(d),payload=len(payload))
    body=py+c+d+payload
    out=H.pack(b'K5MC',order,enc,len(data),len(text),len(py),len(c),len(d),len(payload),sha(data),sha(body))+body
    return out,parts
