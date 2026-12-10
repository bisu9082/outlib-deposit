"""outlib 통합 점검. 하나라도 어긋나면 exit 1.
  python3 -I code/check_all.py
개별 검사를 손으로 돌리던 것을 한 진입점으로 모은다 — 순서와 누락이 기억에 걸리지 않게."""
import json, re, subprocess, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from texutil import strip_comments, words as _words

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCR  = ROOT / "scripts" if (ROOT / "scripts").exists() else ROOT / "code"
BODY = ["00_abstract", "01_introduction", "02_methods", "03_results_stub", "04_discussion"]
TEX  = [str(ROOT / "latex" / f"{b}.tex") for b in BODY]
LIMIT_ABSTRACT = 250
SUBMIT = "--submit" in sys.argv      # 투고 직전 모드: 미완 0건을 요구한다

fails = []
def run(name, args):
    r = subprocess.run([sys.executable, "-I", str(SCR / name)] + args,
                       cwd=ROOT, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

words = _words

print("=" * 62)
# 1 수치 양방향
rc, out = run("verify_numbers.py", TEX + [str(ROOT / "latex/highlights.tex")])
print(f"[1] 수치 양방향      {'PASS' if rc == 0 else 'FAIL'}")
if rc: fails.append("수치"); print("\n".join(l for l in out.splitlines() if "FAIL" in l))

# 2 참고문헌 사용
rc, out = run("bib_usage.py", TEX)
m = re.search(r'미사용 (\d+)', out)
unused = int(m.group(1)) if m else -1
miss = "본문에 있으나 bib에 없음" in out
print(f"[2] 참고문헌         {'PASS' if unused == 0 and not miss else 'FAIL'}  (미사용 {unused})")
if unused != 0 or miss: fails.append("bib")

# 3 투고 패키지 (평평 빌드)
rc, out = run("build_package.py", [])
print(f"[3] 투고 패키지      {'PASS' if rc == 0 else 'FAIL'}")
if rc: fails.append("패키지"); print("\n".join(l for l in out.splitlines() if "!!" in l))

# 4 미완 표지
rc, out = run("pending_scan.py", TEX + [str(ROOT / "latex/highlights.tex")])
m = re.search(r'미완 표지 (\d+)건', out)
npend = int(m.group(1)) if m else -1
if SUBMIT:
    print(f"[4] 미완 표지        {npend}건  {'PASS' if npend == 0 else '!! 투고 전 해소 필요'}")
    if npend: fails.append("미완 표지")
else:
    print(f"[4] 미완 표지        {npend}건 (정보 — 투고 점검은 --submit)")

# 5 분량
tot = 0
print("[5] 분량")
for b in BODY + ["credit_draft"]:
    f = ROOT / "latex" / f"{b}.tex"
    if not f.exists(): continue
    n = len(words(f.read_text(encoding='utf-8'))); tot += n
    flag = ""
    if b == "00_abstract":
        flag = f"  <= {LIMIT_ABSTRACT}" if n <= LIMIT_ABSTRACT else f"  !! 초과 ({LIMIT_ABSTRACT})"
        if n > LIMIT_ABSTRACT: fails.append("초록 단어수")
    print(f"      {b:<18} {n:>5}{flag}")
print(f"      {'합계':<18} {tot:>5}")

# 5c highlights — 개수 3~5, 표시 길이 <= 85자, 그리고 수치 검증 대상에 포함
print("[5c] highlights")
_hl = strip_comments((ROOT / "latex/highlights.tex").read_text(encoding="utf-8"))
_items = [re.sub(r"\s+", " ", x).strip()
          for x in re.findall(r"\\item\s+(.+?)(?=\n\s*\\item|\n\s*\\end|$)", _hl, re.S)]
def _display_len(s):
    """조판된 문자 수. LaTeX 이스케이프를 표시 형태로 되돌린다."""
    s = re.sub(r"\\textbf\{|\\textit\{", "", s)
    s = s.replace("}", "").replace(r"\%", "%").replace(r"\&", "&")
    s = s.replace(r"\,", " ").replace("--", "\u2013").replace(r"\ ", " ")
    return len(s.strip())
bad5c = 0
if not (3 <= len(_items) <= 5):
    print(f"      !! 개수 {len(_items)} (ACA 3~5)"); bad5c += 1
for i, x in enumerate(_items, 1):
    n = _display_len(x)
    if "PENDING" in x:
        print(f"      {i}. 미완 (예산 85자)")
    elif n > 85:
        print(f"      !! {i}. {n}자 > 85"); bad5c += 1
if not bad5c:
    print(f"      {len(_items)}개, 길이 "
          f"{max(_display_len(x) for x in _items if 'PENDING' not in x)}자 이하")
if bad5c: fails.append("highlights")

# 5b 초록 투영 길이 — 미완 슬롯이 채워진 뒤의 길이가 상한을 넘지 않는가
#    선언 예산(% SLOT_BUDGET: X=n)을 쓴다. 측정 후에 넘치는 걸 알면 늦다.
print("[5b] 초록 투영 길이")
_ab = (ROOT / "latex/00_abstract.tex").read_text(encoding="utf-8")
_bud = {m.group(1): int(m.group(2))
        for m in re.finditer(r'%\s*SLOT_BUDGET:\s*(\w+)\s*=\s*(\d+)', _ab)}
_clean = strip_comments(_ab)
def _drop_pending(s):
    """\\textbf{[PENDING: ...]} 를 중괄호 깊이로 정확히 제거.
    정규식 [^}]* 로는 안쪽 $\\hat{\\beta}$ 에서 끊긴다 — 실제로 끊겼다."""
    out, i = [], 0
    while True:
        k = s.find(r"\textbf{[PENDING:", i)
        if k < 0:
            out.append(s[i:]); break
        out.append(s[i:k])
        j = k + len(r"\textbf{"); depth = 1
        while j < len(s) and depth:
            if s[j] == "{": depth += 1
            elif s[j] == "}": depth -= 1
            j += 1
        i = j
    return "".join(out)
_prose = len(words(_drop_pending(_clean)))
_proj = _prose + sum(_bud.values())
_ok = _proj <= LIMIT_ABSTRACT
print(f"      본문 {_prose} + 슬롯 {sum(_bud.values())} ({', '.join(f'{k}={v}' for k,v in sorted(_bud.items()))}) "
      f"= {_proj} {'<=' if _ok else '!!  초과'} {LIMIT_ABSTRACT}")
if not _bud:
    print("      !! SLOT_BUDGET 선언이 없다"); fails.append("초록 예산")
elif not _ok:
    fails.append("초록 투영")

# 6 문장 중복 (압축 사고 재발 방지)
print("[6] 문장 중복")
dup = 0
for f in TEX:
    t = strip_comments(pathlib.Path(f).read_text(encoding='utf-8'))
    # 표 본문은 제거한다 — 자리표시 행('-- & -- & --')이 정당하게 반복되므로
    # 중복 탐지에 넣으면 오탐이 난다 (2026-12-06 §3.3 틀 작성 중 실제로 발생)
    t = re.sub(r'\\begin\{tabular\}.*?\\end\{tabular\}', ' ', t, flags=re.S)
    sents = [re.sub(r'\s+', ' ', x).strip() for x in re.split(r'(?<=[.!?])\s+', t)]
    sents = [x for x in sents if len(x.split()) >= 6]
    seen = {}
    for x in sents:
        k = re.sub(r'[^a-z ]', '', x.lower())
        if k in seen:
            print(f"      !! {pathlib.Path(f).name}: {x[:72]}"); dup += 1
        seen[k] = 1
    # 한 문장 안의 반복 어구
    for x in sents:
        ws = x.lower().split()
        for L in (8,):
            grams = [" ".join(ws[i:i+L]) for i in range(len(ws)-L+1)]
            if len(grams) != len(set(grams)):
                print(f"      !! {pathlib.Path(f).name} 내부반복: {x[:72]}"); dup += 1
                break
if dup: fails.append("문장 중복")
print(f"      {'중복 없음' if not dup else f'{dup}건'}")

# 7 그림 슬롯과 절 대조
print("[7] 그림 슬롯-절 대조")
spec = json.loads((ROOT / "results/figures.json").read_text(encoding='utf-8'))
res = (ROOT / "latex/03_results_stub.tex").read_text(encoding='utf-8')
bad = 0
for fg in spec["figures"]:
    c = fg.get("composition")
    if not isinstance(c, dict) or not {"A", "B"} <= set(c) or not c.get("palette"):
        print(f"      !! {fg['id']}: composition 에 A/B 패널과 palette 가 모두 없음"); bad += 1
    if fg.get("panels", 0) < 2:
        print(f"      !! {fg['id']}: 패널 {fg.get('panels')} < 2 (Ku 지시 위반)"); bad += 1
    sec = fg.get("section")
    if sec == "supp": continue
    if fg["status"] == "done":
        if f"\\label{{{fg['label']}}}" not in res:
            print(f"      !! {fg['id']}: 라벨 {fg['label']} 이 Results에 없음"); bad += 1
    else:
        if fg["label"] not in res:
            print(f"      !! {fg['id']}: 대기 슬롯에 라벨 {fg['label']} 표기 없음"); bad += 1
    if f"\\label{{{sec}}}" not in res:
        print(f"      !! {fg['id']}: 배정 절 {sec} 이 Results에 없음"); bad += 1
if bad: fails.append("슬롯-절")
print(f"      {'정합' if not bad else f'{bad}건 불일치'}")

# 8 본문이 참조하는 사양 파일이 실제로 존재하는가 (양방향)
#   본문에 \texttt{...} 로 박힌 산출물 파일명은 저장소에 있어야 한다. 없는 부록을
#   가리키는 문장은 사전확약 주장을 무효로 만든다.
print("[8] 참조 파일 실재")
DECLARED = {                      # 본문 표기 : 저장소 경로
    "precommit_constants.md": "results/precommit_constants.md",
}
body8 = strip_comments("\n".join(pathlib.Path(f).read_text(encoding="utf-8") for f in TEX))
named = set(re.findall(r'\\texttt\{([A-Za-z0-9_\\.\-]+)\}', body8))
named = {n.replace("\\_", "_") for n in named}
bad8 = 0
for n in sorted(named):
    if n not in DECLARED:
        print(f"      !! 본문이 {n} 을 참조하는데 DECLARED 미등록"); bad8 += 1
    elif not (ROOT / DECLARED[n]).exists():
        print(f"      !! {n} -> {DECLARED[n]} 파일 없음"); bad8 += 1
for n, path in sorted(DECLARED.items()):
    if n not in named:
        print(f"      !! {path} 는 있으나 본문이 참조하지 않음"); bad8 += 1
if bad8: fails.append("참조 파일")
print(f"      {'정합' if not bad8 else f'{bad8}건 불일치'}")

# 14 스케줄러 — 재개·실패 격리·고아 회수·동시 실행 방지
print("[14] 실행 스케줄러")
rc, out = run("test_schedule.py", [])
print(f"      {'정합' if rc == 0 else 'FAIL'}")
if rc:
    fails.append("스케줄러")
    print("\n".join("      " + l for l in out.splitlines() if "FAIL" in l or l.startswith("실패")))

# 13 fold 러너 통합 — 분할 -> 학습 -> 점수 6종 -> conformal -> 산출물
print("[13] fold 러너 통합")
rc, out = run("test_run_fold.py", [])
print(f"      {'정합' if rc == 0 else 'FAIL'}")
if rc:
    fails.append("fold 러너")
    print("\n".join("      " + l for l in out.splitlines() if "FAIL" in l or l.startswith("실패")))

# 12 conformal 층 — 유한표본 커버리지가 이론값과 맞는가 (정답 있는 검사)
print("[12] conformal 층")
rc, out = run("test_conformal.py", [])
print(f"      {'정합' if rc == 0 else 'FAIL'}")
if rc:
    fails.append("conformal")
    print("\n".join("      " + l for l in out.splitlines() if "FAIL" in l or l.startswith("실패")))

# 11 기각 점수 방향 — 수식의 부호가 '큰 값 = 미지' 인가
print("[11] 점수 방향")
rc, out = run("test_scores.py", [])
print(f"      {'정합' if rc == 0 else 'FAIL'}")
if rc:
    fails.append("점수 방향")
    print("\n".join("      " + l for l in out.splitlines() if "FAIL" in l or "실패" in l))

# 10 사전확약 두 사본 일치 — 사람용 표와 기계 판독 블록
print("[10] 사전확약 사본 일치")
bad10 = 0
pc = ROOT / "results" / "precommit_constants.md"
if not pc.exists():
    print("      !! precommit_constants.md 없음"); bad10 += 1
else:
    src = pc.read_text(encoding="utf-8")
    mm = re.search(r"## 기계 판독 블록.*?```json\n(.*?)\n```", src, re.S)
    if not mm:
        print("      !! 기계 판독 블록 없음"); bad10 += 1
    else:
        blk = json.loads(mm.group(1))
        human = src[:mm.start()]
        need = []
        for s, cs in blk["constants"].items():
            for k, v in cs.items():
                if isinstance(v, (int, float)):
                    need.append((f"{s}.{k}", str(v)))
        for v in blk["target_misassignment_pct"]:
            need.append(("target", f"{v} %"))
        for name, val in need:
            if val not in human:
                print(f"      !! 표에 없음: {name} = {val}"); bad10 += 1
        if blk["constants"]["odin"]["T"] == blk["constants"]["energy"]["T"]:
            print("      !! ODIN 과 energy 의 T 가 같다 — 표 파싱 사고의 흔적일 수 있다")
            bad10 += 1
if bad10: fails.append("사전확약 사본")
print(f"      {'정합' if not bad10 else f'{bad10}건 불일치'}")

# 9b 조판 넘침 — 표/수식이 판면을 넘지 않는가 (렌더해서 눈으로 보는 것의 자동화)
print("[9b] 조판 넘침")
bad9b = 0
for stem in ("outlib_draft", "outlib_els"):
    log = ROOT / "latex" / f"{stem}.log"
    if not log.exists():
        print(f"      !! {stem}.log 없음 — 빌드 먼저"); bad9b += 1; continue
    txt = log.read_text(encoding="utf-8", errors="replace")
    n = txt.count("Overfull")
    if n: print(f"      !! {stem}: Overfull {n}건"); bad9b += 1
    else: print(f"      {stem}: 0")
if bad9b: fails.append("조판 넘침")

# 9 열거 개수 일치 — "N limits/reasons" 선언이 실제 "The Nth is" 개수와 맞는가
#   §4.2 가 "Three limits" 라 쓰고 넷을 열거하고 있었다. 사람 눈으로는 안 잡힌다.
print("[9] 열거 개수")
ORD = ["first","second","third","fourth","fifth","sixth","seventh","eighth"]
NUMW = {"One":1,"Two":2,"Three":3,"Four":4,"Five":5,"Six":6,"Seven":7,"Eight":8}
bad9 = 0
for f in TEX:
    src = strip_comments(pathlib.Path(f).read_text(encoding="utf-8"))
    for m in re.finditer(r'\b(One|Two|Three|Four|Five|Six|Seven|Eight) (limits?|reasons?|features?|guarantees?)\b', src):
        declared, noun = NUMW[m.group(1)], m.group(2)
        seg = src[m.end(): m.end() + 14000]
        stop = re.search(r'\\(?:section|subsection)\{', seg)
        if stop: seg = seg[:stop.start()]
        found = sum(1 for o in ORD if re.search(rf'\bThe {o} is\b', seg))
        if found and found != declared:
            print(f"      !! {pathlib.Path(f).name}: '{m.group(0)}' 선언 {declared} vs 열거 {found}")
            bad9 += 1
if bad9: fails.append("열거 개수")
print(f"      {'정합' if not bad9 else f'{bad9}건 불일치'}")

# 15 코퍼스 격자 기록 — 본문의 격자 주장이 실제 파일에서 확인된 기록과 맞는가
#   §2.3 의 18000/6000/2000.5-19999.5 는 문서에서 추론한 것이 아니라 배포 파일에서
#   읽은 것이다. 코퍼스가 개정되어 격자가 바뀌면 조용히 틀리는 대신 여기서 깨진다.
print("[15] 코퍼스 격자 기록")
bad15 = 0
cf = ROOT / "results" / "corpus_format.json"
if not cf.exists():
    print("      !! corpus_format.json 없음"); bad15 += 1
else:
    r = json.loads(cf.read_text(encoding="utf-8"))
    src = strip_comments((ROOT / "latex/02_methods.tex").read_text(encoding="utf-8")).replace("{,}", "")
    if r["released_bins"] % r["coarse_bin_da"]:
        print("      !! 거친 비닝이 정수 분할이 아니다"); bad15 += 1
    if r["released_bins"] // r["coarse_bin_da"] != r["model_input_bins"]:
        print("      !! model_input_bins 가 released/coarse 와 다르다"); bad15 += 1
    if not r.get("mz_step_uniform"):
        print("      !! 격자 간격이 균일하지 않다 — 합 비닝 전제가 깨진다"); bad15 += 1
    for key, val in (("released_bins", str(r["released_bins"])),
                     ("model_input_bins", str(r["model_input_bins"])),
                     ("mz_min", f'{r["mz_min"]:g}'),
                     ("mz_max", f'{r["mz_max"]:g}')):
        if val not in src:
            print(f"      !! 본문에 없음: {key} = {val}"); bad15 += 1
if bad15: fails.append("코퍼스 격자")
print(f"      {'정합' if not bad15 else f'{bad15}건 불일치'}")

# 16 체크포인트 재개 — §2.4 가 "매 epoch 기록해 중단된 fold 를 재개한다" 고
#   주장한다. 그 주장이 참인지 검사한다. 구현이 없는 채로 주장만 있었고,
#   전체 코퍼스 fold 0 에서 30 epoch 를 완주한 뒤 호스트가 꺼져 전부 날렸다.
rc, out = run("test_ckpt.py", [])
print(f"[16] 체크포인트 재개   {'PASS' if rc == 0 else 'FAIL'}")
if rc: fails.append("체크포인트"); print("\n".join(out.splitlines()[-4:]))

# 17 마할라노비스 동치 — 계산을 Cholesky 한 번의 GEMM 으로 바꿨다(2,409배).
#   §2.8 사전확약은 그대로다. 값이 같은지가 그 주장의 근거이므로 검사로 박는다.
rc, out = run("test_maha_equiv.py", [])
print(f"[17] 마할라노비스 동치 {'PASS' if rc == 0 else 'FAIL'}")
if rc: fails.append("maha 동치"); print("\n".join(out.splitlines()[-3:]))

# 18 MC dropout 전송 개선이 값을 바꾸지 않는가 — 비트 단위 동일이어야 한다.
#   데이터를 본 뒤 점수가 달라지면 이 논문이 비판하는 그것이 된다.
rc, out = run("test_mc_batch.py", [])
print(f"[18] MC dropout 동일   {'PASS' if rc == 0 else 'FAIL'}")
if rc: fails.append("mc 동일"); print("\n".join(out.splitlines()[-3:]))

print("=" * 62)
print(("[투고 모드] " if SUBMIT else "") + "전체 PASS" if not fails else ("[투고 모드] " if SUBMIT else "") + f"전체 FAIL — {', '.join(sorted(set(fails)))}")
sys.exit(1 if fails else 0)
