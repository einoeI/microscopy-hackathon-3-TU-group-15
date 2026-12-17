"""
Batched Kalman/RTS experts: one pass over the rows for many (hide, hyperparameter) configurations at once.

Exactness: rows with different observed pixels are padded to a common length with dummy observations
(zero loading, zero data, unit noise). A dummy is independent of everything, adds 0 to the gain and log|S|, and its
-0.5 log 2pi is not counted, so every batch member's filter, smoother and log-likelihood are exactly those of
final_v3's kalman_rows / E47's kalman_rows_slow (up to float64 summation order).

    kalman_expert_batch(z, ctxs, hp)      == [V3.kalman_expert(z, c, hp) for c in ctxs]    (+ chosen ly)
    slow_expert_batch(z, ctxs, hp)        == [e41_slow_state.slow_expert(z, c, hp) for c in ctxs]
search_dtype=torch.float32 runs the likelihood search in float32 (the final smoothing pass stays float64).

General engine for new row-wise state-space experiments (kalman_batch): per member a diagonal (b, n) or full (b, n, n)
transition, Q, P0, an optional slow loading Bm shared (W, r) or per member (b, W, r), noise s2 scalar or per member;
members can come from different images (stack_data) and slow blocks of different rank share a batch via pad_slow
(inert dummy states). Verified exact (~1e-14) vs final_v3 kalman_rows, E47 kalman_rows_slow, E48 kalman_rows_dmd
and a brute-force GP. To add a model: write a blocks function returning (a or F, Q, P0[, Bm]) per configuration.

    python kalman_batched.py check [n_images]     equivalence + timing vs the sequential code (E47 benchmark images)
"""
import math
import os
import sys
import time

import numpy as np
import torch

import harness as H  # noqa: F401  (path setup)
import bench_next_gen as B

V3, DEV = B.V3, B.DEV
LY = (1, 2, 4, 8, 16, 32, 64, 128)
WS = (0.15, 0.35, 0.60)
LOG2PI = math.log(2 * math.pi)


@torch.no_grad()
def kalman_batch(Y, VIS, a, Q, P0, Bm, s2, smooth=False, jitter=0.0, dtype=torch.float64):
    """Y: (b, H, W) centred data, VIS: (b, H, W) bool (members may come from different images),
    a: (b, n) diagonal transition or (b, n, n) full transition F, Q, P0: (b, n, n),
    Bm: None (state = the W pixels), (W, r) shared or (b, W, r) per-member slow loading (state = [W pixels; r slow]),
    s2: observation noise, scalar or (b,).
    -> ll (b,) float64 numpy; if smooth also mu, var (b, H, W) numpy (var without the + sn2)."""
    b, Hh, W = Y.shape
    full_F = a.dim() == 3
    n = a.shape[1]
    r = n - W
    Y, a, Q, P = Y.to(dtype), a.to(dtype), Q.to(dtype), P0.to(dtype).clone()
    Bt = None
    if Bm is not None:
        Bt = torch.as_tensor(Bm, device=DEV).to(dtype)
        Bt = Bt.expand(b, W, r) if Bt.dim() == 2 else Bt
    s2 = torch.as_tensor(np.asarray(s2.cpu() if torch.is_tensor(s2) else s2, dtype=np.float64), device=DEV).to(dtype).expand(b)[:, None]  # pass float64 values
    m = torch.zeros(b, n, device=DEV, dtype=dtype)
    ll = torch.zeros(b, device=DEV, dtype=torch.float64)
    cnt_all = VIS.sum(2).to(torch.float64)                                  # (b, H)
    order_all = torch.argsort((~VIS).to(torch.int8), dim=2, stable=True)   # observed pixels first, in index order
    kmax = VIS.sum(2).max(0).values.tolist()
    mf, Pf, mp, Pp = [], [], [], []
    for i in range(Hh):
        if i > 0:
            if full_F:
                m = (a @ m[..., None])[..., 0]
                P = a @ P @ a.transpose(1, 2) + Q
                P = 0.5 * (P + P.transpose(1, 2))
            else:
                m = a * m
                P = a[:, :, None] * P * a[:, None, :] + Q
        if smooth:
            mp.append(m); Pp.append(P)
        k = kmax[i]
        if k:
            o = order_all[:, i, :k]                                         # (b, k)
            w = torch.gather(VIS[:, i], 1, o).to(dtype)                     # 1 = real, 0 = dummy
            # PHt = P H^T with H = [I_W[o], Bm[o]] (rows scaled by w)
            PHt = torch.gather(P[:, :, :W], 2, o[:, None, :].expand(b, n, k))
            if r:
                Bo = torch.gather(Bt, 1, o[:, :, None].expand(b, k, r))     # (b, k, r)
                PHt = PHt + P[:, :, W:] @ Bo.transpose(1, 2)
            PHt = PHt * w[:, None, :]
            HPHt = torch.gather(PHt[:, :W, :], 1, o[:, :, None].expand(b, k, k))
            if r:
                HPHt = HPHt + Bo @ PHt[:, W:, :]
            S = HPHt * w[:, :, None] + torch.diag_embed(s2 * w + (1 - w))   # dummies: unit noise, no loading
            L = torch.linalg.cholesky(S)
            Hm = torch.gather(m[:, :W], 1, o)
            if r:
                Hm = Hm + (Bo @ m[:, W:, None])[..., 0]
            innov = (torch.gather(Y[:, i], 1, o) - Hm) * w
            al = torch.cholesky_solve(innov[..., None], L)[..., 0]
            ll += (-0.5 * (innov * al).sum(1) - torch.log(torch.diagonal(L, dim1=1, dim2=2)).sum(1)).double() \
                - 0.5 * cnt_all[:, i] * LOG2PI
            m = m + (PHt @ al[..., None])[..., 0]
            P = P - PHt @ torch.cholesky_solve(PHt.transpose(1, 2), L)
            P = 0.5 * (P + P.transpose(1, 2))
        if smooth:
            mf.append(m); Pf.append(P)
    if not smooth:
        return ll.cpu().numpy()
    In = jitter * torch.eye(n, device=DEV, dtype=dtype)

    def out(ms, Ps):
        mu = ms[:, :W]
        var = torch.diagonal(Ps[:, :W, :W], dim1=1, dim2=2)
        if r:
            mu = mu + (Bt @ ms[:, W:, None])[..., 0]
            var = var + 2 * (Ps[:, :W, W:] * Bt).sum(2) + ((Bt @ Ps[:, W:, W:]) * Bt).sum(2)
        return mu, var

    ms, Ps = mf[-1], Pf[-1]
    rows = [out(ms, Ps)]
    for i in range(Hh - 2, -1, -1):
        Lp = torch.linalg.cholesky(Pp[i + 1] + In)
        FP = a @ Pf[i] if full_F else a[:, :, None] * Pf[i]
        G = torch.cholesky_solve(FP, Lp).transpose(1, 2)                  # Pf F^T Pp^-1
        ms = mf[i] + (G @ (ms - mp[i + 1])[..., None])[..., 0]
        Ps = Pf[i] + G @ (Ps - Pp[i + 1]) @ G.transpose(1, 2)
        Ps = 0.5 * (Ps + Ps.transpose(1, 2))
        rows.append(out(ms, Ps))
    rows = rows[::-1]
    mu = torch.stack([x[0] for x in rows], 1).cpu().numpy()
    var = torch.stack([x[1] for x in rows], 1).clamp_min(0).cpu().numpy()
    return ll.cpu().numpy(), mu, var


# ----------------------------------------------------------------------------- model blocks
def _t(x, dtype=torch.float64):
    return torch.as_tensor(x, device=DEV, dtype=dtype)


def one_state_blocks(W, sf2, lx, lys):
    Kc = sf2 * V3.matern52_1d(W, lx, DEV) + 1e-9 * torch.eye(W, device=DEV, dtype=torch.float64)
    ph = _t([math.exp(-1.0 / ly) for ly in lys])
    a = ph[:, None].expand(len(lys), W).contiguous()
    Q = (1 - ph ** 2)[:, None, None] * Kc
    P0 = Kc.expand(len(lys), W, W).contiguous()
    return a, Q, P0


def slow_blocks(W, sf2, lx, cfgs, lam):
    """cfgs: list of (ly_f, ly_s, ws) -> a, Q, P0 for the [W fast; r slow] state (E47 parameterisation)."""
    r = lam.numel()
    M = V3.matern52_1d(W, lx, DEV)
    I_W = torch.eye(W, device=DEV, dtype=torch.float64)
    A, Qs, Ps = [], [], []
    for lyf, lys, ws in cfgs:
        Kf = (1 - ws) * sf2 * M + 1e-9 * I_W
        Ls = ws * sf2 * lam
        pf, ps = math.exp(-1.0 / lyf), math.exp(-1.0 / lys)
        A.append(torch.cat([_t([pf] * W), _t([ps] * r)]))
        P0 = torch.zeros(W + r, W + r, device=DEV, dtype=torch.float64)
        P0[:W, :W], P0[W:, W:] = Kf, torch.diag(Ls)
        Q = torch.zeros_like(P0)
        Q[:W, :W], Q[W:, W:] = (1 - pf ** 2) * Kf, torch.diag((1 - ps ** 2) * Ls)
        Qs.append(Q); Ps.append(P0)
    return torch.stack(A), torch.stack(Qs), torch.stack(Ps)


def stack_data(zs, ctxs, means, rep=None):
    """several images / contexts (all H x W): (z_j - mean_j, ctx_j), each repeated rep[j] times."""
    rep = rep or [1] * len(zs)
    Y = torch.cat([_t(z - mu).expand(k, *z.shape) for z, mu, k in zip(zs, means, rep)])
    V = torch.cat([torch.as_tensor(c, device=DEV).expand(k, *c.shape) for c, k in zip(ctxs, rep)])
    return Y, V


def pad_slow(F, Q, P0, Bm, r_max):
    """pad a slow block of rank r < r_max with inert dummy states (zero loading, zero transition, unit noise/prior),
    so members with different slow ranks share one batch; exact. F, Q, P0: (n, n) with n = W + r; Bm: (W, r)."""
    W, r = Bm.shape
    n2 = W + r_max
    F2, Q2, P2 = (torch.zeros(n2, n2, device=DEV, dtype=torch.float64) for _ in range(3))
    for X2, X in ((F2, F), (Q2, Q), (P2, P0)):
        X2[:W + r, :W + r] = _t(X)
    idx = torch.arange(W + r, n2, device=DEV)
    Q2[idx, idx] = 1.0
    P2[idx, idx] = 1.0
    B2 = torch.zeros(W, r_max, device=DEV, dtype=torch.float64)
    B2[:, :r] = _t(Bm)
    return F2, Q2, P2, B2


def _data(z, ctxs, means, rep):
    """stack (z - mean_h, ctx_h) for every hide h, each repeated rep[h] times."""
    Y = torch.cat([_t(z - mu).expand(k, *z.shape) for mu, k in zip(means, rep)])
    V = torch.cat([torch.as_tensor(c, device=DEV).expand(k, *z.shape) for c, k in zip(ctxs, rep)])
    return Y, V


def _chunks(b, n, W, budget_gb=6.0):
    """batch members per pass so that the per-row work tensors stay well inside GPU memory."""
    per = 8.0 * (3 * n * n + 2 * n * W) / 1e9
    return max(1, int(budget_gb / per))


def search(z, ctxs, means, blocks_per_hide, Bm, s2, dtype):
    """blocks_per_hide: list over hides of (a, Q, P0) with c_h configurations -> list of ll arrays."""
    rep = [x[0].shape[0] for x in blocks_per_hide]
    a = torch.cat([x[0] for x in blocks_per_hide])
    Q = torch.cat([x[1] for x in blocks_per_hide])
    P0 = torch.cat([x[2] for x in blocks_per_hide])
    Y, V = _data(z, ctxs, means, rep)
    step = _chunks(a.shape[0], a.shape[1], z.shape[1])
    ll = np.concatenate([kalman_batch(Y[j:j + step], V[j:j + step], a[j:j + step], Q[j:j + step], P0[j:j + step],
                                      Bm, s2, dtype=dtype) for j in range(0, a.shape[0], step)])
    return np.split(ll, np.cumsum(rep)[:-1])


def kalman_expert_batch(z, ctxs, hp, search_dtype=torch.float64):
    """final_v3's Kalman expert for several contexts of one image -> [(mu, sd, ly)]."""
    sf2, W = hp.sf2 + hp.sc2, z.shape[1]
    means = [float(z[c].mean()) for c in ctxs]
    blk = one_state_blocks(W, sf2, hp.lx, LY)
    lls = search(z, ctxs, means, [blk] * len(ctxs), None, hp.sn2, search_dtype)
    lys = [LY[int(np.argmax(l))] for l in lls]
    a, Q, P0 = one_state_blocks(W, sf2, hp.lx, lys)
    Y, V = _data(z, ctxs, means, [1] * len(ctxs))
    _, mu, var = kalman_batch(Y, V, a, Q, P0, None, hp.sn2, smooth=True, jitter=1e-9)
    return [(mu[j] + means[j], np.sqrt(var[j] + hp.sn2), lys[j]) for j in range(len(ctxs))]


def slow_expert_batch(z, ctxs, hp, search_dtype=torch.float64):
    """E47's slow-state expert (two-stage search, Delta ll > 3 gate) for several contexts -> [(mu, sd, info)]."""
    import e41_slow_state as S1
    sf2, W = hp.sf2 + hp.sc2, z.shape[1]
    means = [float(z[c].mean()) for c in ctxs]
    lls0 = search(z, ctxs, means, [one_state_blocks(W, sf2, hp.lx, LY)] * len(ctxs), None, hp.sn2, search_dtype)
    ly0 = [LY[int(np.argmax(l))] for l in lls0]
    ll0 = [float(np.max(l)) for l in lls0]
    Bm, lam = S1.slow_basis(W, hp.lx)
    grids = [[(lyf, lys, ws) for lyf in [l0] + ([l0 // 2] if l0 >= 4 else [])
              for lys in (32, 64, 128) if lys >= 2 * lyf for ws in WS] for l0 in ly0]
    has = [j for j, g in enumerate(grids) if g]
    lls1 = search(z, [ctxs[j] for j in has], [means[j] for j in has],
                  [slow_blocks(W, sf2, hp.lx, grids[j], lam) for j in has], Bm, hp.sn2 + 1e-9, search_dtype) if has else []
    best = {j: (grids[j][int(np.argmax(l))], float(np.max(l))) for j, l in zip(has, lls1)}
    out = [None] * len(ctxs)
    slow = [j for j in has if best[j][1] - ll0[j] > 3.0]
    fast = [j for j in range(len(ctxs)) if j not in slow]
    if slow:
        a, Q, P0 = slow_blocks(W, sf2, hp.lx, [best[j][0] for j in slow], lam)
        Y, V = _data(z, [ctxs[j] for j in slow], [means[j] for j in slow], [1] * len(slow))
        _, mu, var = kalman_batch(Y, V, a, Q, P0, Bm, hp.sn2 + 1e-9, smooth=True, jitter=1e-12)
        for q, j in enumerate(slow):
            (lyf, lys, ws), llb = best[j]
            out[j] = (mu[q] + means[j], np.sqrt(var[q] + hp.sn2),
                      dict(used_slow=1, ly_f=lyf, ly_s=lys, ws=ws, delta_ll=llb - ll0[j]))
    if fast:
        a, Q, P0 = one_state_blocks(W, sf2, hp.lx, [ly0[j] for j in fast])
        Y, V = _data(z, [ctxs[j] for j in fast], [means[j] for j in fast], [1] * len(fast))
        _, mu, var = kalman_batch(Y, V, a, Q, P0, None, hp.sn2, smooth=True, jitter=1e-9)
        for q, j in enumerate(fast):
            dll = best[j][1] - ll0[j] if j in best else -np.inf
            out[j] = (mu[q] + means[j], np.sqrt(var[q] + hp.sn2),
                      dict(used_slow=0, ly_f=ly0[j], ly_s=0, ws=0.0, delta_ll=dll))
    return out


# ----------------------------------------------------------------------------- check
def check(n_img):
    import e41_slow_state as S1
    cs = S1.cases()
    idx = np.linspace(0, len(cs) - 1, n_img).round().astype(int)
    rows = []
    for c in [cs[i] for i in idx]:
        E = B.experts(c)
        hp = B.hyper(E)
        zw, _ = B.working(c)
        ctxs = [B.ctx_of(c, k) for k in B.HIDES]
        sync = lambda: torch.cuda.synchronize() if DEV != "cpu" else None
        sync(); t = time.time()
        ref1 = [V3.kalman_expert(zw, x, hp) for x in ctxs]; sync(); t_ref1 = time.time() - t
        t = time.time(); new1 = kalman_expert_batch(zw, ctxs, hp); sync(); t_new1 = time.time() - t
        t = time.time(); f32 = kalman_expert_batch(zw, ctxs, hp, torch.float32); sync(); t_f32 = time.time() - t
        t = time.time(); ref2 = [S1.slow_expert(zw, x, hp) for x in ctxs]; sync(); t_ref2 = time.time() - t
        t = time.time(); new2 = slow_expert_batch(zw, ctxs, hp); sync(); t_new2 = time.time() - t
        t = time.time(); s32 = slow_expert_batch(zw, ctxs, hp, torch.float32); sync(); t_s32 = time.time() - t
        d = lambda A, Bb: max(max(np.abs(x[0] - y[0]).max(), np.abs(x[1] - y[1]).max()) for x, y in zip(A, Bb))
        key2 = lambda o: [(x[2]["used_slow"], x[2]["ly_f"], x[2]["ly_s"], x[2]["ws"]) for x in o]
        row = dict(id=c["s"].id, d1=d(ref1, new1), d2=d(ref2, new2),
                   same32_1=[x[2] for x in new1] == [x[2] for x in f32], d32_1=d(new1, f32),
                   same32_2=key2(new2) == key2(s32), d32_2=d(new2, s32),
                   dll=max(abs(x[2]["delta_ll"] - y[2]["delta_ll"]) for x, y in zip(ref2, new2) if np.isfinite(x[2]["delta_ll"])),
                   t=(t_ref1, t_new1, t_f32, t_ref2, t_new2, t_s32))
        rows.append(row)
        print(f"{row['id']:20s} v3 expert: Δ {row['d1']:.1e} t {t_ref1:5.1f} → {t_new1:4.1f} (f32 {t_f32:4.1f}, same ly {row['same32_1']}, Δ {row['d32_1']:.1e}) | "
              f"slow: Δ {row['d2']:.1e} Δll {row['dll']:.1e} t {t_ref2:5.1f} → {t_new2:4.1f} (f32 {t_s32:4.1f}, same cfg {row['same32_2']}, Δ {row['d32_2']:.1e})",
              flush=True)
    T = np.array([r["t"] for r in rows]).sum(0)
    print(f"\nTOTAL v3 Kalman expert {T[0]:.0f}s → batched f64 {T[1]:.0f}s ({T[0] / T[1]:.1f}×), f32 search {T[2]:.0f}s ({T[0] / T[2]:.1f}×)")
    print(f"TOTAL E47 slow expert  {T[3]:.0f}s → batched f64 {T[4]:.0f}s ({T[3] / T[4]:.1f}×), f32 search {T[5]:.0f}s ({T[3] / T[5]:.1f}×)")
    print(f"max Δ (f64 batched vs sequential): v3 {max(r['d1'] for r in rows):.1e}, slow {max(r['d2'] for r in rows):.1e}, "
          f"Δll {max(r['dll'] for r in rows):.1e}")
    print(f"f32 search picks the same configuration: v3 {sum(r['same32_1'] for r in rows)}/{len(rows)}, "
          f"slow {sum(r['same32_2'] for r in rows)}/{len(rows)} images")


if __name__ == "__main__":
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", 4)))
    if sys.argv[1] == "check":
        check(int(sys.argv[2]) if len(sys.argv) > 2 else 12)
