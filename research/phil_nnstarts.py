"""Paired #32 sensitivity test on original #42 starts. Never alter the files of the models."""

import argparse
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import torch
from research.stem_raw import loadraw

from examples import resunet
from research import fd42, fd42_run
from research.phil_panel import net
from research.phil_run import setup
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import Prediction
from trustfill.storage import atomic, checksum


@torch.inference_mode()
def residual(model, x, first):
    a = x.image[~x.mask].astype(float)
    center, scale = a.mean(), a.std() or 1.0
    inputs = resunet.features((x.image - center) / scale, x.mask, x.mask_kind)
    if first is not None:
        inputs[0, x.mask] = (first[x.mask].astype(float) - center) / scale
    h, w = x.mask.shape
    d = resunet.PADDING_MULTIPLE
    padded = np.pad(inputs, ((0, 0), (0, -h % d), (0, -w % d)), mode="reflect")
    output = model(torch.from_numpy(padded)[None].to("cuda"))
    mean = output[0, :h, :w].float().cpu().numpy() * scale + center
    return checked_prediction(x, Prediction(mean))


def run(src, root, lab, fort):
    start = time.monotonic()
    cases = fd42_run.read_cases(src)
    for name, sha in fd42_run.CFG["sources"].items():
        assert checksum(Path("examples") / name) == sha
    total = 0
    for f in range(5):
        ckpt, hashes = fd42_run.verified_checkpoint(root, cases, f)
        d = fd42.build(dict(fd42_run.CFG["params"], checkpoint=str(ckpt)))
        tokens = {}
        for name in ("diffusion", "unet", "lama"):
            _, cfg, token, sha = setup(root, name, f)
            assert sha == checksum(cfg["checkpoint"])
            tokens[name] = token
            if name == "unet":
                model = resunet.load_networks(cfg["checkpoint"], torch.device("cuda"))[
                    "stem"
                ].eval()
        assert checksum(ckpt) == hashes["checkpoint"]
        for role in ("calibration", "validation"):
            for c in fd42_run.jobs(cases, "pilot", f, role):
                dest = root / "nn-starts/raw" / str(f) / (c.case_id + ".npz")
                x = make_input(c, {}, fd42_run.CFG["seed"])
                identity = dict(
                    case_id=c.case_id,
                    role=role,
                    seed=x.seed,
                    script=checksum(__file__),
                    sampler=checksum(fd42.__file__),
                    **tokens,
                )
                total += 1
                if dest.exists():
                    with np.load(dest, allow_pickle=False) as z:
                        assert all(z[n].item() == v for n, v in identity.items())
                    continue
                four = loadraw(lab, c, x)[0]["fourier"]
                plain = net(root, c, x, f, "unet", role, tokens["unet"])
                lama = net(root, c, x, f, "lama", role, tokens["lama"])
                np.testing.assert_array_equal(residual(model, x, None).mean, plain)
                unet = residual(model, x, four)
                control = checked_prediction(
                    x, d(replace(x, config={"start": "fourier"}))
                )
                with np.load(fd42_run.raw_path(fort, f, c), allow_pickle=False) as z:
                    np.testing.assert_array_equal(z["fourier"], control.mean[x.mask])

                def initial(inp, x=x, lama=lama):
                    assert inp.seed == x.seed and np.array_equal(inp.mask, x.mask)
                    return Prediction(lama)

                assert "lama" not in fd42.FILLS
                fd42.FILLS["lama"] = initial
                try:
                    output = checked_prediction(
                        x, d(replace(x, config={"start": "lama"}))
                    )
                finally:
                    del fd42.FILLS["lama"]
                for p in (unet, output):
                    np.testing.assert_array_equal(p.mean[~x.mask], x.image[~x.mask])
                with atomic(dest) as tmp:
                    np.savez(
                        tmp,
                        **identity,
                        u_fourier=unet.mean[x.mask],
                        ddim_lama=output.mean[x.mask],
                    )
                if total in (1, 5) or total % 10 == 0:
                    print(
                        f,
                        total,
                        round(time.monotonic() - start, 1),
                        torch.cuda.max_memory_reserved() // 2**20,
                        "MiB",
                        flush=True,
                    )
        del model, d
    assert total == 76
    print("verified", total, round(time.monotonic() - start, 1))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("src", "root", "lab", "fort"):
        p.add_argument(arg, type=Path)
    run(**vars(p.parse_args()))
