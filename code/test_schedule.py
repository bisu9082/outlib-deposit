"""스케줄러 검증 — 재개·실패 격리·고아 회수·동시 실행 방지.

99 GPU h 실행이 끊겼을 때 **이미 끝난 fold 를 다시 돌리지 않는 것**이 요점이다.
실행 중에 스케줄러를 고치면 재실행이므로 여기서 다 잡는다.
"""
import json, os, pathlib, subprocess, sys, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
fails = []
SCH = str(ROOT / "scripts/schedule.py")


def run(out, *extra):
    r = subprocess.run([sys.executable, "-I", SCH, "--synthetic", "--out", out,
                        "--epochs", "1", "--max-isolates", "400", *extra],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout + r.stderr)
    return r


def state(out):
    return json.loads((pathlib.Path(out) / "schedule.json").read_text())


def check(name, ok, detail):
    print(f"  {'OK  ' if ok else 'FAIL'} {name:34s} {detail}")
    if not ok:
        fails.append(name)


with tempfile.TemporaryDirectory() as td:
    run(td, "--limit", "2")
    s = state(td)
    check("2 fold 완료", sum(v["state"] == "done" for v in s["folds"].values()) == 2,
          f"done {sum(v['state']=='done' for v in s['folds'].values())}")

    run(td, "--limit", "1")
    s = state(td)
    att = [s["folds"][k]["attempts"] for k in ("0", "1")]
    check("재개가 끝난 fold 를 안 돈다", att == [1, 1], f"시도 {att}")

    run(td, "--limit", "1", "--fail-fold", "3")
    s = state(td)
    check("실패가 기록된다", s["folds"]["3"]["state"] == "failed",
          s["folds"]["3"].get("error", "")[:38])

    run(td, "--limit", "1")
    s = state(td)
    check("재시도 없이는 실패를 안 집는다", s["folds"]["3"]["attempts"] == 1,
          f"시도 {s['folds']['3']['attempts']}")

    # 고아 — 죽은 pid 는 회수, 살아있는 pid 는 보존
    live = subprocess.Popen([sys.executable, "-c", "import time;time.sleep(60)"])
    try:
        s = state(td)
        s["folds"]["6"].update(state="running", pid=live.pid, attempts=1)
        s["folds"]["7"].update(state="running", pid=999998, attempts=1)
        (pathlib.Path(td) / "schedule.json").write_text(
            json.dumps(s, ensure_ascii=False, indent=1))
        run(td, "--limit", "1")
        s = state(td)
        check("살아있는 pid 는 보존된다", s["folds"]["6"]["state"] == "running",
              f"fold 6 = {s['folds']['6']['state']} (동시 실행 방지)")
        check("죽은 pid 는 회수된다", s["folds"]["7"]["state"] in ("pending", "done"),
              f"fold 7 = {s['folds']['7']['state']}")
    finally:
        live.terminate(); live.wait()

    run(td, "--limit", "1", "--retry-failed")
    s = state(td)
    check("--retry-failed 가 실패를 다시 집는다", s["folds"]["3"]["attempts"] == 2,
          f"시도 {s['folds']['3']['attempts']} 상태 {s['folds']['3']['state']}")

    leftover = list(pathlib.Path(td).glob("*.tmp"))
    check("임시 상태 파일이 남지 않는다", not leftover, f"{len(leftover)} 개")
    r = subprocess.run([sys.executable, "-I", SCH, "--out", td, "--status"],
                       cwd=ROOT, capture_output=True, text=True)
    check("--status 가 요약을 낸다", "fold 41개" in r.stdout, r.stdout.splitlines()[0][:50])

print()
if fails:
    print("실패:", ", ".join(fails))
sys.exit(1 if fails else 0)
