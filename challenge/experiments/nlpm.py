"""
Non-local patch matching (NLPM) inpainting with uncertainty.

For every target pixel: take the (2r+1)^2 patch around it, compare it - on the pixels visible in
BOTH patches - with the patch around every visible pixel of the image, keep the K best matches.
    mean = weighted mean of the matches' centre values
    var  = weighted variance of those values + mean matching residual (per pixel)
Periodic structure (atomic lattices, moire) is copied from its repeats instead of smoothed.

Masked distances for a whole batch of targets are four matrix products:
    D = [ (m_t p^2) m_c^T - 2 (m_t p)(m_c q)^T + m_t (m_c q^2)^T ] / (m_t m_c^T)
Pixels whose patch has too few visible pixels (deep in a lake or a cutoff) are flagged
in `ok` = False so the caller can fall back to another method.
"""

import numpy as np
import torch
import torch.nn.functional as F


def _patches(x, r):
    """(H, W) tensor -> (H*W, (2r+1)^2) patches, zero padded."""
    k = 2 * r + 1
    return F.unfold(x[None, None], k, padding=r)[0].T.contiguous()


@torch.no_grad()
def nlpm(z, ctx, tgt, r=4, K=16, min_vis=0.25, max_cand=40000, batch=2048, h_scale=1.0,
         exclude=None, device="cuda", seed=0):
    """
    z: (H,W) normalised image; ctx: visible pixels usable; tgt: pixels to predict.
    -> mu, sd, ok  (full-size arrays; ok=True where the patch had enough visible pixels)
    exclude: optional radius; candidates within it of the target are skipped (forces true repeats).
    """
    dev = torch.device(device)
    H, W = z.shape
    zt = torch.tensor(np.where(ctx, z, 0.0), dtype=torch.float32, device=dev)
    mt = torch.tensor(ctx, dtype=torch.float32, device=dev)
    P = _patches(zt, r)          # values (0 at invisible)
    M = _patches(mt, r)          # visibility
    n = M.shape[1]

    # candidates: visible centres whose patch is mostly visible
    cand = np.nonzero((ctx.ravel()) & (M.sum(1).cpu().numpy() >= 0.6 * n))[0]
    rng = np.random.default_rng(seed)
    if cand.size > max_cand:
        cand = np.sort(rng.choice(cand, max_cand, replace=False))
    ci = torch.tensor(cand, device=dev)
    Pc, Mc = P[ci], M[ci]
    A = Mc * Pc * Pc            # m_c q^2
    B = Mc * Pc                 # m_c q
    vc = zt.ravel()[ci]         # centre values
    cy, cx = torch.tensor(cand // W, device=dev), torch.tensor(cand % W, device=dev)

    t_idx = np.nonzero(tgt.ravel())[0]
    mu = np.zeros(H * W)
    sd = np.zeros(H * W)
    ok = np.zeros(H * W, bool)
    for s in range(0, t_idx.size, batch):
        ti = torch.tensor(t_idx[s:s + batch], device=dev)
        Pt, Mt = P[ti], M[ti]
        nvis = Mt.sum(1)
        num = (Mt * Pt * Pt) @ Mc.T - 2 * (Mt * Pt) @ B.T + Mt @ A.T
        den = Mt @ Mc.T
        D = num / den.clamp_min(1.0)
        D = torch.where(den >= 0.5 * nvis[:, None].clamp_min(1), D, torch.full_like(D, float("inf")))
        if exclude:
            ty, tx = ti // W, ti % W
            near = ((ty[:, None] - cy[None]) ** 2 + (tx[:, None] - cx[None]) ** 2) <= exclude ** 2
            D = D.masked_fill(near, float("inf"))
        d, j = torch.topk(D, K, dim=1, largest=False)
        h = (d[:, K // 2:K // 2 + 1] * h_scale).clamp_min(1e-6)
        w = torch.exp(-d / h)
        w = torch.where(torch.isfinite(d), w, torch.zeros_like(w))
        w = w / w.sum(1, keepdim=True).clamp_min(1e-12)
        v = vc[j]
        m = (w * v).sum(1)
        var = (w * (v - m[:, None]) ** 2).sum(1) + (w * torch.where(torch.isfinite(d), d, torch.zeros_like(d))).sum(1)
        good = (nvis >= min_vis * n) & torch.isfinite(d[:, 0])
        idx = t_idx[s:s + batch]
        mu[idx] = m.cpu().numpy()
        sd[idx] = var.clamp_min(1e-8).sqrt().cpu().numpy()
        ok[idx] = good.cpu().numpy()
    return mu.reshape(H, W), sd.reshape(H, W), ok.reshape(H, W)


class NLPMWithFallback:
    """NLPM where the patch has enough visible pixels, `fallback` predictor elsewhere."""

    def __init__(self, fallback, **kw):
        self.fallback, self.kw = fallback, kw

    def __call__(self, s, z, ctx, tgt):
        mu, sd, ok = nlpm(z, ctx, tgt, **self.kw)
        bad = tgt & ~ok
        if bad.any():
            mf, sf = self.fallback(s, z, ctx, bad)
            mu[bad], sd[bad] = mf[bad], sf[bad]
        return mu, sd
