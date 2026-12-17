"""
E44: does choosing the E36 activity weight gamma on a RANDOM 4000-pixel subsample of each calibration hide (B) beat the
current first-4000-pixels slice (A)? Hide pixels are stored in row-major order, so A scores only the top ~15 of the 77
rows of a cutoff hide (and the top 60-80 % of scan_lines / random_lines / dropped_pixels hides).
Protocol (as the final_v3 lockbox pass, on NON-lockbox images): targets = the 2 seed-0 hides of each image; gamma and
alpha chosen on the image's OTHER hide draws (cutoff: no distinct draw -> other images of the same kind). Datasets with
E36: afm_height, pfm_amplitude, topography, kpfm. Also: how many images change gamma in the submission (all 6 draws).
Gate: adopt (final_v3.1) if CRPS and CalErr do not get worse overall (CI) and cutoff CRPS improves.
"""
import json
import os

import numpy as np

import harness as H
import run_queue as Q
from e36_activity_std import crps_g, GAMMAS
from final_v3 import _calib_set

DS = ["kpfm", "afm_height", "pfm_amplitude", "topography"]
LOCK = set(json.load(open(os.path.join(H.LOG_DIR, "lockbox.json")))["ids"])


def choose_gamma_random(own):
    rng = np.random.default_rng(0)
    idx = [rng.choice(q["y"].size, 4000, replace=False) if q["y"].size > 4000 else slice(None) for q in own]

    def score(g):
        a = Q.fit_scale(own, g)
        return np.mean([crps_g(q["y"][i], q["mu"][i], a * q["sd"][i] * (1 + g * q["a"][i])) for q, i in zip(own, idx)])
    return min(GAMMAS, key=score)


def main():
    A, B, rows, changes = [], [], [], {}
    for ds in DS:
        f, hz = Q.add_activity(*Q.recs6(ds)), None
        f = [r for r in f if r["id"] not in LOCK]
        a_ds, b_ds = [], []
        for r in f:
            if r["draw"] >= 10:
                continue
            own = _calib_set(r, f, f)
            ga, gb = Q.choose_gamma(own), choose_gamma_random(own)
            a_ds.append(r | {"sd": r["sd"] * Q.fit_scale(own, ga) * (1 + ga * r["a"]), "g": ga})
            b_ds.append(r | {"sd": r["sd"] * Q.fit_scale(own, gb) * (1 + gb * r["a"]), "g": gb})
        # the submission's choice: all 6 draws of the image
        for sid in sorted({r["id"] for r in f}):
            own = [q for q in f if q["id"] == sid]
            ga, gb = Q.choose_gamma(own), choose_gamma_random(own)
            changes[sid] = (own[0]["kind"], ga, gb)
        A += a_ds; B += b_ds
        r, pk = H.compare(a_ds, b_ds, metrics=("nrmse", "crps", "calib_error", "coverage_90", "unc_err_corr"))
        cut = r_cut = None
        ca = [q for q in a_ds if q["kind"] == "cutoff"]
        if ca:
            r_cut = H.compare(ca, [q for q in b_ds if q["kind"] == "cutoff"], metrics=("crps", "calib_error", "coverage_90"))[0]
        f2 = lambda m, rr: f"{rr[m][2]:+.4f} [{rr[m][3]:+.4f}, {rr[m][4]:+.4f}]"
        rows.append(f"| {ds} | {len({q['id'] for q in a_ds})} | {f2('crps', r)} | {f2('calib_error', r)} | {f2('|cov90-0.9|', r)} | "
                    f"{f2('unc_err_corr', r)} | " + (f"{r_cut['crps'][2]:+.5f} / {r_cut['calib_error'][2]:+.4f}" if r_cut else "–") + " |")
        print(ds, "done", flush=True)
    r, pk = H.compare(A, B, metrics=("nrmse", "crps", "calib_error", "coverage_90", "unc_err_corr"))
    ch = [(sid, k, a, b) for sid, (k, a, b) in changes.items() if a != b]
    by_kind = {}
    for _, k, a, b in ch:
        by_kind[k] = by_kind.get(k, 0) + 1
    kinds_tot = {}
    for sid, (k, a, b) in changes.items():
        kinds_tot[k] = kinds_tot.get(k, 0) + 1
    per_kind_targets = {}
    for k in sorted({q["kind"] for q in A}):
        rk = H.compare([q for q in A if q["kind"] == k], [q for q in B if q["kind"] == k], metrics=("crps", "calib_error"))[0]
        per_kind_targets[k] = (rk["crps"][2], rk["calib_error"][2])
    txt = ("E44 — gamma chosen on a random 4000-pixel subsample (B) vs the first 4000 pixels (A); non-lockbox images, "
           "targets = seed-0 hides, gamma/alpha from the other draws. Δ = B − A.\n\n"
           "| dataset | images | ΔCRPS | ΔCalErr | Δ\\|Cov90−0.9\\| | ΔUncErr r | cutoff ΔCRPS / ΔCalErr |\n|---|---|---|---|---|---|---|\n"
           + "\n".join(rows) + "\n\n#### ALL (4 datasets)\n\n" + H.fmt_compare(r, "slice (A)", "random (B)")
           + "\n\nper kind ΔCRPS / ΔCalErr: " + ", ".join(f"{k} {c:+.5f} / {e:+.4f}" for k, (c, e) in per_kind_targets.items())
           + f"\n\nsubmission gamma (6 draws) changes A → B: {len(ch)} / {len(changes)} non-lockbox images; by kind "
           + ", ".join(f"{k} {by_kind.get(k, 0)}/{n}" for k, n in sorted(kinds_tot.items()))
           + "\n" + "; ".join(f"{sid} {a:g}→{b:g}" for sid, k, a, b in ch))
    print(txt)
    open(os.path.join(H.LOG_DIR, "e44_gamma_subsample.md"), "w").write(txt)


if __name__ == "__main__":
    main()
