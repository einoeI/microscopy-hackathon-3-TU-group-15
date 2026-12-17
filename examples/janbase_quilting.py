"""janbase copy of challenge/experiments/quilting.py (E43, branch notrain history), unchanged except this note.

Stochastic patch quilting with min-cut seams for the cutoff band (Phase 6 / E43). NOT used for the scored mean/std.

quilt(z, r0, h_end, mu_k, sd_k, sn2, n=64) -> (n, h_end - r0, W) realisations of rows r0:h_end given the intact rows 0:r0.
  * candidates: every P x P patch of the intact rows (GPU matrix of size L x P^2)
  * cost of a candidate c for the current canvas window T (known pixels M, new pixels N):
        overlap:   sum_M (T - c - o)^2 / (2 sn2),  o = mean_M (T - c)   (free level offset: drift does not block a texture match)
        guidance:  lam * sum_N (c + o - mu_k)^2 / sd_k^2                 (precision-weighted pull to the Kalman mean;
                                                                          strong next to the boundary, fades with depth)
  * each realisation samples among its top-k candidates, p ~ exp(-(cost - cost_min) / (tau * spread of the top-k))
  * feather = ly > 0: patches touching the observed rows carry the column-wise boundary mismatch, decaying as exp(-d/ly)
  * pasting: min-cut seams (dynamic programming) in the overlap with earlier PATCHES; observed rows are never overwritten
"""
import numpy as np
import torch
import torch.nn.functional as F


def _dp_cut(e):
    """e (n, A, B): error along a seam that runs over B steps across A lanes -> lane index per step (n, B) of min path."""
    n, A, B = e.shape
    cost = e[:, :, 0].copy()
    back = np.zeros((n, A, B), int)
    for b in range(1, B):
        prev = np.stack([np.roll(cost, 1, 1), cost, np.roll(cost, -1, 1)], 0)   # from lane a-1, a, a+1
        prev[0][:, 0] = np.inf
        prev[2][:, -1] = np.inf
        arg = prev.argmin(0)
        cost = prev.min(0) + e[:, :, b]
        back[:, :, b] = arg - 1
    path = np.zeros((n, B), int)
    path[:, -1] = cost.argmin(1)
    for b in range(B - 1, 0, -1):
        path[:, b - 1] = path[:, b] + back[np.arange(n), path[:, b], b]
    return path


def quilt(z, r0, h_end, mu_k, sd_k, sn2, n=64, P=24, O=8, k=10, tau=1.0, lam=1.0, seed=0, device="cuda", feather=0.0):
    dev = torch.device(device if torch.cuda.is_available() else "cpu")
    rng = np.random.default_rng(seed)
    H, W = h_end, z.shape[1]
    src = torch.tensor(z[:r0], dtype=torch.float32, device=dev)[None, None]
    Cm = F.unfold(src, P).squeeze(0).T.contiguous()                     # (L, P*P)
    C2 = Cm ** 2
    step = P - O
    ys = list(range(r0 - O, H - O, step))
    xs = list(range(0, W - P, step)) + [W - P]
    Hc = ys[-1] + P
    canvas = np.zeros((n, Hc, W))
    canvas[:, :r0] = z[:r0]
    known = np.zeros((Hc, W), bool)
    known[:r0] = True
    observed = known.copy()
    mu = np.zeros((Hc, W)); mu[:H] = mu_k[:H]
    w = np.zeros((Hc, W)); w[r0:H] = lam / np.maximum(sd_k[r0:H] ** 2, 1e-9)
    v_ov = 2 * max(sn2, 1e-4)
    for y in ys:
        for x in xs:
            M = known[y:y + P, x:x + P]
            Mt = torch.tensor(M.ravel(), dtype=torch.float32, device=dev)
            T = torch.tensor(canvas[:, y:y + P, x:x + P].reshape(n, -1), dtype=torch.float32, device=dev)
            nM = float(M.sum())
            Sc, Sc2 = Cm @ Mt, C2 @ Mt                                    # (L,)
            Stc = Cm @ (T * Mt).T                                         # (L, n)
            St, St2 = (T * Mt).sum(1), (T ** 2 * Mt).sum(1)               # (n,)
            o = (St[None] - Sc[:, None]) / nM
            ssd = St2[None] - 2 * Stc + Sc2[:, None] - nM * o ** 2
            wt = torch.tensor((w[y:y + P, x:x + P] * ~M).ravel(), dtype=torch.float32, device=dev)
            wm = wt * torch.tensor(mu[y:y + P, x:x + P].ravel(), dtype=torch.float32, device=dev)
            wmm = float((w[y:y + P, x:x + P] * ~M * mu[y:y + P, x:x + P] ** 2).sum())
            g = ((C2 @ wt)[:, None] + 2 * o * (Cm @ wt)[:, None] - 2 * (Cm @ wm)[:, None]
                 + o ** 2 * wt.sum() - 2 * o * wm.sum() + wmm)
            cost = ssd / v_ov + g
            top, idx = torch.topk(cost, k, dim=0, largest=False)          # (k, n)
            top, idx = top.cpu().numpy(), idx.cpu().numpy()
            spread = np.maximum(np.median(top - top[:1], 0), 1e-6)
            p = np.exp(-(top - top[:1]) / (tau * spread))
            p /= p.sum(0)
            pick = np.array([idx[rng.choice(k, p=p[:, j]), j] for j in range(n)])
            new = (Cm[torch.tensor(pick, device=dev)].cpu().numpy().reshape(n, P, P)
                   + o.cpu().numpy()[pick, np.arange(n)][:, None, None])
            old = canvas[:, y:y + P, x:x + P]
            use = np.ones((n, P, P), bool)
            # overlap with earlier patches (never with observed rows): min-cut seams
            Oy = int(np.argmin(np.r_[M.all(1), False]))                    # leading fully known rows
            Ox = int(np.argmin(np.r_[M[Oy:].all(0), False])) if Oy < P else 0
            obs = observed[y:y + P, x:x + P]
            e = (old - new) ** 2
            if Oy > 0 and not obs[:Oy].any():
                cut = _dp_cut(e[:, :Oy, :])                               # lane = row within top overlap, per column
                use &= np.arange(P)[None, :, None] >= cut[:, None, :]
            if Ox > 0:
                cut = _dp_cut(np.transpose(e[:, :, :Ox], (0, 2, 1)))         # lane = column within left overlap, per row
                cols = np.arange(P)[None, None, :]
                use &= cols >= cut[:, :, None]
            if feather > 0 and Oy > 0 and obs[:Oy].all():
                # boundary continuation: the column-wise mismatch at the last observed row decays into the patch as
                # phi^d (OU conditional mean of a perturbation, phi = exp(-1/ly)): no step at the observed boundary
                d = old[:, Oy - 1, :] - new[:, Oy - 1, :]
                new[:, Oy:, :] += d[:, None, :] * np.exp(-np.arange(1, P - Oy + 1) / feather)[None, :, None]
            use &= ~obs[None]
            canvas[:, y:y + P, x:x + P] = np.where(use, new, old)
            known[y:y + P, x:x + P] = True
    return canvas[:, r0:H]
