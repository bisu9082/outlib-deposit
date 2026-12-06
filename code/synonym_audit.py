import sys, time, json, urllib.parse, subprocess, re
import pandas as pd
import xml.etree.ElementTree as ET

meta = pd.read_parquet(sys.argv[1])
lab = meta[meta.species.notna()]
D = lab[lab.source_dataset=='DRIAMS']; R = lab[lab.source_dataset=='RKI']
d_gen = set(D.genus.dropna())
ood_gen = sorted(set(R.genus.dropna()) - d_gen)
targets = sorted(set(R[R.genus.isin(ood_gen)].species.dropna()))
print("OOD 속:", len(ood_gen), "| 감사 대상 종:", len(targets))

E="https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
def get(url):
    r = subprocess.run(["curl","-sS","--max-time","30",url], capture_output=True)
    return r.stdout.decode("utf-8","replace")

rows=[]
for i, sp in enumerate(targets):
    q = urllib.parse.quote(sp)
    x = get(f"{E}/esearch.fcgi?db=taxonomy&term={q}&retmode=xml")
    ids = re.findall(r"<Id>(\d+)</Id>", x)
    syns=[]
    if ids:
        y = get(f"{E}/efetch.fcgi?db=taxonomy&id={ids[0]}&retmode=xml")
        try:
            root = ET.fromstring(y)
            for tag in ("Synonym","EquivalentName","Anamorph","Includes"):
                for n in root.iter(tag):
                    if n.text: syns.append(n.text.strip())
        except ET.ParseError:
            pass
    hit = sorted({s.split()[0] for s in syns if s.split() and s.split()[0] in d_gen})
    rows.append({"rki_species": sp, "rki_genus": sp.split()[0],
                 "synonyms": "; ".join(syns[:6]),
                 "former_genus_in_DRIAMS": "; ".join(hit),
                 "leaky": bool(hit)})
    time.sleep(0.34)
    if (i+1) % 15 == 0: print(f"  ... {i+1}/{len(targets)}")

df = pd.DataFrame(rows)
df.to_csv("results/synonym_audit.csv", index=False)
n_leak = df.leaky.sum()
print(f"\n=== 감사 결과 ===")
print(f"감사 종 {len(df)}개 중 과거 속명이 DRIAMS에 있는 것: {n_leak}개 ({n_leak/len(df)*100:.0f}%)")
print()
print(df[df.leaky][["rki_species","former_genus_in_DRIAMS"]].to_string(index=False))
leaky_gen = sorted(set(df[df.leaky].rki_genus))
clean_gen = sorted(set(df[~df.leaky].rki_genus) - set(leaky_gen))
print("\n누출 속:", leaky_gen)
print("\n잔존(진짜 미지) 속:", clean_gen)
json.dump({"leaky_genera":leaky_gen,"clean_genera":clean_gen}, open("results/genus_audit.json","w"), indent=1)
