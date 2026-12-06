"""outlib · fold 러너 — 분할 -> 학습 -> 점수 6종 -> conformal -> 산출물

**인터페이스를 고정하는 것이 이 파일의 목적이다.** 스펙트럼 공급자를 추상으로
두어, 조화 코퍼스가 준비되기 전에도 파이프라인 전체를 끝까지 통과시킬 수 있다.

산출물은 results/run_storage_spec.md 가 정한 다섯 개. 역치가 아니라 **점수 원값**
을 저장한다 — 그래야 명목 수준을 사후에 연속으로 훑을 수 있다(§2.5).
"""
import argparse, hashlib, json, math, pathlib, sys, time
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import conformal as K
import scores as S

CODE = {"train": "0", "cal": "1", "test_in": "2", "test_out": "3", "unused": "4"}
ALPHAS = (0.01, 0.05, 0.10)


# --------------------------------------------------------------------------
class SpectrumSource:
    """스펙트럼 공급자. 실제 구현은 조화 코퍼스를 읽는다.

    계약 — 구현은 이 세 가지만 지키면 된다.
      n_bins          : 비닝 후 차원 (3 Da 격자면 6000)
      matrix(iso_ids) : (n_spectra, n_bins) float32 + 각 행의 isolate 인덱스
      labels(iso_ids) : 각 isolate 의 종 라벨 (정수)
    isolate 를 단위로 받는다 — 분할이 isolate 수준이기 때문이다(§2.1).
    """
    n_bins = 0
    def matrix(self, iso_idx): raise NotImplementedError
    def labels(self, iso_idx): raise NotImplementedError


class SyntheticSource(SpectrumSource):
    """배선 검사용. **결과가 아니다.** 종마다 다른 평균을 갖는 가우시안.

    held-out 파티션에는 **학습 라벨공간에 없는 종**을 배정한다. 그러지 않으면
    기각 경로가 전혀 돌지 않는다 — 첫 통합 실행에서 기각율이 안팎 모두 0.000 이
    나와 알았다.
    """
    def __init__(self, n_species, n_bins=256, per_iso=2, seed=0):
        self.n_bins = n_bins
        self.rng = np.random.default_rng(seed)
        self.mu = self.rng.normal(0, 1, (n_species, n_bins)).astype(np.float32)
        self.per_iso = per_iso
        self._lab = None
    def set_labels(self, lab):
        self._lab = lab
    def labels(self, iso_idx):
        return self._lab[iso_idx]
    def matrix(self, iso_idx):
        y = self._lab[iso_idx]
        rows = np.repeat(np.arange(len(iso_idx)), self.per_iso)
        X = self.mu[np.repeat(y, self.per_iso)] + \
            self.rng.normal(0, 0.9, (len(rows), self.n_bins)).astype(np.float32)
        return X.astype(np.float32), rows


# --------------------------------------------------------------------------
def load_fold(part_dir, fold):
    part = pathlib.Path(part_dir)
    iso = json.loads((part / "isolates.json").read_text())["isolate_id"]
    a = json.loads((part / f"fold_{fold:02d}.json").read_text())["assign"]
    idx = {k: np.flatnonzero(np.frombuffer(a.encode(), dtype="S1") == c.encode())
           for k, c in CODE.items()}
    meta = next(f for f in json.loads((part / "index.json").read_text())["folds"]
                if f["fold"] == fold)
    return iso, idx, meta


def train(X, y, n_classes, epochs, seed, device="cpu"):
    """§2.4 분류기. 반환: 모델, epoch 별 손실."""
    import torch, torch.nn as nn
    from _cnn import SpectrumCNN
    torch.manual_seed(seed)
    m = SpectrumCNN(X.shape[1], n_classes).to(device)
    opt = torch.optim.AdamW(m.parameters(), lr=1e-3)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    lf = nn.CrossEntropyLoss()
    Xt = torch.from_numpy(X).unsqueeze(1); yt = torch.from_numpy(y).long()
    losses = []
    m.train()
    for _ in range(epochs):
        perm = torch.randperm(len(Xt)); tot = 0.0
        for i in range(0, len(Xt), 256):
            b = perm[i:i + 256]
            opt.zero_grad(); loss = lf(m(Xt[b]), yt[b]); loss.backward(); opt.step()
            tot += loss.detach().item() * len(b)
        sch.step(); losses.append(tot / len(Xt))
    return m, losses


def emit_scores(model, X, const, n_classes, ref=None):
    """**여섯** 점수 전부. 큰 값 = 미지 로 통일(§2.8).

    ODIN 과 MC dropout 은 모델 호출이 필요해 scores.py 에 둘 수 없다 — 전자는
    입력 기울기, 후자는 확률적 전방 통과를 쓴다. 상수는 모두 사전확약 파일에서
    온다. ref 는 학습 파티션의 (특징, 마할라노비스 모델) 로, 거리·이웃 점수의
    참조집합이다(§2.8: 참조집합 = 학습 파티션 전체).
    """
    import torch
    model.eval()
    Xt = torch.from_numpy(X).unsqueeze(1)
    with torch.no_grad():
        lg = model(Xt).numpy()
        ft = model.embed(Xt).numpy()
    out = {"msp": S.msp(lg), "energy": S.energy(lg, const["energy"]["T"])}

    # ODIN — 온도조정 softmax 의 입력 기울기 방향으로 eps 섭동 후 재점수
    T, eps = const["odin"]["T"], const["odin"]["eps"]
    xin = Xt.clone().requires_grad_(True)
    (-torch.log_softmax(model(xin) / T, dim=1).max(dim=1).values.sum()).backward()
    with torch.no_grad():
        out["odin"] = S.msp((model(xin - eps * xin.grad.sign()) / T).numpy())

    # MC dropout — dropout 을 켠 채 T 회 통과. 추론 비용이 다른 다섯과 같지
    # 않다는 점은 §2.8 이 명시한다.
    # **dropout 만** 켠다. model.train() 을 쓰면 BatchNorm 이동통계가 전방
    # 통과마다 갱신되어 모델 자체가 바뀐다 — 50 회 통과 뒤 다음 파티션의 logit 이
    # 달라져 커버리지가 0.95 에서 0.687 로 무너졌다 (2026-12-06, 통합 검사가 잡음).
    npass = const["mcdropout"]["passes"]
    drops = [mod for mod in model.modules() if isinstance(mod, torch.nn.Dropout)]
    for mod in drops:
        mod.train()
    with torch.no_grad():
        P = np.stack([_softmax(model(Xt).numpy()) for _ in range(npass)])
    for mod in drops:
        mod.eval()
    out["mcdropout"] = S.mc_dropout_entropy(P)

    # 특징 기반 두 종 — 참조집합은 학습 파티션
    if ref is not None:
        out["mahalanobis"] = S.mahalanobis(ft, ref["maha"])
        out["knn"] = S.knn(ft, ref["feat"], const["knn"]["k"])
    return out, ft, lg


def run(fold, part_dir, out_dir, source, epochs, device="cpu", index=None):
    t0 = time.time()
    const = S.constants()["constants"]
    iso, idx, meta = index if index is not None else load_fold(part_dir, fold)
    lab_all = source.labels(np.arange(len(iso)))
    classes = np.unique(lab_all[idx["train"]])
    remap = {int(c): i for i, c in enumerate(classes)}
    n_classes = len(classes)

    def take(part):
        X, rows = source.matrix(idx[part])
        y_iso = source.labels(idx[part])
        y = np.array([remap.get(int(v), -1) for v in y_iso])[rows]
        return X, y, idx[part][rows]

    Xtr, ytr, _ = take("train")
    keep = ytr >= 0
    model, losses = train(Xtr[keep], ytr[keep], n_classes, epochs, 20261206 + fold, device)

    # 거리·이웃 점수의 참조집합: 학습 파티션의 특징 (§2.8)
    import torch
    model.eval()
    with torch.no_grad():
        ft_tr = model.embed(torch.from_numpy(Xtr[keep]).unsqueeze(1)).numpy()
    ref = {"feat": ft_tr,
           "maha": S.fit_mahalanobis(ft_tr, ytr[keep], n_classes)}

    res = {}
    for part in ("cal", "test_in", "test_out"):
        X, y, isorow = take(part)
        sc, ft, lg = emit_scores(model, X, const, n_classes, ref)
        res[part] = {"scores": sc, "feat": ft, "logits": lg, "y": y, "iso": isorow}

    # conformal (§2.5). **적합도 점수는 참라벨에 대한 것이어야 한다.**
    # 주 점수 msp = -(max_y p_y) 는 '가장 그럴듯한 라벨' 의 점수이지 참라벨의
    # 점수가 아니다. 캘리브레이션에 msp 를 쓰고 예측집합에 -p_y 를 쓰면
    # -max p <= -p_y 이므로 분위수가 작아지고 집합이 작아져 커버리지가 무너진다.
    # (합성 통합 실행에서 0.95 대신 0.135 가 나와 잡았다 — 2026-12-06)
    cal = res["cal"]
    ok = cal["y"] >= 0
    P_cal = _softmax(cal["logits"])[ok]
    s_cal = -P_cal[np.arange(len(P_cal)), cal["y"][ok]]
    genus_of_class = np.arange(n_classes)     # 합성에서는 속=클래스. 실제는 분류군 표에서.
    cals, covs = {}, {}
    for a in ALPHAS:
        c = K.calibrate(s_cal, cal["y"][ok], genus_of_class, a, n_classes)
        ti = res["test_in"]
        Smat = -_softmax(ti["logits"])
        sets = K.prediction_sets(Smat, c)
        m = ti["y"] >= 0
        covs[str(a)] = {"coverage": K.coverage(sets[m], ti["y"][m]),
                        "by_tier": K.coverage_by_tier(sets[m], ti["y"][m], c),
                        "rejection_in": K.rejection_rate(sets[m])}
        to = res["test_out"]
        So = -_softmax(to["logits"])
        sets_o = K.prediction_sets(So, c)
        covs[str(a)]["rejection_out"] = K.rejection_rate(sets_o)
        # 기각율이 0 일 때 '경로가 죽었는지' 와 '모델이 과확신인지' 를 가른다:
        # 여백 = min_y (s(x,y) - q_y). 양수면 공집합(기각), 음수면 수락.
        covs[str(a)]["margin_out"] = {
            "median": float(np.median((So - c["q"][None, :]).min(axis=1))),
            "max": float((So - c["q"][None, :]).min(axis=1).max()),
        }
        cals[str(a)] = {"q": c["q"].tolist(), "tier": c["tier"],
                        "marginal_q": c["marginal_q"], "n_cal": c["n_cal"],
                        "floor": c["floor"]}

    out = pathlib.Path(out_dir) / f"fold_{fold:02d}"
    out.mkdir(parents=True, exist_ok=True)
    _write_scores(out / "scores_in.parquet", res["test_in"], iso)
    _write_scores(out / "scores_out.parquet", res["test_out"], iso)
    (out / "cal_quantiles.json").write_text(json.dumps(cals, ensure_ascii=False))
    (out / "thresholds.json").write_text(json.dumps(
        {"alphas": list(ALPHAS), "note": "명목 수준별 역치. 점수 원값은 parquet 에."},
        ensure_ascii=False))
    (out / "fold_meta.json").write_text(json.dumps({
        "fold": fold, "held_out_family": meta["held_out_family"],
        "held_out_genus": meta["held_out_genus"],
        "n_classes": n_classes, "epochs": epochs,
        "losses": [round(x, 5) for x in losses],
        "coverage": covs, "seconds": round(time.time() - t0, 1),
        "source": type(source).__name__,
    }, ensure_ascii=False, indent=1))
    return covs, out


def _softmax(z):
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z); return e / e.sum(axis=1, keepdims=True)


def _write_scores(path, r, iso):
    import pyarrow as pa, pyarrow.parquet as pq
    cols = {k: pa.array(v.astype(np.float32)) for k, v in r["scores"].items()}
    cols["y"] = pa.array(r["y"].astype(np.int32))
    cols["isolate"] = pa.array(r["iso"].astype(np.int32))
    pq.write_table(pa.table(cols), path, compression="zstd")


def synthetic_index(part_dir, fold, max_isolates=3000, seed=0,
                    n_in=40, n_novel=6, n_bins=256):
    """합성 배선 검사용 (index, source). 스케줄러와 main 이 함께 쓴다.
    held-out 에는 학습 라벨공간에 없는 종을 준다 — 아니면 기각 경로가 안 돈다."""
    iso, idx, meta = load_fold(part_dir, fold)
    rng = np.random.default_rng(seed + fold)
    sub = {k: (v if len(v) <= max_isolates
               else rng.choice(v, max_isolates, replace=False))
           for k, v in idx.items()}
    src = SyntheticSource(n_in + n_novel, n_bins=n_bins, per_iso=2, seed=seed + fold)
    lab = rng.integers(0, n_in, len(iso))
    lab[sub["test_out"]] = rng.integers(n_in, n_in + n_novel, len(sub["test_out"]))
    src.set_labels(lab)
    return (iso, sub, meta), src


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fold", type=int, default=0)
    ap.add_argument("--part", default="runs/partitions/floor5")
    ap.add_argument("--out", default="runs/synthetic")
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--synthetic", action="store_true",
                    help="합성 공급자로 배선만 검사한다. 결과가 아니다.")
    ap.add_argument("--max-isolates", type=int, default=3000)
    a = ap.parse_args()
    if not a.synthetic:
        sys.exit("조화 코퍼스 공급자가 아직 없다. --synthetic 으로 배선만 검사하라.")

    index, src = synthetic_index(a.part, a.fold, a.max_isolates)
    meta = index[2]
    covs, out = run(a.fold, a.part, a.out, src, a.epochs, index=index)
    print(f"[합성 배선 검사 — 결과 아님] fold {a.fold} ({meta['held_out_family']})")
    for k, v in covs.items():
        print(f"  alpha={k}: 커버리지 {v['coverage']:.3f} | "
              f"라이브러리 내 기각 {v['rejection_in']:.3f} | 밖 기각 {v['rejection_out']:.3f}")
    print(f"  -> {out}")
    for f in sorted(out.iterdir()):
        print(f"     {f.name:22s} {f.stat().st_size:>9,} B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
