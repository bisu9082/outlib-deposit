"""outlib · 분할 생성 (§2.2 family-disjoint LOGO + §2.4 3분할)

본문이 요구하는 것만 한다. 선택은 없다 — 모든 임계와 비율은 인자로 받고
기본값은 precommit/본문에 적힌 값이다. 출력은 명시적 인덱스 파일(§2.2).

사용:
  python3 -I scripts/partition.py --meta <spectra_metadata.parquet> --out runs/partitions
"""
import argparse, hashlib, json, pathlib, sys
import numpy as np
import pyarrow.parquet as pq

SEED = 20261206          # 사전 고정. 분할 재현의 유일한 난수원
TRAIN, CAL, TEST = 3, 1, 1   # §2.4 isolate 단위 3/5 · 1/5 · 1/5


def load(meta_path):
    cols = ["spectrum_id", "species", "genus", "family", "isolate_id",
            "site", "instrument", "usable", "mixed_culture", "unreliable_id",
            "source_deposit"]
    t = pq.read_table(meta_path, columns=cols)
    d = {c: t.column(c).to_pylist() for c in cols}
    n0 = len(d["spectrum_id"])
    # code/build_numbers.py 의 필터와 **글자 단위로 동일**해야 한다. 어긋나면
    # 본문 수치(analysis_spectra, folds_5)와 분할이 갈라진다. notna() 의미를
    # 그대로 옮긴다 — 빈 문자열은 결측이 아니다.
    keep = [i for i in range(n0)
            if d["usable"][i] is not False
            and d["species"][i] is not None
            and d["isolate_id"][i] is not None
            and d["mixed_culture"][i] is not True
            and d["unreliable_id"][i] is not True
            and d["family"][i] is not None
            and d["genus"][i] is not None]
    # isolate 당 종 라벨이 유일해야 한다. 아니면 덮을 참라벨이 하나가 아니고,
    # 그런 isolate 가 held-out 과와 보유 과에 걸치면 과를 빼도 같은 물리적
    # isolate 가 학습에 남는다. 혼합배양 배제와 같은 근거(§2.1).
    isp = {}
    for i in keep:
        isp.setdefault(d["isolate_id"][i], set()).add(d["species"][i])
    amb = {k for k, v in isp.items() if len(v) > 1}
    keep = [i for i in keep if d["isolate_id"][i] not in amb]
    return d, keep, n0, len(amb)


def eligible_groups(d, keep, floor):
    """held-out 적격 과. 두 조건을 모두 만족해야 한다.

    (1) 그 과에 속이 하나뿐이다 — 제거하면 과가 학습 라벨공간에서 사라진다.
    (2) 그 과의 속이 **다른 과에도 나타나지 않는다.**

    (2)가 없으면 과를 제거해도 같은 속의 표본이 다른 과 아래 학습에 남는다.
    실측: Eubacterium 이 Eubacteriaceae(73 스펙트럼)와 Anaerovoracaceae(40)에
    걸쳐 있어 Eubacteriaceae fold 는 held-out 속을 학습에서 지우지 못했다.
    집계 단위는 **과**다 — 속 단위로 세면 다른 과의 표본까지 더해진다.
    """
    fam_genera, genus_fams = {}, {}
    fam_iso, fam_spec, fam_n = {}, {}, {}
    for i in keep:
        g, f = d["genus"][i], d["family"][i]
        fam_genera.setdefault(f, set()).add(g)
        genus_fams.setdefault(g, set()).add(f)
        fam_iso.setdefault(f, set()).add(d["isolate_id"][i])
        fam_spec.setdefault(f, set()).add(d["species"][i])
        fam_n[f] = fam_n.get(f, 0) + 1
    out, rejected = [], []
    for f, gs in sorted(fam_genera.items()):
        if len(gs) != 1:
            continue                      # 같은 과의 다른 속이 학습에 남는다
        g = next(iter(gs))
        spill = sorted(genus_fams[g] - {f})
        if spill:                         # 속이 다른 과에도 있다 → 누출
            rejected.append({"family": f, "genus": g, "also_in": spill,
                             "spectra": fam_n[f], "isolates": len(fam_iso[f])})
            continue
        if len(fam_iso[f]) >= floor:
            out.append({"family": f, "genus": g, "spectra": fam_n[f],
                        "isolates": len(fam_iso[f]), "species": len(fam_spec[f])})
    return sorted(out, key=lambda r: (-r["isolates"], r["genus"])), rejected


def split_isolates(isolates, rng):
    """isolate 단위 3/5·1/5·1/5. 스펙트럼이 아니라 isolate를 나눈다(§2.1)."""
    iso = sorted(isolates)
    rng.shuffle(iso)
    n = len(iso)
    n_tr = n * TRAIN // (TRAIN + CAL + TEST)
    n_ca = n * CAL // (TRAIN + CAL + TEST)
    return set(iso[:n_tr]), set(iso[n_tr:n_tr + n_ca]), set(iso[n_tr + n_ca:])


def build(d, keep, groups, out_dir):
    """분할 인덱스를 **isolate 정수 코드**로 저장한다.

    run_storage_spec.md 가 전제한 형식 — isolate 406,729 x 5 B. fold 마다
    스펙트럼 문자열 ID 를 전부 적으면 123 셀에서 5 GB 가 되어 선언한 공개
    패키지 0.31 GB 와 어긋난다. 스펙트럼은 isolate 로부터 결정되므로 중복이다.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    sid2iso = {}
    iso_order, iso_code = [], {}
    for i in keep:
        iso = d["isolate_id"][i]
        if iso not in iso_code:
            iso_code[iso] = len(iso_order); iso_order.append(iso)
        sid2iso[d["spectrum_id"][i]] = iso
    (out_dir / "isolates.json").write_text(
        json.dumps({"_note": "fold 파일의 정수 코드가 가리키는 isolate_id 목록",
                    "n": len(iso_order), "isolate_id": iso_order},
                   separators=(",", ":")) + "\n")

    by_fam, iso_n = {}, {}
    for i in keep:
        by_fam.setdefault(d["family"][i], []).append(i)
        iso_n[d["isolate_id"][i]] = iso_n.get(d["isolate_id"][i], 0) + 1

    folds = []
    for k, grp in enumerate(groups):
        held_fam = grp["family"]
        retained = [i for i in keep if d["family"][i] != held_fam]
        iso_ret = {d["isolate_id"][i] for i in retained}
        rng = np.random.default_rng(SEED + k)
        tr, ca, te = split_isolates(iso_ret, rng)
        held_iso = {d["isolate_id"][i] for i in by_fam.get(held_fam, [])}
        # isolate 당 1문자 배정 코드. 인덱스 목록 3개를 쓰면 fold 당 2.7 MB,
        # 41 fold 에 118 MB 로 선언한 75 MB 를 넘는다. 1문자면 0.4 MB.
        # 순서는 isolates.json 의 순서다.
        CODE = {"train": "0", "cal": "1", "test_in": "2", "test_out": "3"}
        assign = ["4"] * len(iso_order)          # 4 = 이 fold 에서 미사용
        for name, s in (("train", tr), ("cal", ca), ("test_in", te),
                        ("test_out", held_iso)):
            for x in s:
                c = iso_code[x]
                if assign[c] != "4":
                    raise AssertionError(
                        f"fold {k}: isolate {x} 가 이미 배정됨 "
                        f"({assign[c]} -> {CODE[name]}) — 파티션이 겹친다")
                assign[c] = CODE[name]
        part = {"assign": "".join(assign), "codes": CODE,
                "n_isolates": len(iso_order)}
        counts = {n: assign.count(c) for n, c in CODE.items()}
        nspec = {n: sum(iso_n[iso_order[j]] for j in range(len(assign))
                        if assign[j] == c) for n, c in CODE.items()}
        species_train = {d["species"][i] for i in retained
                         if d["isolate_id"][i] in tr}
        fold = {
            "fold": k, "held_out_family": held_fam, "held_out_genus": grp["genus"],
            "held_out_isolates": grp["isolates"], "held_out_species": grp["species"],
            "n_train": nspec["train"], "n_cal": nspec["cal"],
            "n_test_in": nspec["test_in"], "n_test_out": nspec["test_out"],
            "n_iso_train": counts["train"], "n_iso_cal": counts["cal"],
            "n_iso_test_in": counts["test_in"],
            "n_train_species": len(species_train), "seed": SEED + k,
        }
        blob = json.dumps(part, separators=(",", ":"), sort_keys=True).encode()
        fold["sha256"] = hashlib.sha256(blob).hexdigest()
        (out_dir / f"fold_{k:02d}.json").write_bytes(blob)
        folds.append(fold)
    return folds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True)
    ap.add_argument("--out", default="runs/partitions")
    ap.add_argument("--floor", type=int, default=5, help="속 최소 isolate 수 (§2.2)")
    a = ap.parse_args()

    d, keep, n0, n_amb = load(a.meta)
    groups, rejected = eligible_groups(d, keep, a.floor)
    out = pathlib.Path(a.out) / f"floor{a.floor}"
    folds = build(d, keep, groups, out)

    idx = {
        "_note": "family-disjoint LOGO 분할 인덱스. 절차가 아니라 명시적 목록이 산출물(§2.2).",
        "seed_base": SEED, "split_ratio": [TRAIN, CAL, TEST],
        "isolate_floor": a.floor,
        "meta_rows": n0, "analysis_spectra": len(keep),
        "ambiguous_isolates_excluded": n_amb,
        "n_folds": len(folds), "folds": folds,
        "rejected_genus_spans_families": rejected,
    }
    (out / "index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1) + "\n")
    print(f"meta rows {n0} | 분석 스펙트럼 {len(keep)} | 라벨다중 isolate 제외 {n_amb} | fold {len(folds)} | floor {a.floor}")
    for r in rejected:
        print(f"  부적격(속이 과를 걸침): {r['genus']} / {r['family']} "
              f"also_in={r['also_in']} spectra={r['spectra']} isolates={r['isolates']}")
    print(f"  -> {out}/index.json  (+ fold_NN.json {len(folds)}개)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
