import sys, json, subprocess, time, urllib.parse

UA = "User-Agent: outlib-reference-check/1.0"

def get(url, hdr=None):
    cmd = ["curl", "-sS", "--max-time", "30"]
    if hdr:
        cmd += ["-H", hdr]
    cmd += [url]
    r = subprocess.run(cmd, capture_output=True)
    return r.stdout.decode("utf-8", "replace")

def verify(doi):
    q = urllib.parse.quote(doi, safe="")
    t = get("https://api.crossref.org/works/" + q, UA)
    try:
        m = json.loads(t)["message"]
        return {"doi": doi, "source": "crossref", "ok": True,
                "title": (m.get("title") or [""])[0][:110],
                "container": (m.get("container-title") or [""])[0][:60],
                "year": (m.get("issued", {}).get("date-parts") or [[None]])[0][0],
                "type": m.get("type", "")}
    except Exception:
        pass
    t = get("https://api.datacite.org/dois/" + q)
    try:
        a = json.loads(t)["data"]["attributes"]
        ti = a.get("titles") or [{}]
        pub = a.get("publisher")
        pub = pub.get("name", "") if isinstance(pub, dict) else str(pub or "")
        return {"doi": doi, "source": "datacite", "ok": True,
                "title": (ti[0].get("title") or "")[:110],
                "container": pub[:60],
                "year": a.get("publicationYear"),
                "type": (a.get("types") or {}).get("resourceTypeGeneral", "")}
    except Exception:
        return {"doi": doi, "source": None, "ok": False,
                "title": "", "container": "", "year": None, "type": ""}

dois = [l.strip() for l in open(sys.argv[1]) if l.strip() and not l.startswith("#")]
out = []
for d in dois:
    r = verify(d)
    out.append(r)
    flag = "OK  " if r["ok"] else "FAIL"
    print("[%s] %-42s %s  %-34s %s" % (flag, d, r["year"] or "----",
                                       r["container"][:34], r["title"][:52]))
    time.sleep(0.15)
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
print("\n검증 %d/%d" % (sum(r["ok"] for r in out), len(out)))
