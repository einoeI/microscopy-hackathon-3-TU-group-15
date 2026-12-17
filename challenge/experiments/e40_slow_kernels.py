"""
E40 = final_v3 plan, Phase 3: smoother scan-line Kalman (Matern-3/2, 2 states; Matern-5/2, 3 states) as drop-in
replacements for the OU (Matern-1/2) slow axis, in the full pipeline: GP + new Kalman + fusion + per-image
self-calibration (image_xdraw). Datasets: afm_height, pfm_amplitude, topography, kpfm. LOCKBOX IMAGES EXCLUDED.

Arms (Kalman expert):  ou (= final_v2, cache 'kalman'), m32, m52, and sel = per image the nu with the highest likelihood
on the real mask (from E30, no hide data used).  ell per hide by likelihood on its context, grid {1,2,4,8,16,32}.
Restart-proof: one cache file per (variant, hide); `python e40_slow_kernels.py run --budget 540` then `report`.
Gate: winning variant improves NRMSE and CRPS on AFM / PFM / topography without degrading cutoff NRMSE, CRPS or Cov90.
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import torch

import harness as H
import common as C
from kalman import FixedHyper
from kalman_ss import smoother
from e12_router import fuse

DS = ["kpfm", "afm_height", "pfm_amplitude", "topography"]
ELL = (1, 2, 4, 8, 16, 32)
FH = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
LOCK = set(json.load(open(os.path.join(H.LOG_DIR, "lockbox.json")))["ids"])
VAR = {"m32": "3/2", "m52": "5/2"}


def path(v, sid, d):
    return os.path.join(H.CACHE, f"e40_{v}", f"{sid}_d{d}.npz")


def run(budget):
    t0 = time.time()
    todo = [(v, ds, s, d, h) for ds in DS for s, d, h in H.hides(ds, 2) if s.id not in LOCK for v in VAR]
    left = [t for t in todo if not os.path.exists(path(t[0], t[2].id, t[3]))]
    print(f"{len(todo) - len(left)}/{len(todo)} done", flush=True)
    for v, ds, s, d, h in left:
        if time.time() - t0 > budget:
            print("budget spent; rerun to continue", flush=True)
            return False
        z = np.nan_to_num(s.z)
        ctx = ~s.mask & ~h
        hp = FH.hyper(s, z)
        sf2, mean = hp.sf2 + hp.sc2, float(z[ctx].mean())
        lls = {e: smoother(z, ctx, VAR[v], e, sf2, hp.lx, hp.sn2, mean, smooth=False, device="cuda")[2] for e in ELL}
        e = max(lls, key=lls.get)
        mu, sd, _ = smoother(z, ctx, VAR[v], e, sf2, hp.lx, hp.sn2, mean, device="cuda")
        p = path(v, s.id, d)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "wb") as fh:
            np.savez(fh, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), ll=lls[e], ell=e)
        os.replace(p + ".tmp", p)
    print("all done", flush=True)
    return True


def load_variant(v, ds):
    out = []
    for s, d, h in H.hides(ds, 2):
        if s.id in LOCK:
            continue
        q = np.load(path(v, s.id, d))
        out.append(dict(id=s.id, kind=s.kind, draw=d, y=q["y"], mu=q["mu"], sd=q["sd"], R=s.vis_range_z, ell=float(q["ell"])))
    return out


def report():
    e30 = pd.read_csv(os.path.join(H.LOG_DIR, "e30_slow_kernel_ll.csv")).set_index("id")
    best_nu = {sid: max(("1/2", "3/2", "5/2"), key=lambda n: r[f"ll_{n}"]) for sid, r in e30.iterrows()}
    cal = lambda r: H.calibrate(r, "image_xdraw")
    mets = ("nrmse", "crps", "coverage_90", "calib_error")
    arms, per_ds = {}, {}
    for ds in DS:
        g = [r for r in H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz")) if r["id"] not in LOCK]
        ou = [r for r in H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz")) if r["id"] not in LOCK]
        V = {"ou": ou, "m32": load_variant("m32", ds), "m52": load_variant("m52", ds)}
        V["sel"] = [{"1/2": a, "3/2": b, "5/2": c}[best_nu[a["id"]]] for a, b, c in zip(V["ou"], V["m32"], V["m52"])]
        per_ds[ds] = {k: cal(fuse(g, x)) for k, x in V.items()}
    lines = ["E40 / Phase 3 — non-lockbox images only; full pipeline (GP + Kalman variant + fusion + per-image self-calibration).",
             "Δ = variant − OU (final_v2), paired bootstrap 95 % CI.\n"]
    for v in ("m32", "m52", "sel"):
        lines.append(f"\n#### {v} vs ou\n\n| dataset | ΔNRMSE | ΔCRPS | ΔCalErr | Δ|Cov90−0.9| | cutoff ΔNRMSE | cutoff ΔCRPS | cutoff Cov90 ou → {v} | lakes ΔNRMSE | lakes ΔCRPS |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for ds in DS + [f"ALL ({len(DS)} datasets)", "AFM+PFM+topo"]:
            sel = DS if ds.startswith("ALL") else ([x for x in ("afm_height", "pfm_amplitude", "topography") if x in DS] if ds.startswith("AFM") else [ds])
            a = sum((per_ds[x]["ou"] for x in sel), [])
            b = sum((per_ds[x][v] for x in sel), [])
            r = H.compare(a, b, metrics=mets)[0]
            f = lambda m: f"{r[m][2]:+.4f} [{r[m][3]:+.4f}, {r[m][4]:+.4f}]"
            kind = lambda K, recs: [q for q in recs if q["kind"] == K]
            cut = H.compare(kind("cutoff", a), kind("cutoff", b), metrics=("nrmse", "crps"))[0] if kind("cutoff", a) else None
            cov = lambda recs: float(np.mean([m["coverage_90"] for _, m in H.per_image(recs).values()]))
            lak = H.compare(kind("lakes", a), kind("lakes", b), metrics=("nrmse", "crps"))[0] if kind("lakes", a) else None
            cs = (f"{cut['nrmse'][2]:+.4f} | {cut['crps'][2]:+.4f} | {cov(kind('cutoff', a)):.3f} → {cov(kind('cutoff', b)):.3f}"
                  if cut else "– | – | –")
            ls = f"{lak['nrmse'][2]:+.4f} | {lak['crps'][2]:+.4f}" if lak else "– | –"
            lines.append(f"| {ds} | {f('nrmse')} | {f('crps')} | {f('calib_error')} | {f('|cov90-0.9|')} | {cs} | {ls} |")
    ells = {v: [q["ell"] for ds in DS for q in load_variant(v, ds)] for v in ("m32", "m52")}
    lines.append("\nchosen slow length ell (median): " + ", ".join(f"{v}: {np.median(e):g}" for v, e in ells.items()))
    lines.append("sel: per-image nu from E30 likelihood: " + str(pd.Series([best_nu[q['id']] for ds in DS for q in per_ds[ds]['sel']]).value_counts().to_dict()))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e40_slow_kernels.md"), "w").write(txt)


if __name__ == "__main__":
    torch.set_num_threads(4)
    if sys.argv[1] == "run":
        b = float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 540
        run(b)
    else:
        report()
