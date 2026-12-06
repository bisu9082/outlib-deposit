import sys, json, subprocess, time, urllib.parse

UA = "User-Agent: outlib-reference-check/1.0"

def get(url):
    r = subprocess.run(["curl", "-sS", "--max-time", "40", "-H", UA, url],
                       capture_output=True)
    return r.stdout.decode("utf-8", "replace")

def resolve(title, container=None, year=None):
    q = urllib.parse.quote(title)
    url = "https://api.crossref.org/works?query.bibliographic=" + q + "&rows=5&select=DOI,title,container-title,issued,type"
    try:
        items = json.loads(get(url))["message"]["items"]
    except Exception:
        return None
    best = None
    tl = title.lower()[:60]
    for it in items:
        t = (it.get("title") or [""])[0]
        c = (it.get("container-title") or [""])[0]
        y = (it.get("issued", {}).get("date-parts") or [[None]])[0][0]
        score = 0
        if t.lower()[:60] == tl:
            score += 3
        elif tl[:30] in t.lower():
            score += 2
        if container and container.lower()[:12] in c.lower():
            score += 2
        if year and y == year:
            score += 1
        if best is None or score > best[0]:
            best = (score, {"doi": it.get("DOI"), "title": t[:110], "container": c[:60],
                            "year": y, "type": it.get("type", ""), "score": score})
    return best[1] if best else None

queries = json.load(open(sys.argv[1]))
out = []
for q in queries:
    r = resolve(q["title"], q.get("container"), q.get("year"))
    tag = q.get("tag", "")
    if r and r["score"] >= 3:
        print("[FOUND %d] %-30s %s" % (r["score"], r["doi"], r["title"][:58]))
        r["tag"] = tag
        out.append(r)
    else:
        got = (r["doi"] + " / " + r["title"][:40]) if r else "none"
        print("[LOW    ] %-30s -> %s" % (tag or q["title"][:28], got))
        if r:
            r["tag"] = tag
            r["low_confidence"] = True
            out.append(r)
    time.sleep(0.2)
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
print("\n해결 %d/%d" % (len([o for o in out if not o.get("low_confidence")]), len(queries)))
