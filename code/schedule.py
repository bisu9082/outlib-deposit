"""outlib · 41 fold 실행 스케줄러 — 상태·재개·진행 기록

99 GPU h 실행이 중간에 끊겨도 **이미 끝난 fold 를 다시 돌리지 않는다.**
실행 중에 스케줄러를 고치면 재실행이므로, 코퍼스가 오기 전에 완성해 둔다.

상태 파일은 원자적으로 쓴다(임시 파일 -> rename). 중단이 상태를 깨뜨리면
재개가 불가능해지고, 그게 가장 비싼 실패다.

고아 처리: 'running' 으로 남았는데 그 pid 가 살아 있지 않으면 중단된 것으로
보고 다시 큐에 넣는다. 살아 있으면 건드리지 않는다(두 스케줄러 동시 실행 방지).
"""
import argparse, json, os, pathlib, signal, sys, time, traceback
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

PENDING, RUNNING, DONE, FAILED = "pending", "running", "done", "failed"


def _alive(pid):
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError) as e:
        return isinstance(e, PermissionError)
    return True


class Schedule:
    def __init__(self, path, folds=None):
        self.path = pathlib.Path(path)
        if self.path.exists():
            self.s = json.loads(self.path.read_text())
        else:
            if folds is None:
                raise SystemExit(f"상태 파일이 없다: {self.path}")
            self.s = {"created": time.strftime("%Y-%m-%dT%H:%M:%S"),
                      "folds": {str(f): {"state": PENDING, "attempts": 0}
                                for f in folds},
                      "log": []}
            self.save()

    def save(self):
        """원자적 저장. 중단이 상태 파일을 깨뜨리면 재개가 불가능해진다."""
        tmp = self.path.with_suffix(".tmp")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(self.s, ensure_ascii=False, indent=1))
        os.replace(tmp, self.path)

    def reap(self):
        """고아 회수 — running 인데 프로세스가 없으면 중단된 것이다."""
        n = 0
        for k, v in self.s["folds"].items():
            if v["state"] == RUNNING and not _alive(v.get("pid")):
                v["state"] = PENDING
                v["note"] = f"고아 회수 (pid {v.get('pid')} 없음)"
                n += 1
        if n:
            self.log(f"고아 {n} 건 회수")
            self.save()
        return n

    def claim(self, retry_failed=False):
        want = (PENDING, FAILED) if retry_failed else (PENDING,)
        for k in sorted(self.s["folds"], key=int):
            v = self.s["folds"][k]
            if v["state"] in want:
                v.update(state=RUNNING, pid=os.getpid(),
                         started=time.strftime("%H:%M:%S"),
                         attempts=v["attempts"] + 1)
                self.save()
                return int(k)
        return None

    def finish(self, fold, ok, info):
        v = self.s["folds"][str(fold)]
        v["state"] = DONE if ok else FAILED
        v["pid"] = None
        v.update(info)
        self.log(f"fold {fold} {'완료' if ok else '실패'}: "
                 f"{info.get('error', info.get('seconds', ''))}")
        self.save()

    def log(self, msg):
        self.s["log"].append(f"{time.strftime('%H:%M:%S')} {msg}")
        self.s["log"] = self.s["log"][-400:]

    def counts(self):
        c = {PENDING: 0, RUNNING: 0, DONE: 0, FAILED: 0}
        for v in self.s["folds"].values():
            c[v["state"]] += 1
        return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", default="runs/partitions/floor5")
    ap.add_argument("--out", default="runs/synthetic")
    ap.add_argument("--state", default=None)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--limit", type=int, default=0, help="이번 호출에서 돌릴 최대 fold 수")
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--status", action="store_true", help="상태만 보고 끝낸다")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--max-isolates", type=int, default=800)
    ap.add_argument("--fail-fold", type=int, default=-1,
                    help="검증용: 이 fold 를 일부러 실패시킨다")
    a = ap.parse_args()

    part = pathlib.Path(a.part)
    idx = json.loads((part / "index.json").read_text())
    folds = [f["fold"] for f in idx["folds"]]
    state = pathlib.Path(a.state or (pathlib.Path(a.out) / "schedule.json"))
    sch = Schedule(state, folds)

    if a.status:
        c = sch.counts()
        print(f"{state}  fold {len(folds)}개 | " +
              " ".join(f"{k} {v}" for k, v in c.items()))
        for k in sorted(sch.s["folds"], key=int):
            v = sch.s["folds"][k]
            if v["state"] != DONE:
                print(f"   fold {k:>2}  {v['state']:8s} 시도 {v['attempts']}"
                      f"  {v.get('note', v.get('error', ''))[:60]}")
        return 0

    if not a.synthetic:
        sys.exit("조화 코퍼스 공급자가 아직 없다. --synthetic 으로 검증만 하라.")

    import run_fold as RF
    sch.reap()
    done_now = 0
    while True:
        if a.limit and done_now >= a.limit:
            break
        f = sch.claim(a.retry_failed)
        if f is None:
            break
        t0 = time.time()
        try:
            if f == a.fail_fold:
                raise RuntimeError("검증용 강제 실패")
            index, src = RF.synthetic_index(a.part, f, a.max_isolates)
            covs, out = RF.run(f, a.part, a.out, src, a.epochs, index=index)
            sch.finish(f, True, {"seconds": round(time.time() - t0, 1),
                                 "out": str(out),
                                 "coverage_a05": round(covs["0.05"]["coverage"], 4)})
        except Exception as e:
            sch.finish(f, False, {"seconds": round(time.time() - t0, 1),
                                  "error": f"{type(e).__name__}: {e}"})
        done_now += 1
    c = sch.counts()
    print(" | ".join(f"{k} {v}" for k, v in c.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
