"""원시 fid에서 봉우리 FWHM 실측 — 스템 stride 4의 유효 샘플링 간격 정당화용.
중앙 디렉토리(/tmp/cd.bin)를 재파싱하고 HTTP Range로 스펙트럼만 개별 수신한다."""
import struct, subprocess, zlib, io, os, re, sys, json, random
import numpy as np
from scipy.signal import find_peaks, peak_widths, savgol_filter

URL = "https://zenodo.org/api/records/14562231/files/zenodo%20db%20230306.zip/content"
cd = open('/tmp/cd.bin','rb').read()

entries={}; p=0
while p < len(cd)-4 and cd[p:p+4]==b"PK\x01\x02":
    comp,=struct.unpack("<H",cd[p+10:p+12])
    csize,usize=struct.unpack("<II",cd[p+20:p+28])
    nlen,elen,clen=struct.unpack("<HHH",cd[p+28:p+34])
    lho,=struct.unpack("<I",cd[p+42:p+46])
    name=cd[p+46:p+46+nlen].decode("utf-8","replace")
    ex=cd[p+46+nlen:p+46+nlen+elen]
    if lho==0xFFFFFFFF or csize==0xFFFFFFFF:
        q=0
        while q<len(ex)-4:
            hid,hsz=struct.unpack("<HH",ex[q:q+4])
            if hid==0x0001:
                vals=ex[q+4:q+4+hsz]; got=[struct.unpack("<Q",vals[k:k+8])[0] for k in range(0,hsz,8)]
                gi=0
                if usize==0xFFFFFFFF: usize=got[gi]; gi+=1
                if csize==0xFFFFFFFF: csize=got[gi]; gi+=1
                if lho==0xFFFFFFFF: lho=got[gi]; gi+=1
            q+=4+hsz
    entries[name]=(lho,csize,usize,comp); p+=46+nlen+elen+clen

fids=[n for n in entries if n.endswith("/fid")]
print(f"엔트리 {len(entries):,} | fid {len(fids):,}")

def fetch(name):
    lho,csize,usize,comp = entries[name]
    hdr = rng(lho, lho+29)
    nlen,elen = struct.unpack("<HH", hdr[26:30])
    start = lho+30+nlen+elen
    raw = rng(start, start+csize-1)
    return zlib.decompress(raw,-15) if comp==8 else raw

def rng(a,b):
    r=subprocess.run(["curl","-sS","-L","-r",f"{a}-{b}","--max-time","90","-o","-",URL],
                     capture_output=True, check=True)
    return r.stdout

def parse_acqu(txt):
    p={}
    for k in ("ML1","ML2","ML3","DELAY","DW","TD","BYTORDA"):
        m=re.search(rf"##\$?{k}=\s*([-\d.Ee+]+)", txt)
        if m: p[k]=float(m.group(1))
    return p

def decode(fid, p):
    td=int(p["TD"]); dt="<i4" if int(p.get("BYTORDA",0))==0 else ">i4"
    y=np.frombuffer(fid,dtype=dt,count=td).astype(float)
    t=p["DELAY"]+np.arange(td)*p["DW"]
    A,B,C=p["ML3"], np.sqrt(1e12/p["ML1"]), p["ML2"]-t
    if A==0: mz=(C/B)**2
    else:
        disc=B**2-4*A*C
        mz=((-B+np.sqrt(np.maximum(disc,0)))/(2*A))**2
    return mz,y

random.seed(7)
by_gen={}
for n in fids: by_gen.setdefault(n.split("/")[0],[]).append(n)
gens=sorted(by_gen); sel=[random.choice(by_gen[g]) for g in random.sample(gens,min(12,len(gens)))]

rows=[]
for name in sel:
    acq=name.rsplit("/",1)[0]+"/acqu"
    if acq not in entries: continue
    try:
        p=parse_acqu(fetch(acq).decode("latin-1")); mz,y=decode(fetch(name),p)
    except Exception as e:
        print("  skip",name.split("/")[0],e); continue
    k=(mz>=2000)&(mz<=20000); mz,y=mz[k],y[k]
    if len(y)<500: continue
    ys=savgol_filter(y,21,3)
    base=np.percentile(ys,10); ys=ys-base
    pk,_=find_peaks(ys, height=np.percentile(ys,99), distance=10)
    if len(pk)<5: continue
    w,_,l,r=peak_widths(ys,pk,rel_height=0.5)
    dmz=np.gradient(mz)
    fw=w*dmz[pk]
    for m_,f_ in zip(mz[pk],fw):
        rows.append((name.split("/")[0], float(m_), float(f_)))
    print(f"  {name.split('/')[0]:<22} 봉우리 {len(pk):>3} | FWHM 중앙값 {np.median(fw):6.2f} Da")

import csv
with open('results/fwhm_peaks.csv','w',newline='') as fh:
    w=csv.writer(fh); w.writerow(['genus','mz','fwhm'])
    for r in rows: w.writerow([r[0], round(r[1],2), round(r[2],3)])
arr=np.array([(r[1],r[2]) for r in rows])
print(f"\n총 봉우리 {len(arr)} / 속 {len(set(r[0] for r in rows))}")
print(f"FWHM 전체 중앙값 {np.median(arr[:,1]):.2f} Da | 1사분위 {np.percentile(arr[:,1],25):.2f} | 최소 {arr[:,1].min():.2f}")
print("\nm/z 구간별 FWHM 중앙값")
out={}
for lo,hi in [(2000,6000),(6000,10000),(10000,20000)]:
    k=(arr[:,0]>=lo)&(arr[:,0]<hi)
    if k.sum():
        med=float(np.median(arr[k,1])); q1=float(np.percentile(arr[k,1],25))
        out[f"{lo}-{hi}"]=dict(n=int(k.sum()),median=round(med,2),q1=round(q1,2))
        print(f"  {lo:>6}-{hi:<6} n={k.sum():>4} 중앙값 {med:6.2f} Da | 1사분위 {q1:6.2f} Da")
json.dump(dict(n_peaks=len(arr), n_genera=len(set(r[0] for r in rows)),
   fwhm_median=round(float(np.median(arr[:,1])),2),
   fwhm_q1=round(float(np.percentile(arr[:,1],25)),2),
   by_window=out), open('results/fwhm.json','w'), indent=1)
