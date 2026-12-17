"""
E47 (requested as "E41: low-rank slow-state Kalman smoother"; E41 is taken by the scale-split model).
Expert B upgraded from one OU time scale to fast + low-rank slow states:
    state s_r = [x_r (W fast pixels); u_r (r_s slow coefficients)],  z_r = x_r + B u_r + e_r
    fast: Kf = (1 - ws) sf2 M52(lx) + 1e-9 I, phi_f = exp(-1/ly_f);  slow: diag(ws sf2 lam), phi_s = exp(-1/ly_s)
    B, lam = top r_s eigenpairs of M52(lx_slow), lx_slow = max(40, 4 lx), lam rescaled to mean marginal variance 1.
Selection: stage 1 = final_v3's 1-state OU over LY (ly_0, ll_0); stage 2 grid ly_f in {ly_0, ly_0 // 2 (if ly_0 >= 4)},
ly_s in {32, 64, 128} >= 2 ly_f, ws in {0.15, 0.35, 0.6}; slow state used only if ll_best - ll_0 > 3 nats.

    python e41_slow_state.py test               Phase A: exactness vs a brute-force GP (blocker)
    python e41_slow_state.py run <variant> [--budget S]    variants: B0 (final_v3 fast), B1 (slow state), B0k / B1k
                                                            (Kalman expert alone, ablation)
    python e41_slow_state.py report
Benchmark (Phase B): the 30-image stratified next-gen benchmark (bench_next_gen.cases: 1 test hide seed 42, hyperparameters
without the test pixels, 2 calibration hides, gamma by random subsample) + extra non-lockbox cutoff images (all remaining
AFM / KPFM, up to 3 more each topography / PFM). 0 server calls, 0 lockbox images; final_v3 files are never touched.
Cache: outputs/experiments/e41_slow_state/<variant>/<id>.npz (mean, std, sec, used_slow, ly_f, ly_s, ws, delta_ll).
"""
import dataclasses
import math
import os
import sys
import time

import numpy as np
import torch

import harness as H
import common as C
import bench_next_gen as B

V3 = B.V3
DEV = B.DEV
ROOT = os.path.join(C.DEFAULT_OUT_DIR, "experiments", "e41_slow_state")
LY = (1, 2, 4, 8, 16, 32, 64, 128)
WS = (0.15, 0.35, 0.60)


# ----------------------------------------------------------------------------- model
def slow_basis(W, lx, r_s=16):
    lxs = max(40.0, 4.0 * lx)
    K = V3.matern52_1d(W, lxs, DEV)
    lam, U = torch.linalg.eigh(K)
    lam, U = lam.flip(0)[:r_s].clamp_min(0), U.flip(1)[:, :r_s]
    lam = lam * W / lam.sum()
    return U, lam


@torch.no_grad()
def kalman_rows_slow(z, vis, sf2, lx, sn2, mean, ly_f, ly_s, ws, Bm, lam, smooth=True):
    """-> mu, sd (H, W) numpy and the marginal log-likelihood of the visible pixels."""
    Hh, W = z.shape
    r = Bm.shape[1]
    n = W + r
    dt = torch.float64
    I_W = torch.eye(W, device=DEV, dtype=dt)
    Kf = (1 - ws) * sf2 * V3.matern52_1d(W, lx, DEV) + 1e-9 * I_W
    Ls = ws * sf2 * lam
    pf, ps = math.exp(-1.0 / ly_f), math.exp(-1.0 / ly_s)
    a = torch.cat([torch.full((W,), pf, device=DEV, dtype=dt), torch.full((r,), ps, device=DEV, dtype=dt)])
    P0 = torch.zeros(n, n, device=DEV, dtype=dt)
    P0[:W, :W] = Kf
    P0[W:, W:] = torch.diag(Ls)
    Q = torch.zeros(n, n, device=DEV, dtype=dt)
    Q[:W, :W] = (1 - pf ** 2) * Kf
    Q[W:, W:] = torch.diag((1 - ps ** 2) * Ls)
    Hf = torch.cat([I_W, Bm], 1)
    Y = torch.tensor(z - mean, device=DEV, dtype=dt)
    V = torch.tensor(vis, device=DEV)
    obs = [torch.nonzero(V[i]).squeeze(1) for i in range(Hh)]
    m = torch.zeros(n, device=DEV, dtype=dt)
    P = P0.clone()
    s2 = sn2 + 1e-9
    mf, Pf, mp, Pp, ll = [], [], [], [], 0.0
    for i in range(Hh):
        if i > 0:
            m = a * m
            P = a[:, None] * P * a[None, :] + Q
        mp.append(m); Pp.append(P)
        o = obs[i]
        if o.numel():
            Ho = Hf[o]
            PHt = P @ Ho.T
            S = Ho @ PHt + s2 * torch.eye(o.numel(), device=DEV, dtype=dt)
            L = torch.linalg.cholesky(S)
            innov = Y[i, o] - Ho @ m
            al = torch.cholesky_solve(innov[:, None], L)[:, 0]
            ll += float(-0.5 * innov @ al - torch.log(torch.diagonal(L)).sum() - 0.5 * o.numel() * math.log(2 * math.pi))
            m = m + PHt @ al
            P = P - PHt @ torch.cholesky_solve(PHt.T, L)
            P = 0.5 * (P + P.T)
        mf.append(m); Pf.append(P)
    if not smooth:
        return None, None, ll
    I_n = torch.eye(n, device=DEV, dtype=dt)

    def out(ms, Ps):
        mu = ms[:W] + Bm @ ms[W:]
        var = torch.diagonal(Ps[:W, :W]) + 2 * (Ps[:W, W:] * Bm).sum(1) + ((Bm @ Ps[W:, W:]) * Bm).sum(1)
        return mu, var

    ms, Ps = mf[-1], Pf[-1]
    rows = [out(ms, Ps)]
    for i in range(Hh - 2, -1, -1):
        Lp = torch.linalg.cholesky(Pp[i + 1] + 1e-12 * I_n)
        G = torch.cholesky_solve(a[:, None] * Pf[i], Lp).T          # Pf A^T Pp^-1  (A diagonal)
        ms = mf[i] + G @ (ms - mp[i + 1])
        Ps = Pf[i] + G @ (Ps - Pp[i + 1]) @ G.T
        Ps = 0.5 * (Ps + Ps.T)
        rows.append(out(ms, Ps))
    rows = rows[::-1]
    mu = torch.stack([r_[0] for r_ in rows]).cpu().numpy() + mean
    var = torch.stack([r_[1] for r_ in rows]).clamp_min(0).cpu().numpy() + sn2
    return mu, np.sqrt(var), ll


def slow_expert(z, ctx, hp):
    """two-stage selection + BIC-like gate -> mu, sd, info."""
    sf2, mean = hp.sf2 + hp.sc2, float(z[ctx].mean())
    best0 = None
    for ly in LY:
        ll = V3.kalman_rows(z, ctx, math.exp(-1.0 / ly), sf2, hp.lx, hp.sn2, mean, smooth=False)[2]
        if best0 is None or ll > best0[1]:
            best0 = (ly, ll)
    ly0, ll0 = best0
    Bm, lam = slow_basis(z.shape[1], hp.lx)
    best = None
    for lyf in [ly0] + ([ly0 // 2] if ly0 >= 4 else []):
        for lys in [l for l in (32, 64, 128) if l >= 2 * lyf]:
            for ws in WS:
                ll = kalman_rows_slow(z, ctx, sf2, hp.lx, hp.sn2, mean, lyf, lys, ws, Bm, lam, smooth=False)[2]
                if best is None or ll > best[3]:
                    best = (lyf, lys, ws, ll)
    dll = (best[3] - ll0) if best else -np.inf
    if best and dll > 3.0:
        mu, sd, _ = kalman_rows_slow(z, ctx, sf2, hp.lx, hp.sn2, mean, best[0], best[1], best[2], Bm, lam)
        return mu, sd, dict(used_slow=1, ly_f=best[0], ly_s=best[1], ws=best[2], delta_ll=dll)
    mu, sd, _ = V3.kalman_rows(z, ctx, math.exp(-1.0 / ly0), sf2, hp.lx, hp.sn2, mean)
    return mu, sd, dict(used_slow=0, ly_f=ly0, ly_s=0, ws=0.0, delta_ll=dll)


# ----------------------------------------------------------------------------- Phase A
def test():
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    Hh = W = 16
    z = rng.standard_normal((Hh, W))
    vis = rng.random((Hh, W)) > 0.3
    vis[-5:] = False                                      # 5-row bottom cutoff
    sf2, lx, sn2, mean, lyf, lys, ws = 1.3, 2.5, 0.05, 0.1, 3, 32, 0.35
    Bm, lam = slow_basis(W, lx, r_s=6)
    t0 = time.time()
    mu, sd, ll = kalman_rows_slow(z, vis, sf2, lx, sn2, mean, lyf, lys, ws, Bm, lam)
    ou = lambda l: np.exp(-np.abs(np.subtract.outer(np.arange(Hh), np.arange(Hh))) / l)
    Kf = ((1 - ws) * sf2 * V3.matern52_1d(W, lx, DEV) + 1e-9 * torch.eye(W, device=DEV, dtype=torch.float64)).cpu().numpy()
    Bn, Ln = Bm.cpu().numpy(), (ws * sf2 * lam).cpu().numpy()
    K = np.kron(ou(lyf), Kf) + np.kron(ou(lys), Bn @ np.diag(Ln) @ Bn.T)
    v = vis.ravel()
    y = (z - mean).ravel()[v]
    Kvv = K[np.ix_(v, v)] + (sn2 + 1e-9) * np.eye(v.sum())
    Lc = np.linalg.cholesky(Kvv)
    al = np.linalg.solve(Lc.T, np.linalg.solve(Lc, y))
    Ks = K[:, v]
    mu_b = (Ks @ al).reshape(Hh, W) + mean
    Vb = np.linalg.solve(Lc, Ks.T)
    sd_b = np.sqrt(np.diag(K) - (Vb * Vb).sum(0) + sn2).reshape(Hh, W)
    ll_b = -0.5 * y @ al - np.log(np.diag(Lc)).sum() - 0.5 * v.sum() * math.log(2 * math.pi)
    dm, dsd, dll = np.abs(mu - mu_b).max(), np.abs(sd - sd_b).max(), abs(ll - ll_b)
    print(f"Phase A ({time.time() - t0:.1f}s): max|Δmu| {dm:.2e}  max|Δsd| {dsd:.2e}  |Δll| {dll:.2e}")
    assert dm < 1e-6 and dsd < 1e-6 and dll < 1e-5, "EXACTNESS TEST FAILED"
    print("PASS")


# ----------------------------------------------------------------------------- Phase B
_CASES = None


def cases():
    global _CASES
    if _CASES is None:
        base = B.cases()
        ids = {c["s"].id for c in base}
        extra = []
        for ds, n_max in (("afm_height", 99), ("kpfm", 99), ("topography", 3), ("pfm_amplitude", 3)):
            S = H.samples(ds)
            pool = C.build_pool(S)
            more = sorted([s for s in S if s.kind == "cutoff" and s.id not in B.LOCK and s.id not in ids],
                          key=lambda s: s.id)[:n_max]
            for s in more:
                h_test = C.validation_hides([s], pool, seed=42, n_draws=1)[0][1]
                s2 = dataclasses.replace(s, mask=s.mask | h_test)
                cal = [h for _, h in C.validation_hides([s2], pool, seed=0, n_draws=2)]
                extra.append(dict(ds=ds, s=s, h={"test": h_test, "cal0": cal[0], "cal1": cal[1]}, ctx_bench=~s.mask & ~h_test))
        _CASES = base + extra
    return _CASES


def predict_variant(v, c, E):
    """{hide: (mu, sd)} at the hide pixels (original normalised units) + info of the test hide."""
    if v in ("B0", "B0k"):
        out = {k: (E[f"{k}_mk"], E[f"{k}_sk"]) if v == "B0k" else
               V3.fuse(E[f"{k}_mg"], E[f"{k}_sg"], E[f"{k}_mk"], E[f"{k}_sk"]) for k in B.HIDES}
        return out, dict(used_slow=0, ly_f=0, ly_s=0, ws=0.0, delta_ll=0.0)
    zw, back = B.working(c)
    hp = B.hyper(E)
    out, info = {}, None
    if v == "B1k":                     # ablation only: batched engine (identical results to ~1e-14, kalman_batched.check)
        import kalman_batched as KB
        res = KB.slow_expert_batch(zw, [B.ctx_of(c, k) for k in B.HIDES], hp)
        for k, (mk, sk, inf) in zip(B.HIDES, res):
            h = c["h"][k]
            mk, sk = back(mk, sk)
            out[k] = (mk[h], np.maximum(sk[h], 1e-9))
            if k == "test":
                info = inf
        return out, info
    for k in B.HIDES:
        h = c["h"][k]
        mk, sk, inf = slow_expert(zw, B.ctx_of(c, k), hp)
        mk, sk = back(mk, sk)
        mk, sk = mk[h], np.maximum(sk[h], 1e-9)
        out[k] = (mk, sk) if v == "B1k" else V3.fuse(E[f"{k}_mg"], E[f"{k}_sg"], mk, sk)
        if k == "test":
            info = inf
    return out, info


def run(v, budget):
    t0 = time.time()
    cs = cases()
    todo = [c for c in cs if not os.path.exists(os.path.join(ROOT, v, f"{c['s'].id}.npz"))]
    print(f"{v}: {len(cs) - len(todo)}/{len(cs)} done", flush=True)
    for c in todo:
        if time.time() - t0 > budget:
            print("budget spent; rerun to continue", flush=True)
            return
        E = B.experts(c)
        t1 = time.time()
        pred, info = predict_variant(v, c, E)
        sec = time.time() - t1
        if v == "B0":
            sec = float(E["sec"])
        elif v == "B1":
            sec += sum(float(E[f"{k}_tg"]) for k in B.HIDES)                # + reused GP expert
        mu, sd, g, a = B.calibrate(c, E, pred)
        B.atomic_savez(os.path.join(ROOT, v, f"{c['s'].id}.npz"), mean=mu, std=sd, sec=sec, gamma=g, alpha=a,
                       **{k: np.asarray(x) for k, x in info.items()})
        print(f"  {v} {c['s'].id:20s} {c['s'].kind:15s} {sec:5.1f}s slow {info['used_slow']} "
              f"ly_f {info['ly_f']} ly_s {info['ly_s']} ws {info['ws']} dll {float(info['delta_ll']):.1f}", flush=True)
    print("all done", flush=True)


def score(v):
    from skimage.metrics import structural_similarity
    rows = []
    for c in cases():
        p = os.path.join(ROOT, v, f"{c['s'].id}.npz")
        if not os.path.exists(p):
            continue
        q = np.load(p)
        s, h = c["s"], c["h"]["test"]
        z = np.nan_to_num(s.z)
        R = s.vis_range_z
        m = C.image_metrics(z[h], q["mean"], q["std"], R)
        base = np.where(c["ctx_bench"], z, 0.0)
        T, P = base.copy(), base.copy()
        T[h], P[h] = z[h], q["mean"]
        _, smap = structural_similarity(T, P, data_range=R, gaussian_weights=True, sigma=1.5,
                                        use_sample_covariance=False, full=True)
        rows.append(dict(ds=c["ds"], kind=s.kind, id=s.id, sec=float(q["sec"]), ssim=float(smap[h].mean()),
                         used_slow=int(q["used_slow"]), ws=float(q["ws"]), ly_s=int(q["ly_s"]), dll=float(q["delta_ll"]), **m))
    return rows


def report():
    vs = [v for v in ("B0", "B1", "B0k", "B1k") if os.path.isdir(os.path.join(ROOT, v))]
    S = {v: score(v) for v in vs}
    common = set.intersection(*[{r["id"] for r in S[v]} for v in vs])          # paired: images done in every variant
    S = {v: [r for r in S[v] if r["id"] in common] for v in vs}
    strat = {c["s"].id for c in B.cases()}
    MET = B.MET
    L = ["# E47 — low-rank slow-state Kalman (expert B) vs final_v3 (fast benchmark)\n",
         f"### 1. Master table — 30-image stratified benchmark (kind mean over datasets, equal over 6 kinds)\n",
         "| variant | " + " | ".join(MET) + " | sec/img |", "|---|" + "---|" * (len(MET) + 1)]
    for v in vs:
        a = B.agg([r for r in S[v] if r["id"] in strat])
        L.append(f"| {v} | " + " | ".join(f"{a[x]:.4f}" if x != "psnr" else f"{a[x]:.2f}" for x in MET) + f" | {a['sec']:.1f} |")

    def deltas(rows0, rows1, groups, key):
        T = []
        for g in groups:
            a, b = B.agg(rows0, **{key: g}), B.agg(rows1, **{key: g})
            T.append(f"| {g} ({a['n']}) | {100 * (b['nrmse'] / a['nrmse'] - 1):+.1f}% | {b['ssim'] - a['ssim']:+.3f} | "
                     f"{b['pearson'] - a['pearson']:+.3f} | {100 * (b['crps'] / a['crps'] - 1):+.1f}% | "
                     f"{100 * (b['calib_error'] / a['calib_error'] - 1):+.0f}% | {a['coverage_90']:.3f} → {b['coverage_90']:.3f} | "
                     f"{b['unc_err_corr'] - a['unc_err_corr']:+.3f} |")
        return T
    hdr = "| {} | ΔNRMSE | ΔSSIM | ΔPearson | ΔCRPS | ΔCalErr | Cov90 B0 → B1 | ΔUncErr r |\n|---|---|---|---|---|---|---|---|"
    if "B1" in S:
        L += ["\n### 2. Per mask kind, B1 vs B0 (all benchmark images incl. the extra cutoff ones)\n", hdr.format("kind (n)")]
        L += deltas(S["B0"], S["B1"], C.KINDS, "kind")
        L += ["\n### 3. Per dataset, B1 vs B0 (all benchmark images)\n", hdr.format("dataset (n)")]
        L += deltas(S["B0"], S["B1"], B.DS, "ds")
        cut = [r for r in S["B1"] if r["kind"] == "cutoff"]
        L += ["\n### 4. Cutoff focus (all cutoff images): per dataset\n", hdr.format("cutoff, dataset (n)")]
        for ds in B.DS:
            a = [r for r in S["B0"] if r["kind"] == "cutoff" and r["ds"] == ds]
            if a and any(r["kind"] == "cutoff" and r["ds"] == ds for r in S["B1"]):
                L += deltas(a, [r for r in S["B1"] if r["kind"] == "cutoff" and r["ds"] == ds], [None], "kind")[:1]
                L[-1] = L[-1].replace("| None", f"| {ds}", 1)
        used = [r for r in S["B1"] if r["used_slow"]]
        L.append(f"\nslow state activated (Δll > 3 nats) on {len(used)}/{len(S['B1'])} test hides; "
                 f"ws {sorted({r['ws'] for r in used})}, ly_s {sorted({r['ly_s'] for r in used})}; "
                 f"median Δll {np.median([r['dll'] for r in S['B1']]):.1f}")
        rng = np.random.default_rng(0)
        i0 = {r["id"]: r for r in S["B0"]}
        for x in ("crps", "nrmse"):
            d = np.array([r[x] / i0[r["id"]][x] - 1 for r in S["B1"]])
            bs = [np.mean(rng.choice(d, d.size)) for _ in range(4000)]
            L.append(f"per image Δ{x}: {100 * d.mean():+.1f} % [{100 * np.percentile(bs, 2.5):+.1f}, {100 * np.percentile(bs, 97.5):+.1f}], "
                     f"better on {(d < 0).sum()}/{d.size}")
    if "B1k" in S and "B0k" in S:
        a, b = B.agg([r for r in S["B0k"] if r["id"] in strat]), B.agg([r for r in S["B1k"] if r["id"] in strat])
        L.append(f"\nAblation, Kalman expert alone (30 stratified): CRPS {a['crps']:.4f} → {b['crps']:.4f}, "
                 f"NRMSE {a['nrmse']:.4f} → {b['nrmse']:.4f}")
    txt = "\n".join(L)
    print(txt)
    os.makedirs(ROOT, exist_ok=True)
    open(os.path.join(ROOT, "report.md"), "w").write(txt)
    open(os.path.join(H.LOG_DIR, "e47_slow_state.md"), "w").write(txt)


if __name__ == "__main__":
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", 4)))
    cmd = sys.argv[1]
    if cmd == "test":
        test()
    elif cmd == "run":
        run(sys.argv[2], float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 1e9)
    else:
        report()
