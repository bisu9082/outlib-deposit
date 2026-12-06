"""Fig S3 — fid 디코딩 검증 (2패널). A 전 구간 / B 2–12 kDa 확대 + 봉우리"""
import struct, subprocess, zlib, re, json, numpy as np
import sys; sys.path.insert(0, "scripts")
from figspec import out as _out
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from scipy.signal import find_peaks, savgol_filter
URL="https://zenodo.org/api/records/14562231/files/zenodo%20db%20230306.zip/content"
cd=open('/tmp/cd.bin','rb').read()
ent={}; p=0
while p<len(cd)-4 and cd[p:p+4]==b"PK\x01\x02":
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
    ent[name]=(lho,csize,usize,comp); p+=46+nlen+elen+clen
def rng(a,b):
    return subprocess.run(["curl","-sS","-L","-r",f"{a}-{b}","--max-time","90","-o","-",URL],
                          capture_output=True,check=True).stdout
def fetch(n):
    lho,csize,usize,comp=ent[n]; h=rng(lho,lho+29)
    nl,el=struct.unpack("<HH",h[26:30]); st=lho+30+nl+el
    raw=rng(st,st+csize-1); return zlib.decompress(raw,-15) if comp==8 else raw
TARGET=[n for n in ent if n.endswith("/fid") and "Ax 247 06" in n and "0_E19" in n][0]
pr={}
for k in ("ML1","ML2","ML3","DELAY","DW","TD","BYTORDA"):
    mm=re.search(rf"##\$?{k}=\s*([-\d.Ee+]+)", fetch(TARGET.rsplit("/",1)[0]+"/acqu").decode("latin-1"))
    pr[k]=float(mm.group(1))
fid=fetch(TARGET); td=int(pr["TD"])
y=np.frombuffer(fid,dtype="<i4" if int(pr["BYTORDA"])==0 else ">i4",count=td).astype(float)
t=pr["DELAY"]+np.arange(td)*pr["DW"]; A,B,C=pr["ML3"],np.sqrt(1e12/pr["ML1"]),pr["ML2"]-t
mz=((-B+np.sqrt(np.maximum(B**2-4*A*C,0)))/(2*A))**2 if A!=0 else (C/B)**2

BLUE="#257de0"; ORANGE="#f47230"; INK="#191919"; INK2="#666666"; GRID="#e7e7e7"; BASE="#c2c2c2"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":8.5,"axes.edgecolor":BASE,
 "axes.labelcolor":INK2,"xtick.color":INK2,"ytick.color":INK2,"axes.linewidth":0.7,
 "figure.facecolor":"white","axes.facecolor":"white"})
fig,(axA,axB)=plt.subplots(1,2,figsize=(10.6,4.2),gridspec_kw={"width_ratios":[1.0,1.0]})
axA.plot(mz,y,color=BLUE,linewidth=0.55)
axA.axvspan(2000,12000,color="#dcdcdc",alpha=0.55,linewidth=0)   # 영역 강조는 중립 회색 (주황은 "기각" 의미 예약)
axA.set_xlim(mz.min(),mz.max()); axA.set_xlabel(r"$m/z$"); axA.set_ylabel("Intensity (a.u.)")
axA.annotate(f"{td:,} points\n$m/z$ {mz.min():.0f}–{mz.max():.0f}",xy=(0.60,0.80),
             xycoords="axes fraction",fontsize=8.4,color=INK)
axA.annotate("panel B",xy=(7000,axA.get_ylim()[1]*0.955),ha="center",va="top",fontsize=8.4,color=INK2,fontweight="bold")
axA.set_title("A  Decoded spectrum, full acquisition range",fontsize=9.8,loc="left",pad=9,color=INK)

k=(mz>=2000)&(mz<=12000); mzz,yy=mz[k],y[k]
ys=savgol_filter(yy,21,3); ys=ys-np.percentile(ys,10)
pk,_=find_peaks(ys,height=np.percentile(ys,99.3),distance=40)
axB.plot(mzz,ys,color=BLUE,linewidth=0.7)
axB.plot(mzz[pk],ys[pk],"v",color=ORANGE,markersize=5,linewidth=0)
top=pk[np.argsort(ys[pk])[-4:]]
for i in top:
    axB.annotate(f"{mzz[i]:.0f}",xy=(mzz[i],ys[i]),xytext=(0,7),textcoords="offset points",
                 ha="center",fontsize=7.8,color=INK)
axB.set_xlim(2000,12000); axB.set_xlabel(r"$m/z$"); axB.set_ylabel("Intensity, baseline removed")
axB.annotate(f"{len(pk)} peaks detected",xy=(0.62,0.88),xycoords="axes fraction",fontsize=8.4,color=INK)
axB.set_title("B  Protein window, 2–12 kDa",fontsize=9.8,loc="left",pad=9,color=INK)
for ax in (axA,axB):
    ax.xaxis.grid(True,color=GRID,linewidth=0.7); ax.set_axisbelow(True)
    for sp_ in ("top","right"): ax.spines[sp_].set_visible(False)
fig.suptitle("Independent decoding of the raw instrument files reproduces a bacterial fingerprint",
             fontsize=11,x=0.012,ha="left",y=0.985,color=INK)
fig.tight_layout(rect=[0,0,1,0.925])
_PDF, _PNG = _out("figS3")
fig.savefig(_PDF); fig.savefig(_PNG, dpi=200)
json.dump({"points":int(td),"mz_lo":round(float(mz.min()),1),"mz_hi":round(float(mz.max()),1),
           "peaks_2_12k":int(len(pk)),"spectrum":TARGET}, open('results/parser_check.json','w'),indent=1)
print(f"{td:,} points | m/z {mz.min():.1f}-{mz.max():.1f} | peaks {len(pk)}")
