import sys, json, subprocess, time, urllib.parse, re

UA = "User-Agent: outlib-reference-check/1.0"
DROP = {"10.1093/bioinformatics/btab114"}  # 오조회로 들어온 무관 항목

m = json.load(open(sys.argv[1]))
dois = []
for r in m["external"]:
    d = r["doi"]
    if d.lower() not in DROP:
        dois.append(d)
for r in m["own_selected"]:
    dois.append(r["doi"])
seen, uniq = set(), []
for d in dois:
    if d.lower() not in seen:
        seen.add(d.lower())
        uniq.append(d)

out, fails = [], []
for i, d in enumerate(uniq):
    url = "https://doi.org/" + urllib.parse.quote(d, safe="/")
    r = subprocess.run(["curl", "-sSL", "--max-time", "35", "-H", UA,
                        "-H", "Accept: application/x-bibtex", url], capture_output=True)
    t = r.stdout.decode("utf-8", "replace").strip()
    if t.startswith("@"):
        out.append(t)
    else:
        fails.append(d)
    if (i + 1) % 20 == 0:
        print("  ... %d/%d" % (i + 1, len(uniq)))
    time.sleep(0.12)

bib = "\n\n".join(out) + "\n"
open(sys.argv[2], "w", encoding="utf-8").write(bib)
keys = re.findall(r"@\w+\{([^,]+),", bib)
print("\nBibTeX 항목: %d / 요청 %d" % (len(out), len(uniq)))
if fails:
    print("실패:", fails)
print("중복 키:", len(keys) - len(set(keys)))
