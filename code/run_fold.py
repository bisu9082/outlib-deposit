"""outlib · fold 러너 — 분할 -> 학습 -> 점수 6종 -> conformal -> 산출물

**인터페이스를 고정하는 것이 이 파일의 목적이다.** 스펙트럼 공급자를 추상으로
두어, 조화 코퍼스가 준비되기 전에도 파이프라인 전체를 끝까지 통과시킬 수 있다.

산출물은 results/run_storage_spec.md 가 정한 다섯 개. 역치가 아니라 **점수 원값**
을 저장한다 — 그래야 명목 수준을 사후에 연속으로 훑을 수 있다(§2.5).
"""
import argparse, hashlib, json, math, os, pathlib, sys, time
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


class HarmonisedSource(SpectrumSource):
    """조화 코퍼스 공급자. **실제 스펙트럼을 읽는다.**

    릴리스는 m/z 2000.5–19999.5 를 1 Da 로 집계한 18,000 bin 이다. §2.3 이
    "거친 비닝은 인접 released bin 의 합" 이라 쓴 대로, 3 Da 는 인접 세 bin 을
    더해 6,000 bin 을 만든다 — §2.4 모델 입력 차원과 일치한다.

    h5 청크가 (64, 18000) 이므로 행을 정렬해 읽어야 청크를 여러 번 건드리지
    않는다. isolate 단위로 요청이 들어오면 그 isolate 의 모든 스펙트럼 행을
    모아 정렬한 뒤 한 번에 읽는다.
    """

    read_block = 4096      # 블록당 원본 4096 x 18000 x 4 B = 295 MB

    def __init__(self, dense, meta_path, bin_da=3, source=None):
        """dense: (h5_path, row_index_path) 쌍의 리스트. **여러 파일을 받는다.**

        코퍼스는 재배포 계층에 따라 HDF5 가 쪼개져 있다 — CC0/CC-BY 576,638 행과
        RKI(CC BY-NC) 11,055 행. 분석 집합 462,605 는 **두 파일에 걸쳐 있다.**
        하나만 열면 RKI 2.4 % 가 조용히 빠지거나 행 매핑이 어긋난다.
        dense_row 는 **파일마다 0부터** 다시 시작하므로 전역 행 번호가 아니다.
        따라서 spectrum_id 를 (파일, 행) 으로 푼다.
        """
        import h5py, pyarrow.parquet as pq
        if isinstance(dense, (str, pathlib.Path)):
            raise TypeError("dense 는 (h5, row_index) 쌍의 리스트여야 한다")
        self._f, self._X, self.h5_path = [], [], []
        row_of_sid = {}                      # sid -> (file_idx, row)
        n_released = None
        for fi, (h5_path, ri_path) in enumerate(dense):
            f = h5py.File(str(h5_path), "r")
            X = f["intensity"]
            if n_released is None:
                n_released = X.shape[1]
            elif X.shape[1] != n_released:
                raise ValueError(f"{h5_path}: bin 수 {X.shape[1]} 가 {n_released} 와 다르다")
            self._f.append(f); self._X.append(X); self.h5_path.append(str(h5_path))
            ri = pq.read_table(ri_path).to_pydict()
            for sid, r in zip(ri["spectrum_id"], ri["dense_row"]):
                if sid in row_of_sid:
                    raise ValueError(f"spectrum_id 중복: {sid} — 파일 간 겹침")
                row_of_sid[sid] = (fi, int(r))
        if n_released % bin_da:
            raise ValueError(f"released bin {n_released} 이 {bin_da} 로 나뉘지 않는다")
        self.bin_da = bin_da
        self.n_bins = n_released // bin_da

        cols = ["spectrum_id", "species", "isolate_id", "source_dataset",
                "usable", "mixed_culture", "unreliable_id", "family", "genus"]
        m = pq.read_table(meta_path, columns=cols)
        d = {c: m.column(c).to_pylist() for c in cols}
        self.rows_of_iso, sp_of_iso = {}, {}
        self.n_meta_unmapped = 0
        for i in range(len(d["spectrum_id"])):
            if (d["usable"][i] is False or d["species"][i] is None
                    or d["isolate_id"][i] is None or d["mixed_culture"][i] is True
                    or d["unreliable_id"][i] is True or d["family"][i] is None
                    or d["genus"][i] is None):
                continue
            if source is not None and d["source_dataset"][i] != source:
                continue
            loc = row_of_sid.get(d["spectrum_id"][i])
            if loc is None:
                self.n_meta_unmapped += 1     # 분석 대상인데 어느 h5 에도 없다
                continue
            iso = d["isolate_id"][i]
            self.rows_of_iso.setdefault(iso, []).append(loc)
            sp_of_iso.setdefault(iso, set()).add(d["species"][i])
        # 라벨 다중 isolate 는 분할에서 이미 빠졌지만 여기서도 거른다
        self.sp_of_iso = {k: next(iter(v)) for k, v in sp_of_iso.items() if len(v) == 1}
        sps = sorted({s for s in self.sp_of_iso.values()})
        self.code_of_sp = {s: i for i, s in enumerate(sps)}
        self._iso_order = None

    def bind(self, iso_order):
        """분할의 isolate 순서를 알려준다. 인덱스가 이 순서를 가리킨다."""
        self._iso_order = list(iso_order)
        return self

    def labels(self, iso_idx):
        import numpy as np
        return np.array([self.code_of_sp.get(
            self.sp_of_iso.get(self._iso_order[i], None), -1) for i in iso_idx])

    def matrix(self, iso_idx):
        """여러 h5 에 흩어진 행을 모아 하나의 행렬로. 요청 순서를 보존한다."""
        import numpy as np
        locs, owner = [], []
        for k, i in enumerate(iso_idx):
            for loc in self.rows_of_iso.get(self._iso_order[i], ()):
                locs.append(loc); owner.append(k)
        if not locs:
            return np.zeros((0, self.n_bins), np.float32), np.zeros(0, int)
        owner = np.asarray(owner)
        fidx = np.asarray([l[0] for l in locs])
        rows = np.asarray([l[1] for l in locs])
        X = np.empty((len(locs), self.n_bins), np.float32)
        for fi in np.unique(fidx):
            sel = np.flatnonzero(fidx == fi)
            r = rows[sel]
            order = np.argsort(r, kind="stable")   # h5 청크를 순서대로 훑는다
            srt = r[order]
            ds = self._X[int(fi)]
            dest = sel[order]          # 정렬 순서 j 번째 행이 들어갈 자리
            # **블록으로 읽는다.** 한 번에 읽으면 비닝 **전** 원본이
            #   272,248 x 18,000 x 4 B = 19.6 GB 한 덩어리가 된다. 전체 코퍼스
            #   fold 0 에서 실제로 호스트 메모리를 터뜨렸다 (2026-12-08).
            #   RKI 2,003 행(0.14 GB)에서는 드러나지 않는 규모 의존 결함이다.
            for j in range(0, len(srt), self.read_block):
                blk = srt[j:j + self.read_block]
                raw = ds[blk, :] if len(blk) > 1 else ds[blk[0]:blk[0] + 1, :]
                # 3 Da = 인접 released bin 세 개의 합 (§2.3)
                X[dest[j:j + len(blk)]] = raw.reshape(
                    len(blk), self.n_bins, self.bin_da).sum(axis=2).astype(np.float32)
        return X, owner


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


def train(X, y, n_classes, epochs, seed, device="cpu", ckpt=None, say=print,
          on_epoch=None):
    """§2.4 분류기. 반환: 모델, epoch 별 손실.

    ckpt 가 주어지면 **매 epoch 기록하고, 있으면 거기서 이어서** 한다. §2.4 가
    그렇게 하겠다고 쓰고 있는데 구현이 없었다 — fold 0 실행에서 30 epoch 를
    완주한 뒤 호스트가 꺼져 전부 날렸다 (2026-12-10).
    """
    import torch, torch.nn as nn
    from _cnn import SpectrumCNN
    torch.manual_seed(seed)
    m = SpectrumCNN(X.shape[1], n_classes).to(device)
    opt = torch.optim.AdamW(m.parameters(), lr=1e-3)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    lf = nn.CrossEntropyLoss()
    done, losses0 = 0, []
    if ckpt is not None and pathlib.Path(ckpt).exists():
        st = torch.load(ckpt, map_location=device, weights_only=False)
        if st.get("seed") == seed and st.get("n_classes") == n_classes:
            m.load_state_dict(st["model"]); opt.load_state_dict(st["opt"])
            sch.load_state_dict(st["sch"]); torch.set_rng_state(st["rng"])
            done, losses0 = st["epoch"], st["losses"]
            say(f"  체크포인트 재개: epoch {done}/{epochs} 완료 상태")
        else:
            say("  체크포인트가 이 fold 의 것이 아니다 — 무시하고 처음부터")
    # 호스트에 두고 배치마다 올린다. fold 0 학습 파티션은 272,248 x 6,000 x 4 B
    # = 6.5 GB 로, 통째로 올리면 활성값 여유가 줄고 호스트에도 사본이 남는다.
    Xt = torch.from_numpy(X).unsqueeze(1)
    yt = torch.from_numpy(y).long()
    losses = list(losses0)
    m.train()
    for ep in range(done, epochs):
        perm = torch.randperm(len(Xt)); tot = 0.0
        for i in range(0, len(Xt), 256):
            b = perm[i:i + 256]
            xb = Xt[b].to(device, non_blocking=True)
            yb = yt[b].to(device, non_blocking=True)
            opt.zero_grad(); loss = lf(m(xb), yb); loss.backward(); opt.step()
            tot += loss.detach().item() * len(b)
        sch.step(); losses.append(tot / len(Xt))
        if ckpt is not None:
            tmp = str(ckpt) + ".tmp"
            torch.save({"model": m.state_dict(), "opt": opt.state_dict(),
                        "sch": sch.state_dict(), "rng": torch.get_rng_state(),
                        "epoch": ep + 1, "losses": losses,
                        "seed": seed, "n_classes": n_classes}, tmp)
            os.replace(tmp, ckpt)      # 원자적 — 쓰다 죽어도 이전 것이 남는다
        if (ep + 1) % 5 == 0 or ep + 1 == epochs:
            say(f"    epoch {ep+1}/{epochs}  손실 {losses[-1]:.4f}")
        if on_epoch is not None:      # 체크포인트가 기록된 **뒤**에 부른다
            on_epoch(ep + 1, losses[-1])
    return m, losses


def _trunk_and_dropout(model):
    """§2.4 망에서 **결정론적 몸통**과 **확률적 꼬리**를 가른다.

    head 는 Flatten -> Linear -> ReLU -> Dropout 이고 Dropout 이 마지막이다.
    그 앞(stem, features, pool, Linear, ReLU)은 추론 모드에서 결정론적이므로
    MC dropout 50패스가 6,000 bin 합성곱 몸통을 50번 다시 계산할 이유가 없다.
    몸통을 한 번 계산하고 꼬리만 50번 돌린다 — 마스크 모양도 추출 순서도
    같으므로 난수열이 같고 결과는 비트 단위로 동일하다 (측정 전 개선, 2026-12-10).
    """
    import torch
    mods = list(model.head)
    cut = next((i for i, m in enumerate(mods) if isinstance(m, torch.nn.Dropout)), None)
    if cut is None or any(not isinstance(m, torch.nn.Dropout) for m in mods[cut:]):
        return None, None          # 구조가 전제와 다르면 지름길을 쓰지 않는다
    det, drops = mods[:cut], mods[cut:]

    def trunk(x):
        h = model.pool(model.features(model.stem(x)))
        for m in det:
            h = m(h)
        return h
    return trunk, drops


def emit_scores(model, X, const, n_classes, ref=None, batch=64, device="cpu",
                prof=None):
    """**여섯** 점수 전부. 큰 값 = 미지 로 통일(§2.8).

    **배치로 처리한다.** 파티션 전체를 한 번에 통과시키면 6,000 bin 에서
    stem 활성값만 수 GB 가 되고 ODIN 은 역전파까지 필요하다. 합성 공급자는
    256 bin 이라 이 문제가 드러나지 않았다 — 실제 스펙트럼에서 프로세스가
    조용히 죽어서 알았다 (2026-12-06).
    """
    import torch
    model.eval()
    T, eps = const["odin"]["T"], const["odin"]["eps"]
    npass = const["mcdropout"]["passes"]
    trunk, tail_drops = _trunk_and_dropout(model)
    drops = tail_drops if trunk is not None else \
        [m for m in model.modules() if isinstance(m, torch.nn.Dropout)]

    lg_all, ft_all, odin_all, mc_all = [], [], [], []
    # prof 가 주어지면 구간별 시간을 누적한다. **최적화 전에 어디가 비싼지 잰다** —
    # MC dropout 이 지배적일 것이라는 것은 추정이지 측정이 아니었다 (2026-12-10).
    def _t():
        if prof is not None and device.startswith("cuda"):
            import torch as _T; _T.cuda.synchronize()
        return time.time()
    for i in range(0, len(X), batch):
        t_b = _t()
        xb = torch.from_numpy(X[i:i + batch]).unsqueeze(1).to(device)
        with torch.no_grad():
            if trunk is not None:
                h = trunk(xb)                      # 추론 모드에서 embed(x) 와 같다
                lg_all.append(model.classifier(h).cpu().numpy())
                ft_all.append(h.cpu().numpy())
            else:
                h = None
                lg_all.append(model(xb).cpu().numpy())
                ft_all.append(model.embed(xb).cpu().numpy())
        t_fwd = _t()
        # ODIN — 온도조정 softmax 의 입력 기울기 방향으로 eps 섭동 후 재점수
        xin = xb.clone().requires_grad_(True)
        (-torch.log_softmax(model(xin) / T, dim=1).max(dim=1).values.sum()).backward()
        with torch.no_grad():
            odin_all.append(S.msp((model(xin - eps * xin.grad.sign()) / T).cpu().numpy()))
        t_odin = _t()
        # MC dropout — **dropout 만** 켠다. model.train() 은 BatchNorm 이동통계까지
        # 갱신해 모델 자체를 바꾼다 (커버리지 0.95 -> 0.687 로 무너졌던 원인).
        for m in drops:
            m.train()
        with torch.no_grad():
            # **패스마다 장치->호스트로 넘기지 않는다.** 전에는 배치당 50번
            # 동기화해서, 패스당 6.9 ms 중 대부분이 전송 대기였다 (측정 2026-12-10).
            # 호출 순서도 마스크 모양도 그대로이므로 dropout 난수열이 같고
            # 결과는 비트 단위로 동일하다 — 사전확약과 무관한 순수 전송 개선이다.
            if trunk is not None:
                Lg = torch.stack([model.classifier(drops[0](h))
                                  for _ in range(npass)]).cpu().numpy()
            else:
                Lg = torch.stack([model(xb) for _ in range(npass)]).cpu().numpy()
        P = _softmax(Lg.reshape(-1, Lg.shape[-1])).reshape(Lg.shape)
        for m in drops:
            m.eval()
        mc_all.append(S.mc_dropout_entropy(P))
        if prof is not None:
            t_mc = _t()
            prof["forward"] = prof.get("forward", 0.0) + (t_fwd - t_b)
            prof["odin"] = prof.get("odin", 0.0) + (t_odin - t_fwd)
            prof["mcdropout"] = prof.get("mcdropout", 0.0) + (t_mc - t_odin)
            prof["batches"] = prof.get("batches", 0) + 1

    t_post = _t()
    lg = np.concatenate(lg_all); ft = np.concatenate(ft_all)
    out = {"msp": S.msp(lg), "energy": S.energy(lg, const["energy"]["T"]),
           "odin": np.concatenate(odin_all),
           "mcdropout": np.concatenate(mc_all)}
    if ref is not None:
        t_m = _t(); out["mahalanobis"] = S.mahalanobis(ft, ref["maha"])
        t_k = _t(); out["knn"] = S.knn(ft, ref["feat"], const["knn"]["k"])
        if prof is not None:
            t_e = _t()
            prof["mahalanobis"] = prof.get("mahalanobis", 0.0) + (t_k - t_m)
            prof["knn"] = prof.get("knn", 0.0) + (t_e - t_k)
    return out, ft, lg


def run(fold, part_dir, out_dir, source, epochs, device="cpu", index=None,
        profile=False):
    t0 = time.time()
    def say(m):
        """즉시 흘린다. 파이프로 넘기면 stdout 이 완전 버퍼링되어,
        프로세스가 강제 종료되면 그때까지의 출력이 전부 사라진다.
        시각을 붙인다 — 어느 단계가 얼마나 걸렸는지가 이 실행의 측정 목적이다."""
        print(f"[{time.strftime('%H:%M:%S')} +{time.time()-t0:7.0f}s] {m}", flush=True)
    _pc = S.constants()
    const, GATE = _pc["constants"], _pc["run_validity"]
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

    say(f"  fold {fold}: 클래스 {n_classes}, isolate {len(iso):,} — 학습 파티션 적재")
    Xtr, ytr, _ = take("train")
    say(f"  학습 {Xtr.shape[0]:,} x {Xtr.shape[1]:,} = {Xtr.nbytes/2**30:.2f} GiB — 학습 시작")
    keep = ytr >= 0
    out = pathlib.Path(out_dir) / f"fold_{fold:02d}"
    out.mkdir(parents=True, exist_ok=True)
    model, losses = train(Xtr[keep], ytr[keep], n_classes, epochs,
                          20261206 + fold, device,
                          ckpt=out / "train_ckpt.pt", say=say)

    # 거리·이웃 점수의 참조집합: 학습 파티션의 특징 (§2.8)
    import torch
    model.eval()
    Xk_src = None if bool(keep.all()) else Xtr[keep]   # 전부 유효하면 복사하지 않는다
    Xk = Xtr if Xk_src is None else Xk_src
    ft_tr = np.concatenate([
        model.embed(torch.from_numpy(Xk[i:i + 64]).unsqueeze(1).to(device)).detach().cpu().numpy()
        for i in range(0, len(Xk), 64)]) if len(Xk) else np.zeros((0, 256), np.float32)
    ref = {"feat": ft_tr,
           "maha": S.fit_mahalanobis(ft_tr, ytr[keep], n_classes)}
    # **학습 행렬을 여기서 버린다.** 이 뒤로는 참조 특징(ft_tr)만 필요한데
    # Xtr 은 272,248 x 6,000 x 4 B = 6.5 GB 다. 호스트가 15 GiB 인 기계에서
    # 이것을 들고 보정·시험 파티션을 또 올리면 남지 않는다 (2026-12-09).
    del Xtr, Xk, Xk_src
    import gc; gc.collect()

    res = {}
    for part in ("cal", "test_in", "test_out"):
        X, y, isorow = take(part)
        say(f"  {part}: {X.shape[0]:,} 스펙트럼 — 점수 산출")
        prof = {} if profile else None
        sc, ft, lg = emit_scores(model, X, const, n_classes, ref, device=device, prof=prof)
        if prof:
            tot = sum(v for k, v in prof.items() if k != "batches")
            say(f"    [프로파일 {part}] 배치 {prof['batches']}, 합 {tot:.1f}s")
            for k in ("forward", "odin", "mcdropout", "mahalanobis", "knn"):
                if k in prof:
                    say(f"      {k:12s} {prof[k]:8.1f}s  {100*prof[k]/tot:5.1f}%")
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
    validity = _validity({k: v[ok] for k, v in cal["scores"].items()}, s_cal, GATE)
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
        "coverage": covs, "validity": validity, "seconds": round(time.time() - t0, 1),
        "source": type(source).__name__, "device": device,
    }, ensure_ascii=False, indent=1))
    return covs, out


def _validity(cal_scores, s_cal, gate):
    r"""실행 유효성 관문 (§2d, 사전확약 2026-12-06).

    점수가 상수이면 유한표본 분위수가 그 상수와 같아져 모든 예측집합이 동일해지고,
    커버리지는 1 로, $\hat\beta$ 는 0 으로 **구성상** 간다. 두 보장이 모델에
    대해 아무것도 말하지 않는 상태다. RKI fold 8 (1 epoch) 에서 실제로 보았다:
    logit 기반 네 점수가 상수, 커버리지 0.97, 기각율 0.

    산포만 본다. 커버리지가 낮다·면적이 낮다는 이유로는 어떤 fold 도 빼지 않는다.
    """
    nd, rng = gate["degenerate_if"]["min_distinct_values"], gate["degenerate_if"]["min_range"]

    def deg(v):
        v = np.asarray(v, dtype=np.float64)
        if v.size == 0:
            return True, 0, 0.0
        d = int(np.unique(v).size)
        r = float(v.max() - v.min())
        return (d < nd or r <= rng), d, r

    per = {}
    for k, v in cal_scores.items():
        bad, d, r = deg(v)
        per[k] = {"degenerate": bool(bad), "distinct": d, "range": r}
    bad, d, r = deg(s_cal)
    per["conformity"] = {"degenerate": bool(bad), "distinct": d, "range": r}

    primary = per[S.PRIMARY]["degenerate"] or per["conformity"]["degenerate"]
    return {"valid": not primary,
            "invalid_cause": ("primary score degenerate on calibration partition"
                              if primary else None),
            "per_score": per,
            "gate": gate["degenerate_if"],
            "evaluated_on": gate["evaluated_on"]}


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
    ap.add_argument("--harmonised", nargs=3, metavar=("H5", "ROWIDX", "META"),
                    help="단일 h5. 단일 deposit 분할과 함께 쓰면 **형식 검증**이지 "
                         "결과가 아니다. 전체 코퍼스는 --dense 를 쓴다.")
    ap.add_argument("--dense", action="append", metavar="H5,ROWIDX", default=[],
                    help="h5 와 row_index 를 쉼표로. 여러 번 줄 수 있다 — 코퍼스는 "
                         "재배포 계층별로 h5 가 쪼개져 있고 분석 집합은 그것들에 "
                         "걸쳐 있다. --meta 와 함께 쓴다.")
    ap.add_argument("--meta", default=None, help="--dense 와 함께 쓰는 메타데이터 parquet")
    ap.add_argument("--source", default=None, help="deposit 제한 (예: RKI)")
    ap.add_argument("--max-isolates", type=int, default=3000,
                    help="0 이면 제한 없음 (본 실행)")
    ap.add_argument("--profile", action="store_true",
                    help="점수 구간별 시간을 잰다. 최적화 판단 전에 쓴다.")
    ap.add_argument("--device", default="cpu",
                    help="cpu 또는 cuda. 6,000 bin · 단위 stride · MC dropout 50패스는 "
                         "CPU 로 비현실적이다.")
    a = ap.parse_args()
    if a.dense or a.harmonised:
        if a.dense:
            if not a.meta:
                sys.exit("--dense 에는 --meta 가 필요하다")
            pairs = [tuple(x.split(",", 1)) for x in a.dense]
            meta = a.meta
        else:
            h5, ri, meta = a.harmonised
            pairs = [(h5, ri)]
        src = HarmonisedSource(pairs, meta, source=a.source)
        if src.n_meta_unmapped:
            print(f"[경고] 분석 대상인데 어느 h5 에도 없는 스펙트럼 "
                  f"{src.n_meta_unmapped:,}개 — h5 를 빠뜨렸는지 확인하라")
        iso, idx, fmeta = load_fold(a.part, a.fold)
        if a.max_isolates:
            rng = np.random.default_rng(0)
            idx = {k: (v if len(v) <= a.max_isolates
                       else rng.choice(v, a.max_isolates, replace=False))
                   for k, v in idx.items()}
        src.bind(iso)
        covs, out = run(a.fold, a.part, a.out, src, a.epochs,
                        device=a.device, index=(iso, idx, fmeta), profile=a.profile)
        print(f"[형식 검증 — 단일 deposit, 결과 아님] fold {a.fold} "
              f"({fmeta['held_out_family']} / {fmeta['held_out_genus']})")
        for k, v in covs.items():
            print(f"  alpha={k}: 커버리지 {v['coverage']:.3f} | "
                  f"내 기각 {v['rejection_in']:.3f} | 밖 기각 {v['rejection_out']:.3f} | "
                  f"여백 중위 {v['margin_out']['median']:+.4f}")
        print(f"  -> {out}")
        return 0
    if not a.synthetic:
        sys.exit("--synthetic 또는 --harmonised 를 지정하라.")

    index, src = synthetic_index(a.part, a.fold, a.max_isolates)
    meta = index[2]
    covs, out = run(a.fold, a.part, a.out, src, a.epochs, device=a.device, index=index)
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
