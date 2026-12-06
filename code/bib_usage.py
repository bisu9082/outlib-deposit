import re, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from texutil import strip_comments
bib = pathlib.Path('latex/references.bib').read_text(encoding='utf-8')
keys = set(re.findall(r'@\w+\{([^,]+),', bib))
if len(sys.argv) < 2:
    sys.exit("usage: bib_usage.py <tex> [tex ...]   (인자 없이 호출하면 전부 미사용으로 보인다)")
body = strip_comments("\n".join(pathlib.Path(f).read_text(encoding='utf-8') for f in sys.argv[1:]))
used = set()
for m in re.findall(r'\\cite[pt]?\{([^}]*)\}', body):
    used |= {x.strip() for x in m.split(',')}
unused = sorted(keys - used)
print(f"bib {len(keys)} | 사용 {len(used & keys)} | 미사용 {len(unused)}\n")
for k in unused:
    t = re.search(re.escape(k) + r',\s*title=\{+([^{}]+)', bib)
    print(f"  {k:<28} {t.group(1)[:78] if t else ''}")
missing = sorted(used - keys)
if missing: print("\n본문에 있으나 bib에 없음:", missing)
