"""투고 패키지 조립·검증. 포함 목록을 선언에서 읽고, 평평하게 복사해 빌드까지 확인한다.
사람 기억에 걸려 있던 '무엇을 넣고 무엇을 빼는가'를 코드로 옮긴 것.

  python3 -I code/build_package.py [출력디렉터리]
"""
import json, shutil, subprocess, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT  = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/outlib_submission")
MAIN = "outlib_els"

# 포함: 선언으로만. 와일드카드로 디렉터리를 쓸지 않는다.
TEX = [f"{MAIN}.tex", "00_abstract.tex", "01_introduction.tex", "02_methods.tex",
       "03_results_stub.tex", "04_discussion.tex", "credit_draft.tex"]
SUPPORT = ["references.bib", "elsarticle.cls", "elsarticle-num.bst"]
# 배제: 작업본, 빌드 산출물, 폐기 그림
EXCLUDE_SUFFIX = {".aux", ".bbl", ".blg", ".log", ".out", ".synctex.gz"}
EXCLUDE_STEM   = {"outlib_draft", "highlights"}   # highlights는 별도 파일로 제출

figs = json.loads((ROOT / "results/figures.json").read_text(encoding="utf-8"))
superseded = set(figs["superseded"])

if OUT.exists(): shutil.rmtree(OUT)
OUT.mkdir(parents=True)

missing, copied = [], []
for n in TEX + SUPPORT:
    src = ROOT / "latex" / n
    (missing if not src.exists() else copied).append(n)
    if src.exists(): shutil.copy2(src, OUT / n)

included_figs, pending_figs, thin, stale = [], [], [], []
for f in figs["figures"]:
    if f["status"] != "done":
        pending_figs.append(f["id"]); continue
    # 검사 1: 2패널 규칙 (선언에 숫자만 두지 않고 강제한다)
    if int(f.get("panels", 0)) < 2:
        thin.append(f"{f['id']}({f.get('panels')}패널)")
    src = ROOT / "figure" / f"{f['stem']}.pdf"
    if not src.exists(): missing.append(f"{f['stem']}.pdf"); continue
    # 검사 2: 신선도 — 생성 스크립트가 출력보다 새로우면 스테일.
    # 선언 경로를 못 찾으면 조용히 통과시키지 않는다(그게 더 위험하다).
    cand = [ROOT / f["script"], ROOT / "scripts" / pathlib.Path(f["script"]).name]
    scr = next((c for c in cand if c.exists()), None)
    if scr is None:
        missing.append(f"생성 스크립트 {f['script']} (id {f['id']})")
    else:
        # 스크립트뿐 아니라 그림이 읽는 데이터가 새로워도 스테일이다.
        # 데이터만 갱신되고 그림을 다시 안 그린 경우가 실제 사고 유형이다.
        deps = [scr] + [ROOT / d for d in f.get("data", []) if (ROOT / d).exists()]
        newer = [d.name for d in deps if d.stat().st_mtime > src.stat().st_mtime]
        if newer: stale.append(f"{f['id']}<-{','.join(newer)}")
    shutil.copy2(src, OUT / src.name); included_figs.append(f["id"])

# 검사 3: highlights는 배제가 아니라 별도 산출. 빠뜨리지 않도록 따로 꺼낸다.
sep = OUT / "_separate_upload"; sep.mkdir(exist_ok=True)
hl = ROOT / "latex/highlights.tex"
if hl.exists(): shutil.copy2(hl, sep / "outlib_highlights.tex")
else: missing.append("latex/highlights.tex")

# 배제 확인: 패키지에 들어가선 안 되는 것이 섞였는가
bad = [p.name for p in OUT.iterdir() if p.is_file()
       if p.suffix in EXCLUDE_SUFFIX or p.stem in EXCLUDE_STEM or p.stem in superseded]

print(f"패키지: {OUT}")
print(f"  tex/지원 {len(copied)}  그림 {len(included_figs)} {included_figs}")
if pending_figs: print(f"  측정 대기로 제외: {pending_figs}")
if missing: print(f"  !! 누락: {missing}")
if bad:     print(f"  !! 배제 대상이 섞임: {bad}")
if thin:    print(f"  !! 2패널 규칙 위반: {thin}")
if stale:   print(f"  !! 스테일 그림(스크립트가 더 최신): {stale}")
print(f"  별도 업로드: {[q.name for q in sep.iterdir()]}")

# 평평 빌드 검증
for cmd in (["pdflatex","-interaction=nonstopmode",MAIN],
            ["bibtex",MAIN],
            ["pdflatex","-interaction=nonstopmode",MAIN],
            ["pdflatex","-interaction=nonstopmode",MAIN]):
    subprocess.run(cmd, cwd=OUT, capture_output=True)
log = (OUT / f"{MAIN}.log").read_text(errors="replace")
blg = (OUT / f"{MAIN}.blg").read_text(errors="replace") if (OUT/f"{MAIN}.blg").exists() else ""
err  = sum(1 for l in log.splitlines() if l.startswith("!"))
und  = log.count("undefined")
warn = sum(1 for l in blg.splitlines() if "Warning" in l)
pdf  = OUT / f"{MAIN}.pdf"
print(f"\n평평 빌드: errors {err} | undefined {und} | bibtex warn {warn} | pdf {'있음' if pdf.exists() else '없음'}")
ok = not missing and not bad and not thin and not stale and err == 0 and und == 0 and warn == 0 and pdf.exists()
print("\nPASS" if ok else "\nFAIL")
sys.exit(0 if ok else 1)
