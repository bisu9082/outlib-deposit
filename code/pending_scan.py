"""미완 표지를 본문에서 긁어 현황을 낸다. 정적 목록은 낡으므로 만들지 않는다.
  python3 -I code/pending_scan.py latex/00_abstract.tex latex/03_results_stub.tex ...
"""
import re, sys, pathlib

MARK = re.compile(r'\\textbf\{\[\s*(?:PENDING|TBD|Pending)\b.*?\]\}'
                  r'|\[\s*(?:PENDING|TBD)\b[^\[\]]*\]', re.S)
SECT = re.compile(r'\\(?:sub)*section\*?\{([^}]*)\}')

files = sys.argv[1:] or sorted(str(p) for p in pathlib.Path('latex').glob('*.tex'))
rows, words = [], {}
for fp in files:
    p = pathlib.Path(fp)
    if not p.exists(): continue
    raw = p.read_text(encoding='utf-8')
    # 주석 제거, providecommand 정의 제거 — 둘 다 미완이 아니다
    txt = re.sub(r'(?m)(?<!\\)%.*', '', raw)
    txt = re.sub(r'\\providecommand.*', '', txt)
    for m in MARK.finditer(txt):
        line = txt.count('\n', 0, m.start()) + 1
        sec = None
        for sm in SECT.finditer(txt, 0, m.start()): sec = sm.group(1)
        body = re.sub(r'\s+', ' ', m.group(0)).strip()
        rows.append((p.name, line, sec or '-', body))
        words[p.name] = words.get(p.name, 0) + len(body.split())

print(f"미완 표지 {len(rows)}건\n")
cur = None
for f, i, sec, body in rows:
    if f != cur: print(f"[{f}]"); cur = f
    print(f"  {i:>4}  {sec[:36]:<36} {body[:100]}")
if words: print("\n파일별 미완 분량(단어):", words)
print("\n완료" if not rows else f"\n남은 미완 {len(rows)}건")
