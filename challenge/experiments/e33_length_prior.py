"""
E33: expert length-scale priors vs maximum likelihood (KPFM "intrinsically smooth", AFM tip-size minimum length).
Fitted lengths are short (KPFM GP lx 5.7 / ly 2.7 px, Kalman line length 8; AFM lx 4.2 / ly 10). A prior toward longer
lengths acts like multiplying the ML lengths by a factor > 1. Test factors {0.5, 1, 2, 4} on the GP expert (same hides,
otherwise gp_v1 hyperparameters), held-out NRMSE / CRPS after per-image self-calibration.
Decision: a long-length prior is supported only if a factor > 1 beats factor 1 (CI < 0).
"""
import os
from types import SimpleNamespace
import numpy as np
import harness as H
from kalman import FixedHyper

FH = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))

if __name__ == "__main__":
    lines = []
    for ds in ("kpfm", "afm_height"):
        base = H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz"))
        ref = H.calibrate(base, "image_xdraw")
        for f in (0.5, 2.0, 4.0):
            gp = H.GP()
            gp.hyper = lambda s, z, f=f: SimpleNamespace(**(vars(FH.hyper(s, z)) | {"lx": FH.hp[s.id]["lx"] * f, "ly": FH.hp[s.id]["ly"] * f}))
            new = H.run(f"gp_len{f:g}", gp, [ds], n_draws=2)[ds]
            r = H.compare(ref, H.calibrate(new, "image_xdraw"), metrics=("nrmse", "crps", "calib_error"))[0]
            lines.append(f"| {ds} | ×{f:g} | " + " | ".join(f"{v[2]:+.4f} [{v[3]:+.4f}, {v[4]:+.4f}]" for v in r.values()) + " |")
            print(lines[-1], flush=True)
    txt = "| dataset | length factor vs ML (×1) | ΔNRMSE | ΔCRPS | ΔCalErr |\n|---|---|---|---|---|\n" + "\n".join(lines)
    open(os.path.join(H.LOG_DIR, "e33_length_prior.md"), "w").write(txt)
    print(txt)
