"""RKI 원시 fid 접근 — import해도 아무것도 실행하지 않는다."""
import struct, subprocess, zlib, re, pathlib, numpy as np
URL = "https://zenodo.org/api/records/14562231/files/zenodo%20db%20230306.zip/content"
_ENT = None

def entries():
    global _ENT
    if _ENT is not None: return _ENT
    cd = open('/tmp/cd.bin','rb').read()
    e={}; p=0
    while p < len(cd)-4 and cd[p:p+4]==b"PK\x01\x02":
        comp,=struct.unpack("<H",cd[p+10:p+12]); csize,usize=struct.unpack("<II",cd[p+20:p+28])
        nlen,elen,clen=struct.unpack("<HHH",cd[p+28:p+34]); lho,=struct.unpack("<I",cd[p+42:p+46])
        name=cd[p+46:p+46+nlen].decode("utf-8","replace"); ex=cd[p+46+nlen:p+46+nlen+elen]
        if lho==0xFFFFFFFF or csize==0xFFFFFFFF:
            q=0
            while q<len(ex)-4:
                hid,hsz=struct.unpack("<HH",ex[q:q+4])
                if hid==0x0001:
                    vals=ex[q+4:q+4+hsz]; got=[struct.unpack("<Q",vals[k:k+8])[0] for k in range(0,hsz,8)]; gi=0
                    if usize==0xFFFFFFFF: usize=got[gi]; gi+=1
                    if csize==0xFFFFFFFF: csize=got[gi]; gi+=1
                    if lho==0xFFFFFFFF: lho=got[gi]; gi+=1
                q+=4+hsz
        e[name]=(lho,csize,usize,comp); p+=46+nlen+elen+clen
    _ENT=e; return e

def _rng(a,b):
    return subprocess.run(["curl","-sS","-L","-r",f"{a}-{b}","--max-time","90","-o","-",URL],
                          capture_output=True,check=True).stdout

def fetch(name):
    lho,csize,usize,comp = entries()[name]
    h=_rng(lho,lho+29); nl,el=struct.unpack("<HH",h[26:30]); st=lho+30+nl+el
    raw=_rng(st,st+csize-1)
    return zlib.decompress(raw,-15) if comp==8 else raw

def parse_acqu(txt):
    p={}
    for k in ("ML1","ML2","ML3","DELAY","DW","TD","BYTORDA"):
        m=re.search(rf"##\$?{k}=\s*([-\d.Ee+]+)", txt)
        if m: p[k]=float(m.group(1))
    return p

def decode(fid,p):
    td=int(p["TD"]); dt="<i4" if int(p.get("BYTORDA",0))==0 else ">i4"
    y=np.frombuffer(fid,dtype=dt,count=td).astype(float)
    t=p["DELAY"]+np.arange(td)*p["DW"]; A,B,C=p["ML3"],np.sqrt(1e12/p["ML1"]),p["ML2"]-t
    if A==0: mz=(C/B)**2
    else: mz=((-B+np.sqrt(np.maximum(B**2-4*A*C,0)))/(2*A))**2
    return mz,y

def cached(genus, cache='/home/claude/dl_corpus/rki_cache'):
    """속별 대표 스펙트럼 1개를 받아 npz로 캐시."""
    d=pathlib.Path(cache); d.mkdir(parents=True,exist_ok=True)
    f=d/f"{genus.replace('/','_')}.npz"
    if f.exists():
        z=np.load(f); return z['mz'], z['y']
    cand=[n for n in entries() if n.endswith("/fid") and n.split("/")[0]==genus]
    if not cand: return None,None
    name=sorted(cand)[0]
    p=parse_acqu(fetch(name.rsplit("/",1)[0]+"/acqu").decode("latin-1"))
    mz,y=decode(fetch(name),p)
    np.savez_compressed(f, mz=mz, y=y); return mz,y
