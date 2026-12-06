"""실존 분할의 fold별 캘리브레이션 파티션에서 계층 배정을 재측정 (§2.5).

cal_tiers.py 는 코퍼스 전체에서 cal = floor(iso * 0.20) 이라는 **이상적 비례
배분**을 가정한다. 실제 분할은 fold 마다 isolate 를 무작위로 섞으므로 종별
캘리브레이션 수가 그 값과 다르다. 본문의 13.4 % 가 fold 에서 성립하는 양인지
확인한다. 스펙트럼은 필요하지 않다 — 라벨과 isolate 만 쓴다.
"""
import argparse, json, math, pathlib, sys
import numpy as np
import pyarrow.parquet as pq

ALPHAS = (0.01, 0.05, 0.10)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True)
    ap.add_argument("--part", default="runs/partitions/floor5")
    ap.add_argument("--out", default="results/cal_tiers_realized.json")
    a = ap.parse_args()

    part = pathlib.Path(a.part)
    iso_order = json.loads((part / "isolates.json").read_text())["isolate_id"]
    idx = json.loads((part / "index.json").read_text())

    cols = ["isolate_id", "species", "genus", "usable", "mixed_culture",
            "unreliable_id", "family"]
    t = pq.read_table(a.meta, columns=cols)
    d = {c: t.column(c).to_pylist() for c in cols}
    iso_sp, iso_gen = {}, {}
    for i in range(len(d["isolate_id"])):
        if (d["usable"][i] is False or d["species"][i] is None
                or d["isolate_id"][i] is None or d["mixed_culture"][i] is True
                or d["unreliable_id"][i] is True or d["family"][i] is None
                or d["genus"][i] is None):
            continue
        iso_sp.setdefault(d["isolate_id"][i], set()).add(d["species"][i])
        iso_gen[d["isolate_id"][i]] = d["genus"][i]
    # 라벨 다중 isolate 는 분할에서 이미 제외됐다
    sp_of = {k: next(iter(v)) for k, v in iso_sp.items() if len(v) == 1}
    iso_n_of_sp = {}
    for s in sp_of.values():
        iso_n_of_sp[s] = iso_n_of_sp.get(s, 0) + 1

    rows = []
    for f in idx["folds"]:
        k = f["fold"]
        assign = json.loads((part / f"fold_{k:02d}.json").read_text())["assign"]
        cal_sp, cal_gen = {}, {}
        train_sp = set()
        for j, c in enumerate(assign):
            iso = iso_order[j]
            s = sp_of.get(iso)
            if s is None:
                continue
            if c == "1":                      # cal
                cal_sp[s] = cal_sp.get(s, 0) + 1
                g = iso_gen[iso]; cal_gen[g] = cal_gen.get(g, 0) + 1
            elif c == "0":                    # train
                train_sp.add(s)
        # 학습에 있는 종만 분류 대상이다 — 캘리브레이션에만 있는 종은 덮을 수 없다
        sp_list = sorted(train_sp)
        gen_of_sp = {}
        for iso, s in sp_of.items():
            if s in train_sp:
                gen_of_sp.setdefault(s, iso_gen[iso])
        rec = {"fold": k, "held_out_family": f["held_out_family"],
               "n_train_species": len(sp_list), "tiers": {}}
        for al in ALPHAS:
            need = math.ceil(1 / al) - 1
            t1 = [s for s in sp_list if cal_sp.get(s, 0) >= need]
            rest = [s for s in sp_list if cal_sp.get(s, 0) < need]
            t2 = [s for s in rest if cal_gen.get(gen_of_sp.get(s, ""), 0) >= need]
            t3 = [s for s in rest if s not in set(t2)]
            n = max(len(sp_list), 1)
            iso_tot = max(sum(iso_n_of_sp.get(s, 0) for s in sp_list), 1)
            def ishare(lst):
                return round(100 * sum(iso_n_of_sp.get(s, 0) for s in lst) / iso_tot, 1)
            rec["tiers"][str(al)] = {
                "need": need,
                "species_tier_n": len(t1), "species_tier_pct": round(100 * len(t1) / n, 1),
                "species_tier_iso_pct": ishare(t1),
                "genus_tier_n": len(t2), "genus_tier_pct": round(100 * len(t2) / n, 1),
                "genus_tier_iso_pct": ishare(t2),
                "marginal_n": len(t3), "marginal_pct": round(100 * len(t3) / n, 1),
                "marginal_iso_pct": ishare(t3),
            }
        rows.append(rec)

    out = {"_note": "실존 분할의 fold별 캘리브레이션 파티션에서 계층 배정 재측정. "
                    "cal_tiers.py 의 이상적 비례 배분(floor(iso*0.2))과 대조용.",
           "partition": str(part), "n_folds": len(rows), "alphas": list(ALPHAS),
           "summary": {}, "folds": rows}
    for al in ALPHAS:
        v = {kk: np.array([r["tiers"][str(al)][kk] for r in rows], dtype=float)
             for kk in ("species_tier_pct", "species_tier_iso_pct",
                        "genus_tier_pct", "genus_tier_iso_pct",
                        "marginal_pct", "marginal_iso_pct")}
        out["summary"][str(al)] = {kk: {"min": round(float(x.min()), 1),
                                        "median": round(float(np.median(x)), 1),
                                        "max": round(float(x.max()), 1)}
                                   for kk, x in v.items()}
    pathlib.Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    for al in ALPHAS:
        s = out["summary"][str(al)]
        print(f"alpha={al}  (필요 캘리브레이션 isolate >= {math.ceil(1/al)-1})")
        for kk, lab in (("species_tier", "종 수준 분위수"),
                        ("genus_tier", "속 수준 풀링"),
                        ("marginal", "한계 풀링")):
            q = s[kk + "_pct"]; qi = s[kk + "_iso_pct"]
            print(f"   {lab:<14} 종 중위 {q['median']:5.1f} % ({q['min']:.1f}–{q['max']:.1f}) | "
                  f"isolate 중위 {qi['median']:5.1f} % ({qi['min']:.1f}–{qi['max']:.1f})")
    print(f"\n-> {a.out}  ({len(rows)} fold)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
