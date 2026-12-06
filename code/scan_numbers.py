import re, sys, pathlib
b = "\n".join(pathlib.Path(p).read_text(encoding='utf-8') for p in sys.argv[1:])
b = re.sub(r'\\(?:citep|citet|ref|eqref|label|cite)\{[^}]*\}', ' ', b)
b = re.sub(r'(?m)(?<!\\)%.*', '', b)
thou = re.findall(r'\d+\{,\}\d+', b)
pct  = re.findall(r'\d+(?:\.\d+)?\\,\\%', b)
sci  = re.findall(r'\d\.\d+\s*\\times\s*10\^\{-?\d+\}', b)
stripped = b
for t in set(thou)|set(pct)|set(sci): stripped = stripped.replace(t,' ')
ints = sorted({int(x) for x in re.findall(r'(?<![\d.])(\d+)(?![\d.])', stripped) if int(x)>=20})
print("천단위  :", sorted(set(thou)))
print("백분율  :", sorted(set(pct)))
print("과학표기:", sorted(set(sci)))
print("맨정수  :", ints)
for n in ('33{,}000','1783','20376','758'):
    for m in re.finditer(re.escape(n), b):
        print(f"\n[{n}] ...{b[max(0,m.start()-120):m.end()+60]}...")
        break
