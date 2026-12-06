import sys, subprocess, struct, io, os
URL = sys.argv[1]; TOTAL = int(sys.argv[2]); OUT = sys.argv[3]

def rng(a, b, dest):
    subprocess.run(["curl","-sS","-L","-r",f"{a}-{b}","--max-time","180","-o",dest,URL], check=True)
    return open(dest,"rb").read()

tail_n = 4_000_000
tail = rng(TOTAL-tail_n, TOTAL-1, "/tmp/tail.bin")
base = TOTAL - tail_n

i = tail.rfind(b"PK\x05\x06")
print("EOCD found at tail offset:", i)
cnt, cdsize, cdoff = struct.unpack("<HII", tail[i+10:i+20])
print("EOCD entries=%d cdsize=%d cdoff=%d" % (cnt, cdsize, cdoff))

j = tail.rfind(b"PK\x06\x06")
if j != -1:
    z64 = struct.unpack("<QQ", tail[j+32:j+48])
    cnt64 = z64[0]
    cdsize, cdoff = struct.unpack("<QQ", tail[j+40:j+56])
    print("ZIP64 EOCD: entries=%d cdsize=%d cdoff=%d" % (cnt64, cdsize, cdoff))
    cnt = cnt64

cd = rng(cdoff, cdoff+cdsize-1, "/tmp/cd.bin")
print("central dir bytes:", len(cd))

entries=[]; p=0
while p < len(cd)-4 and cd[p:p+4] == b"PK\x01\x02":
    comp, = struct.unpack("<H", cd[p+10:p+12])
    csize, usize = struct.unpack("<II", cd[p+20:p+28])
    nlen, elen, clen = struct.unpack("<HHH", cd[p+28:p+34])
    lho, = struct.unpack("<I", cd[p+42:p+46])
    name = cd[p+46:p+46+nlen].decode("utf-8","replace")
    ex = cd[p+46+nlen:p+46+nlen+elen]
    if lho == 0xFFFFFFFF or csize == 0xFFFFFFFF:
        q=0
        while q < len(ex)-4:
            hid, hsz = struct.unpack("<HH", ex[q:q+4])
            if hid == 0x0001:
                vals = ex[q+4:q+4+hsz]; k=0; got=[]
                for _ in range(hsz//8):
                    got.append(struct.unpack("<Q", vals[k:k+8])[0]); k+=8
                gi=0
                if usize==0xFFFFFFFF: usize=got[gi]; gi+=1
                if csize==0xFFFFFFFF: csize=got[gi]; gi+=1
                if lho==0xFFFFFFFF: lho=got[gi]; gi+=1
            q += 4+hsz
    entries.append((name, lho, csize, usize, comp))
    p += 46+nlen+elen+clen

print("parsed entries:", len(entries))
fids = [e for e in entries if e[0].endswith("/fid") or e[0].endswith("fid")]
acqus = [e for e in entries if e[0].endswith("acqu") or e[0].endswith("acqus")]
print("fid entries:", len(fids), "| acqu entries:", len(acqus))
for e in fids[:3]: print("  FID", e[0], "lho=%d csize=%d usize=%d comp=%d" % e[1:])
for e in acqus[:3]: print("  ACQ", e[0], "lho=%d csize=%d usize=%d comp=%d" % e[1:])

import json
target_dir = os.path.dirname(fids[0][0])
sel = [e for e in entries if os.path.dirname(e[0]) == target_dir]
print("\nselected directory:", target_dir)
for e in sel: print("   ", os.path.basename(e[0]), e[2], "bytes comp")
json.dump({"url":URL,"entries":[{"name":e[0],"lho":e[1],"csize":e[2],"usize":e[3],"comp":e[4]} for e in sel]},
          open(OUT,"w"), indent=1)
print("wrote", OUT)
