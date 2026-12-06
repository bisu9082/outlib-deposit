"""Minimal Bruker flex-series fid reader. Calibration follows readBrukerFlexData."""
import re, zlib, struct, subprocess, numpy as np

def fetch_member(url, lho, csize, comp, dest):
    # local header is 30 bytes + nlen + elen, then data
    subprocess.run(["curl","-sS","-L","-r",f"{lho}-{lho+29}","--max-time","120","-o","/tmp/lh.bin",url], check=True)
    lh = open("/tmp/lh.bin","rb").read()
    assert lh[:4] == b"PK\x03\x04", lh[:4]
    nlen, elen = struct.unpack("<HH", lh[26:30])
    start = lho + 30 + nlen + elen
    subprocess.run(["curl","-sS","-L","-r",f"{start}-{start+csize-1}","--max-time","180","-o",dest,url], check=True)
    raw = open(dest,"rb").read()
    return zlib.decompress(raw, -15) if comp == 8 else raw

def parse_acqu(text):
    p = {}
    for k in ("ML1","ML2","ML3","TD","DELAY","DW","BYTORDA","DELTAT"):
        m = re.search(r"##\$%s=\s*([-\dEe.+]+)" % k, text)
        if m: p[k] = float(m.group(1))
    return p

def fid_to_spectrum(fid_bytes, p):
    td = int(p["TD"])
    dt = "<i4" if int(p.get("BYTORDA", 0)) == 0 else ">i4"
    inten = np.frombuffer(fid_bytes, dtype=dt, count=td).astype(float)
    t = p["DELAY"] + np.arange(td) * p["DW"]          # ns
    A, B, C = p["ML3"], np.sqrt(1e12 / p["ML1"]), p["ML2"] - t
    if A == 0:
        mz = (C / B) ** 2
    else:
        disc = B**2 - 4*A*C
        mz = ((-B + np.sqrt(np.maximum(disc, 0))) / (2*A)) ** 2
    return mz, inten
