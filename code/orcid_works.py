import sys, json, subprocess, urllib.parse

UA = "User-Agent: outlib-reference-check/1.0"
orcid = sys.argv[1]
out_path = sys.argv[2]

def get(url):
    r = subprocess.run(["curl", "-sS", "--max-time", "60", "-H", UA, url],
                       capture_output=True)
    return r.stdout.decode("utf-8", "replace")

rows, cursor, seen = [], "*", 0
while True:
    url = ("https://api.crossref.org/works?filter=orcid:" + orcid +
           "&rows=100&cursor=" + urllib.parse.quote(cursor) +
           "&select=DOI,title,container-title,issued,type")
    try:
        msg = json.loads(get(url))["message"]
    except Exception as e:
        print("query failed:", e)
        break
    items = msg.get("items", [])
    if not items:
        break
    for it in items:
        rows.append({
            "doi": it.get("DOI"),
            "title": (it.get("title") or [""])[0],
            "container": (it.get("container-title") or [""])[0],
            "year": (it.get("issued", {}).get("date-parts") or [[None]])[0][0],
            "type": it.get("type", "")})
    seen += len(items)
    cursor = msg.get("next-cursor")
    if not cursor or seen >= msg.get("total-results", 0):
        break

rows = [r for r in rows if r["type"] in ("journal-article", "book-chapter", "proceedings-article")]
rows.sort(key=lambda r: (-(r["year"] or 0), r["container"]))
for r in rows:
    print("%s  %-40s %s" % (r["year"] or "----", (r["container"] or "")[:40], r["title"][:70]))
json.dump(rows, open(out_path, "w"), ensure_ascii=False, indent=1)
print("\n총 %d건" % len(rows))
