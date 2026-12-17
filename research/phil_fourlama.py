"""Visible-only inputs for the paired #32 Fourier / LaMa study on 19 tiles."""

import argparse
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
from research.stem_raw import loadraw

from examples import fourier
from research.phil_archives import EXPECTED
from research.phil_panel import net, selected
from research.phil_run import setup
from trustfill import data
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import Prediction
from trustfill.storage import atomic, checksum, digest


def carrier(x, meta):
    valid = ~x.mask
    if meta.get("fallback"):
        return np.zeros_like(x.image, dtype=float)
    a = x.image[valid].astype(float)
    z = np.zeros(x.mask.shape)
    z[valid] = (a - a.mean()) / a.std()
    grid, phase = fourier._lattice(z, valid, np.asarray(meta["frequency_yx"]), 4.0)
    np.testing.assert_allclose(phase, meta["phase_rad"], atol=1e-10)
    return (grid - grid.mean(axis=1, keepdims=True)) * a.std()


def combine(x, estimate, plain, predict):
    wave = carrier(x, estimate.metadata)
    if estimate.metadata.get("fallback"):
        out = plain
    else:
        residual = np.where(x.mask, np.nan, x.image.astype(float) - wave).astype(
            np.float32
        )
        assert np.array_equal(np.isnan(residual), x.mask)
        residual.flags.writeable = False
        child = replace(x, image=residual)
        raw = checked_prediction(child, predict(child))
        out = raw.mean.astype(float) + wave
    serial = checked_prediction(x, Prediction(out))
    half = checked_prediction(
        x, Prediction(0.5 * (plain.astype(float) + estimate.mean.astype(float)))
    )
    if estimate.metadata.get("fallback"):
        np.testing.assert_array_equal(serial.mean, plain)
    return {"lama_lattice": serial, "half_lama_fourier": half}


def pathof(root, f, c):
    return root / "fourlama/raw" / str(f) / (c.case_id + ".npz")


def key(root, token, role, x):
    return digest(
        [
            token,
            role,
            x.seed,
            checksum(__file__),
            checksum(fourier.__file__),
            checksum("examples/lama.py"),
        ]
    )


def run(src, root, lab, scope):
    import torch

    from examples import lama

    manifest, allcases = data.load(
        src / "challenge/data", src / "runs/issue-93/dataset"
    )
    assert manifest == EXPECTED and len(allcases) == 3660
    torch.cuda.reset_peak_memory_stats()
    done, new = 0, 0
    start = time.monotonic()
    for f in range(5):
        _, params, token, sha = setup(root, "lama", f)
        assert checksum(params["checkpoint"]) == sha
        predict = lama.build(params)
        for role in ("calibration", "validation"):
            for c in selected(allcases, "focus", f, role):
                if scope == "pilot" and c.replicate != 0:
                    continue
                dest = pathof(root, f, c)
                x = make_input(c, {}, 152026)
                ka = key(root, token, role, x)
                done += 1
                if dest.exists():
                    with np.load(dest, allow_pickle=False) as z:
                        assert (
                            str(z["token"]) == ka
                            and str(z["case_id"]) == c.case_id
                            and str(z["role"]) == role
                        )
                    continue
                plain = net(root, c, x, f, "lama", role, token)
                ref = loadraw(lab, c, x)[0]["fourier"]
                four = checked_prediction(x, fourier.predict(x))
                np.testing.assert_array_equal(four.mean, ref)
                observed = x.image[~x.mask].astype(float)
                center, scale = observed.mean(), observed.std() or 1.0
                np.testing.assert_array_equal(
                    lama.features((x.image - center) / scale, x.mask, x.mask_kind),
                    lama.features((four.mean - center) / scale, x.mask, x.mask_kind),
                )
                if c.replicate == 0:
                    np.testing.assert_array_equal(
                        plain, checked_prediction(x, predict(x)).mean
                    )
                p = combine(x, four, plain, predict)
                assert all(
                    np.array_equal(item.mean[~x.mask], x.image[~x.mask])
                    for item in p.values()
                )
                with atomic(dest) as tmp:
                    np.savez(
                        tmp,
                        token=ka,
                        case_id=c.case_id,
                        role=role,
                        frequencies=len(four.metadata.get("frequency_yx", [])),
                        fallback=four.metadata.get("fallback") or "",
                        **{n: v.mean[x.mask] for n, v in p.items()},
                    )
                new += 1
                if new in (1, 5) or new % 20 == 0:
                    print(
                        f,
                        done,
                        new,
                        round(time.monotonic() - start, 1),
                        torch.cuda.max_memory_reserved() // 2**20,
                        "MiB",
                        flush=True,
                    )
        del predict
    assert done == (76 if scope == "pilot" else 380)
    print("verified", done, "new", new, round(time.monotonic() - start, 1), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("src", "root", "lab"):
        p.add_argument(arg, type=Path)
    p.add_argument("scope", choices=["pilot", "target"])
    run(**vars(p.parse_args()))
