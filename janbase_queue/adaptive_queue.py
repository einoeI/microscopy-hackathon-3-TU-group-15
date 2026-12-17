#!/usr/bin/env python3
"""
adaptive_queue.py - run the C1-C9 experiment queue for final_v3.1 and decide
automatically: ADOPT, ADOPT_GATED (one or more datasets), RETRY (follow-up
variants), REJECT or SKIP (pre-check failed). Experiments flagged "compare_only" are measured only
(decision COMPARED, optional "base_overlay" for their baseline) and never change the baseline.

Workflow
  python adaptive_queue.py init     # select / confirm split (fixed_split from trustfill, else random 80/20)
  python adaptive_queue.py run      # work through experiments.json in priority order
  python adaptive_queue.py status   # adopted switches and decisions so far
  python adaptive_queue.py compare --baseline a.csv --variant b.csv [--primary crps]
  python adaptive_queue.py confirm  # ONE final run: v3.1 vs adopted config on the confirm set

Everything the runner needs from your code is one command (settings.harness_cmd)
that runs a config on a list of images and writes one CSV row per image x mask
draw with sufficient statistics (see REQUIRED_COLUMNS). The runner recomputes
every metric from those sums inside each bootstrap resample, so pooled metrics
(coverage, CalErr, uncertainty-error correlation) are resampled exactly.

Statistics
  * paired, stratified cluster bootstrap over images (resample images within
    each dataset; baseline and variant share every resample)
  * each metric is computed per dataset, then averaged over datasets
  * Holm correction over all primary tests made in one decision

janbase change against the original bundle: settings key "fixed_split" (JSON with
"select" and "confirm" lists of [image_id, dataset]) replaces the random split, so the
selection uses trustfill's rotation-1 train + calibration images and the confirmation
its validation images.
"""
from __future__ import annotations

import argparse
import copy
import csv
import datetime as dt
import hashlib
import json
import shlex
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent

# --------------------------------------------------------------------------- metrics
LOWER_BETTER = {"nrmse", "mse", "crps", "calib_error", "cov90_dev", "runtime_s"}
HIGHER_BETTER = {"unc_err_corr", "ssim", "pearson", "spearman"}
REPORT_METRICS = ["nrmse", "crps", "calib_error", "cov90_dev", "coverage_90",
                  "unc_err_corr", "ssim", "pearson", "spearman", "runtime_s"]

SUM_COLS = ["n", "sse", "sum_crps", "s_sig", "s_abs", "s_sig2", "s_abs2", "s_sig_abs"]
MEAN_COLS = ["nrmse", "ssim", "pearson", "runtime_s", "spearman"]  # per-row values, averaged over rows
# Optional per-row columns: CSVs written before they existed still load; the metric is then missing (NaN) and
# skipped in reports. spearman = per-row Spearman rank correlation of sigma and |e| on the scored pixels.
OPTIONAL_COLS = ["spearman"]


def in_cols(levels):
    return [f"in_{int(round(lv * 100))}" for lv in levels]


def required_columns(levels):
    return ["image_id", "dataset", "mask_kind"] + SUM_COLS + in_cols(levels) + [c for c in MEAN_COLS
                                                                                 if c not in OPTIONAL_COLS]


def _present(r, c):
    v = r.get(c, "")
    if v in ("", None):
        return False
    try:
        return bool(np.isfinite(float(v)))
    except ValueError:
        return False


def orient(metric):
    """+1 if lower is better, -1 if higher is better (oriented delta < 0 = better)."""
    if metric in LOWER_BETTER:
        return 1.0
    if metric in HIGHER_BETTER:
        return -1.0
    raise ValueError(f"metric {metric!r} has no direction; use cov90_dev instead of coverage_90")


class Table:
    """Rows of one harness CSV, aggregated to per-image sufficient statistics."""

    def __init__(self, rows, levels):
        self.levels = list(levels)
        self.rows = rows
        self.keys = (SUM_COLS + in_cols(self.levels) + [c + "_sum" for c in MEAN_COLS]
                     + [c + "_rows" for c in OPTIONAL_COLS] + ["rows"])

    @classmethod
    def from_csv(cls, path, levels):
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        missing = [c for c in required_columns(levels) if rows and c not in rows[0]]
        if missing:
            raise SystemExit(f"{path}: missing columns {missing}")
        return cls(rows, levels)

    def per_image(self, datasets=None, mask_kinds=None):
        """{dataset: (image_ids, matrix[n_img, k])} for the requested slice."""
        acc = {}
        for r in self.rows:
            if datasets and r["dataset"] not in datasets:
                continue
            if mask_kinds and r["mask_kind"] not in mask_kinds:
                continue
            d = acc.setdefault(r["dataset"], {})
            v = d.setdefault(r["image_id"], np.zeros(len(self.keys)))
            vals = [float(r[c]) for c in SUM_COLS + in_cols(self.levels)]
            vals += [float(r[c]) if _present(r, c) else 0.0 for c in MEAN_COLS]
            vals += [1.0 if _present(r, c) else 0.0 for c in OPTIONAL_COLS]
            vals += [1.0]
            v += np.array(vals)
        return {d: (sorted(m), np.array([m[i] for i in sorted(m)])) for d, m in acc.items()}


def metrics_from_sums(S, levels):
    """S: (..., k) aggregated sums -> dict of metric arrays (...)."""
    L = len(levels)
    n, sse, scrps, ss, sa, ss2, sa2, ssa = (S[..., i] for i in range(8))
    ins = S[..., 8:8 + L]
    M = len(MEAN_COLS)
    msum = {c: S[..., 8 + L + i] for i, c in enumerate(MEAN_COLS)}
    orows = {c: S[..., 8 + L + M + i] for i, c in enumerate(OPTIONAL_COLS)}
    rows = S[..., 8 + L + M + len(OPTIONAL_COLS)]
    nrmse_s, ssim_s, pear_s, rt_s = msum["nrmse"], msum["ssim"], msum["pearson"], msum["runtime_s"]
    n = np.maximum(n, 1e-12)
    rows = np.maximum(rows, 1e-12)
    cov = ins / n[..., None]
    num = n * ssa - ss * sa
    den = np.sqrt(np.maximum((n * ss2 - ss ** 2) * (n * sa2 - sa ** 2), 1e-300))
    return {
        "nrmse": nrmse_s / rows,
        "ssim": ssim_s / rows,
        "pearson": pear_s / rows,
        "runtime_s": rt_s / rows,
        "mse": sse / n,
        "crps": scrps / n,
        "coverage_90": cov[..., levels.index(0.9)] if 0.9 in levels else np.full(n.shape, np.nan),
        "cov90_dev": np.abs(cov[..., levels.index(0.9)] - 0.9) if 0.9 in levels else np.full(n.shape, np.nan),
        "calib_error": np.mean(np.abs(cov - np.asarray(levels)), axis=-1),
        "unc_err_corr": num / den,
        **{c: np.where(orows[c] > 0, msum[c] / np.maximum(orows[c], 1e-12), np.nan) for c in OPTIONAL_COLS},
    }


def paired_bootstrap(base: Table, var: Table, levels, B=2000, seed=0, datasets=None, mask_kinds=None):
    """Return {metric: dict(base, var, delta, rel, ci, p, oriented_samples)}."""
    rng = np.random.default_rng(seed)
    pb = base.per_image(datasets, mask_kinds)
    pv = var.per_image(datasets, mask_kinds)
    common = sorted(set(pb) & set(pv))
    if not common:
        raise SystemExit("no overlapping datasets between baseline and variant for this slice")
    point_b, point_v, samp_b, samp_v = [], [], [], []
    for d in common:
        ib, Sb = pb[d]
        iv, Sv = pv[d]
        ids = sorted(set(ib) & set(iv))
        if len(ids) != len(ib) or len(ids) != len(iv):
            print(f"  warning: {d}: {len(ib)} vs {len(iv)} images, using {len(ids)} common", file=sys.stderr)
        Sb = Sb[[ib.index(i) for i in ids]]
        Sv = Sv[[iv.index(i) for i in ids]]
        C = rng.multinomial(len(ids), np.full(len(ids), 1 / len(ids)), size=B).astype(float)
        point_b.append(metrics_from_sums(Sb.sum(0), levels))
        point_v.append(metrics_from_sums(Sv.sum(0), levels))
        samp_b.append(metrics_from_sums(C @ Sb, levels))
        samp_v.append(metrics_from_sums(C @ Sv, levels))
    out = {}
    for m in REPORT_METRICS + ["mse"]:
        b0 = float(np.mean([p[m] for p in point_b]))
        v0 = float(np.mean([p[m] for p in point_v]))
        bs = np.mean([s[m] for s in samp_b], axis=0)
        vs = np.mean([s[m] for s in samp_v], axis=0)
        res = {"base": b0, "var": v0, "delta": v0 - b0,
               "rel": (v0 - b0) / abs(b0) if b0 else float("nan")}
        if not (np.isfinite(b0) and np.isfinite(v0)) and m in OPTIONAL_COLS:
            res["missing"] = True            # column absent in one of the CSVs: no test, skipped in reports
            out[m] = res
            continue
        if m in LOWER_BETTER or m in HIGHER_BETTER:
            o = orient(m) * (vs - bs)
            lo, hi = np.percentile(o, [2.5, 97.5])
            p = min(1.0, 2 * min((np.sum(o >= 0) + 1) / (B + 1), (np.sum(o <= 0) + 1) / (B + 1)))
            res.update({"odelta": orient(m) * (v0 - b0), "ci": [float(lo), float(hi)], "p": float(p)})
        out[m] = res
    return out


def holm(pvals):
    order = np.argsort(pvals)
    m = len(pvals)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


# --------------------------------------------------------------------------- configs
def deep_merge(a, b):
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def chash(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:12]


def get_path(d, dotted):
    cur = d
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


OPS = {">": np.greater, ">=": np.greater_equal, "<": np.less, "<=": np.less_equal, "==": np.equal}


# --------------------------------------------------------------------------- runner
class Runner:
    def __init__(self, settings_path):
        self.settings_path = Path(settings_path).resolve()
        self.base_dir = self.settings_path.parent
        self.s = json.loads(self.settings_path.read_text())
        self.levels = [float(x) for x in self.s.get("levels", [0.5, 0.8, 0.9, 0.95])]
        self.work = self.p(self.s.get("workdir", "adaptive_runs"))
        self.work.mkdir(parents=True, exist_ok=True)
        self.state_path = self.work / "state.json"
        self.log_path = self.work / "DECISIONS.md"
        self.exps = json.loads(self.p(self.s.get("experiments", "experiments.json")).read_text())["experiments"]
        self.calls = 0

    def p(self, rel):
        q = Path(rel)
        return q if q.is_absolute() else self.base_dir / q

    # ---- state
    def load_state(self):
        if not self.state_path.exists():
            raise SystemExit("run `init` first")
        return json.loads(self.state_path.read_text())

    def save_state(self, st):
        self.state_path.write_text(json.dumps(st, indent=2))

    # ---- images
    def read_index(self):
        with open(self.p(self.s["image_index"]), newline="") as f:
            return [(r["image_id"], r["dataset"]) for r in csv.DictReader(f)]

    def cmd_init(self, force=False):
        if self.state_path.exists() and not force:
            raise SystemExit(f"{self.state_path} exists; use --force to reset (this re-splits images)")
        if self.s.get("fixed_split"):
            split = json.loads(self.p(self.s["fixed_split"]).read_text())
            select, confirm = split["select"], split["confirm"]
        else:
            rng = np.random.default_rng(self.s.get("seed", 2026))
            idx = self.read_index()
            frac = float(self.s.get("confirm_fraction", 0.2))
            select, confirm = [], []
            for d in sorted({d for _, d in idx}):
                ids = sorted(i for i, dd in idx if dd == d)
                rng.shuffle(ids)
                k = max(1, int(round(frac * len(ids))))
                confirm += [[i, d] for i in ids[:k]]
                select += [[i, d] for i in ids[k:]]
        st = {"created": now(), "select": select, "confirm": confirm, "global": {}, "gated": {},
              "decisions": [], "adopted_ids": [], "confirm_done": False}
        self.save_state(st)
        self.log("# Decisions\n\n| time | exp | round | variant | decision | primary | Δ (oriented) | 95% CI | p (Holm) | note |\n|---|---|---|---|---|---|---|---|---|---|\n", mode="w")
        print(f"select: {len(select)} images, confirm: {len(confirm)} images (frozen)")

    # ---- running configs
    def config_for(self, dataset, global_ov, gated_ov, exp_ov, exp_datasets):
        bases = self.s.get("base_configs", {})
        base_file = bases.get(dataset, bases.get("default"))
        cfg = json.loads(self.p(base_file).read_text()) if base_file else {}
        cfg = deep_merge(cfg, global_ov)
        cfg = deep_merge(cfg, gated_ov.get(dataset, {}))
        if exp_ov and (not exp_datasets or dataset in exp_datasets):
            cfg = deep_merge(cfg, exp_ov)
        return cfg

    def run_config(self, images, global_ov, gated_ov, exp_ov=None, exp_datasets=None, tag="run"):
        """Run the harness per dataset (cached by config hash) and return a Table."""
        rows = []
        for d in sorted({d for _, d in images}):
            ids = sorted(i for i, dd in images if dd == d)
            cfg = self.config_for(d, global_ov, gated_ov, exp_ov, exp_datasets)
            key = chash({"cfg": cfg, "dataset": d, "ids": ids})
            rdir = self.work / "cache" / f"{d}_{key}"
            out = rdir / "rows.csv"
            if not out.exists():
                max_calls = int(self.s.get("max_harness_calls", 10 ** 9))
                if self.calls >= max_calls:
                    raise BudgetExceeded()
                rdir.mkdir(parents=True, exist_ok=True)
                (rdir / "config.json").write_text(json.dumps(cfg, indent=2))
                (rdir / "images.txt").write_text("\n".join(ids) + "\n")
                cmd = self.s["harness_cmd"].format(config=shlex.quote(str(rdir / "config.json")),
                                                   images=shlex.quote(str(rdir / "images.txt")),
                                                   out=shlex.quote(str(out)), dataset=d)
                print(f"    [{tag}] {d}: {cmd}", flush=True)
                self.calls += 1
                r = subprocess.run(cmd, shell=True, cwd=self.base_dir)
                if r.returncode != 0 or not out.exists():
                    raise SystemExit(f"harness failed for {d} ({rdir})")
            t = Table.from_csv(out, self.levels)
            rows += t.rows
        return Table(rows, self.levels)

    # ---- prechecks
    def precheck(self, exp, st):
        pc = exp.get("precheck")
        if not pc:
            return True, "no pre-check"
        values = self.s.get("precheck_overrides", {}).get(exp["id"])
        if values is None and pc.get("cmd"):
            out = self.work / "prechecks" / f"{exp['id']}.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            imgs = self.work / "prechecks" / f"{exp['id']}_images.txt"
            imgs.write_text("\n".join(i for i, _ in st["select"]) + "\n")
            cmd = pc["cmd"].format(out=shlex.quote(str(out)), images=shlex.quote(str(imgs)))
            print(f"    [precheck] {cmd}", flush=True)
            if subprocess.run(cmd, shell=True, cwd=self.base_dir).returncode != 0 or not out.exists():
                return True, "pre-check command failed -> treated as pass"
            values = json.loads(out.read_text())
        if values is None:
            return True, "pre-check not provided -> treated as pass"
        results = []
        for c in pc["conditions"]:
            v = get_path(values, c["key"])
            ok = v is not None and bool(OPS[c["op"]](v, c["value"]))
            results.append(ok)
        passed = any(results) if pc.get("mode") == "any" else all(results)
        return passed, f"pre-check {values} -> {'pass' if passed else 'fail'}"

    # ---- one experiment
    def guard_ok(self, stats, guards, slack=1.0, strict=False):
        """Check guardrails. strict=True judges the pessimistic end of the 95% CI
        instead of the point estimate (used for dataset-only adoption)."""
        notes, ok = [], True
        for g in guards:
            m = g["metric"]
            r = stats[m]
            if r.get("missing"):
                notes.append(f"guard skipped: {m} missing in a CSV")
                continue
            if "max_value" in g:
                bad = r["var"] > g["max_value"] * slack
                desc = f"{m}={r['var']:.4g} (max {g['max_value']})"
            else:
                od = r["ci"][1] if strict else r["odelta"]
                if "max_rel_worse" in g:
                    bad = od / max(abs(r["base"]), 1e-12) > g["max_rel_worse"] * slack
                    desc = f"{m} {100 * od / max(abs(r['base']), 1e-12):+.2f}% (tol {100 * g['max_rel_worse']:.2f}%)"
                else:
                    bad = od > g.get("max_abs_worse", 0.0) * slack
                    desc = f"{m} {od:+.4g} (tol {g.get('max_abs_worse', 0.0)})"
            if bad:
                ok = False
                notes.append("guard fail: " + desc)
        return ok, notes

    def evaluate_variants(self, exp, variants, base_tbl, var_tbls):
        B = int(self.s.get("bootstrap", 2000))
        seed = int(self.s.get("seed", 2026))
        prim = exp["primary"]
        ev = exp.get("eval", {})
        guards = exp.get("guardrails", self.s.get("default_guardrails", []))
        res = []
        for v, t in zip(variants, var_tbls):
            ps = paired_bootstrap(base_tbl, t, self.levels, B, seed,
                                  ev.get("datasets") or exp.get("datasets"), ev.get("mask_kinds"))
            gs = paired_bootstrap(base_tbl, t, self.levels, B, seed + 1)
            per_d = {}
            for d in sorted({r["dataset"] for r in t.rows}):
                if exp.get("datasets") and d not in exp["datasets"]:
                    continue
                try:
                    per_d[d] = {
                        "primary": paired_bootstrap(base_tbl, t, self.levels, B, seed + 2, [d], ev.get("mask_kinds"))[prim],
                        "guards": paired_bootstrap(base_tbl, t, self.levels, B, seed + 3, [d]),
                    }
                except SystemExit:
                    pass
            if ps[prim].get("missing"):
                raise SystemExit(f"{exp['id']}: primary metric {prim} missing in a harness CSV")
            res.append({"variant": v, "primary": ps[prim], "all": gs, "per_dataset": per_d})
        return res, guards

    def decide(self, exp, res, guards, alpha):
        padj = holm(np.array([r["primary"]["p"] for r in res]))
        passing = []
        for r, pa in zip(res, padj):
            r["p_holm"] = float(pa)
            better = r["primary"]["odelta"] < 0 and r["primary"]["ci"][1] < 0 and pa < alpha
            gok, gnotes = self.guard_ok(r["all"], guards)
            r["guard_notes"] = gnotes
            if better and gok:
                passing.append(r)
        if passing:
            best = min(passing, key=lambda r: r["primary"]["odelta"])
            kind = "ADOPT_GATED" if exp.get("datasets") else "ADOPT"
            return kind, best, list(exp.get("datasets") or [])

        # gated adoption: per dataset, Holm over variants x datasets
        if exp.get("allow_gated", True):
            tests = [(ri, d) for ri, r in enumerate(res) for d in r["per_dataset"]]
            if tests:
                pv = np.array([res[ri]["per_dataset"][d]["primary"]["p"] for ri, d in tests])
                pa = holm(pv)
                wins = {}
                for (ri, d), p_ in zip(tests, pa):
                    pd_ = res[ri]["per_dataset"][d]
                    pr = pd_["primary"]
                    if (pr["odelta"] < 0 and pr["ci"][1] < 0 and p_ < alpha
                            and self.guard_ok(pd_["guards"], guards, strict=True)[0]):
                        wins.setdefault(ri, []).append(d)
                for ri, ds in sorted(wins.items(), key=lambda kv: (-len(kv[1]), res[kv[0]]["primary"]["odelta"])):
                    harmed = [d for d, pd_ in res[ri]["per_dataset"].items()
                              if d not in ds and pd_["primary"]["ci"][0] > 0 and pd_["primary"]["p"] < alpha]
                    if not harmed:
                        return "ADOPT_GATED", res[ri], ds
        # retry or reject
        near = [r for r in res if r["primary"]["odelta"] < 0 and self.guard_ok(r["all"], guards, slack=2.0)[0]]
        if near:
            return "RETRY", min(near, key=lambda r: r["primary"]["odelta"]), []
        return "REJECT", min(res, key=lambda r: r["primary"]["odelta"]), []

    def apply_conditionals(self, exp, ov, st):
        for c in exp.get("if_adopted", []):
            if c["id"] in st["adopted_ids"]:
                ov = deep_merge(ov, c["patch"])
        return ov

    def run_experiment(self, exp, st):
        alpha = float(self.s.get("alpha", 0.05))
        print(f"\n=== {exp['id']}: {exp['title']}", flush=True)
        ok, note = self.precheck(exp, st)
        print(f"    {note}")
        if not ok:
            self.record(st, exp, 0, "-", "SKIP", None, note)
            return
        if exp.get("compare_only"):
            self.run_compare(exp, st)
            return
        rounds = [exp["variants"]] + exp.get("follow_ups", [])
        max_rounds = min(len(rounds), int(self.s.get("max_rounds", 3)))
        for rnd in range(max_rounds):
            variants = [dict(v, overlay=self.apply_conditionals(exp, v["overlay"], st)) for v in rounds[rnd]]
            base_tbl = self.run_config(st["select"], st["global"], st["gated"], tag="baseline")
            var_tbls = [self.run_config(st["select"], st["global"], st["gated"], v["overlay"],
                                        exp.get("datasets"), tag=f"{exp['id']}:{v['name']}") for v in variants]
            res, guards = self.evaluate_variants(exp, variants, base_tbl, var_tbls)
            decision, best, ds = self.decide(exp, res, guards, alpha)
            for r in res:
                pr = r["primary"]
                print(f"    {r['variant']['name']:<22} {exp['primary']} {pr['base']:.5f} -> {pr['var']:.5f}"
                      f"  oriented Δ {pr['odelta']:+.5f} CI [{pr['ci'][0]:+.5f}, {pr['ci'][1]:+.5f}]"
                      f"  p_holm {r['p_holm']:.3f}  {'; '.join(r['guard_notes'])}", flush=True)
            if decision == "RETRY" and rnd + 1 < max_rounds:
                self.record(st, exp, rnd, best["variant"]["name"], "RETRY", best, "point estimate better; trying follow-ups")
                continue
            if decision == "RETRY":
                decision = "REJECT"
            if decision == "ADOPT":
                st["global"] = deep_merge(st["global"], best["variant"]["overlay"])
                st["adopted_ids"].append(exp["id"])
            elif decision == "ADOPT_GATED":
                for d in ds:
                    st["gated"][d] = deep_merge(st["gated"].get(d, {}), best["variant"]["overlay"])
                st["adopted_ids"].append(exp["id"])
            note = f"datasets: {', '.join(ds)}" if ds else "; ".join(best.get("guard_notes", []))
            self.record(st, exp, rnd, best["variant"]["name"], decision, best, note)
            return

    def run_compare(self, exp, st):
        """compare_only experiments: measure, never decide. One round, no follow-ups; the baseline is the current
        baseline plus the optional exp["base_overlay"], each variant is base_overlay deep-merged with its overlay.
        Records COMPARED per variant with full statistics (eval slice, all cases, per dataset) and writes
        COMPARE_<id>.md. st["global"], st["gated"] and adopted_ids are never touched."""
        B = int(self.s.get("bootstrap", 2000))
        seed = int(self.s.get("seed", 2026))
        prim = exp["primary"]
        ev = exp.get("eval", {})
        e_ds, e_mk = ev.get("datasets") or exp.get("datasets"), ev.get("mask_kinds")
        base_ov = exp.get("base_overlay") or None
        before = json.dumps([st["global"], st["gated"], st["adopted_ids"]], sort_keys=True)
        base_tbl = self.run_config(st["select"], st["global"], st["gated"], base_ov, exp.get("datasets"),
                                   tag=f"{exp['id']}:base" if base_ov else "baseline")
        variants = [dict(v, overlay=deep_merge(base_ov or {}, self.apply_conditionals(exp, v["overlay"], st)))
                    for v in exp["variants"]]
        results = []
        for v in variants:
            t = self.run_config(st["select"], st["global"], st["gated"], v["overlay"], exp.get("datasets"),
                                tag=f"{exp['id']}:{v['name']}")
            sl = paired_bootstrap(base_tbl, t, self.levels, B, seed, e_ds, e_mk)
            full = paired_bootstrap(base_tbl, t, self.levels, B, seed + 1)
            per_d = {}
            for d in sorted({r["dataset"] for r in t.rows}):
                if e_ds and d not in e_ds:
                    continue
                try:
                    per_d[d] = paired_bootstrap(base_tbl, t, self.levels, B, seed + 2, [d], e_mk)
                except SystemExit:
                    pass
            if sl[prim].get("missing"):
                raise SystemExit(f"{exp['id']}: primary metric {prim} missing in a harness CSV")
            results.append({"variant": v, "primary": sl[prim], "all": sl, "full": full, "per_dataset": per_d})
        padj = holm(np.array([r["primary"]["p"] for r in results]))
        for r, pa in zip(results, padj):
            r["p_holm"] = float(pa)
        assert json.dumps([st["global"], st["gated"], st["adopted_ids"]], sort_keys=True) == before
        report = self.work / f"COMPARE_{exp['id']}.md"
        self.write_compare_report(exp, results, report, base_ov)
        for r in results:
            pr = r["primary"]
            print(f"    {r['variant']['name']:<22} {prim} {pr['base']:.5f} -> {pr['var']:.5f}  oriented Δ {pr['odelta']:+.5f}"
                  f" CI [{pr['ci'][0]:+.5f}, {pr['ci'][1]:+.5f}]  p_holm {r['p_holm']:.3f}", flush=True)
            self.record(st, exp, 0, r["variant"]["name"], "COMPARED", r, f"compare only, see {report.name}",
                        extra={"full": r["full"], "per_dataset": r["per_dataset"], "base_overlay": base_ov,
                               "overlay": r["variant"]["overlay"], "eval": ev})

    def write_compare_report(self, exp, results, path, base_ov):
        ev = exp.get("eval", {})
        metrics = [exp["primary"]] + [m for m in exp.get("report", []) if m != exp["primary"]]
        metrics += [m for m in REPORT_METRICS if m not in metrics]
        L = [f"# {exp['id']}: {exp['title']}\n", f"{now()} · compare only (never adopted) · primary {exp['primary']}",
             f"baseline overlay: `{json.dumps(base_ov or {})}` · eval slice: `{json.dumps(ev)}`\n"]
        fmt = lambda r: (f"| {r['base']:.5f} | {r['var']:.5f} | {r['delta']:+.5f} | "  # noqa: E731
                         + (f"[{r['ci'][0]:+.5f}, {r['ci'][1]:+.5f}] | {r['p']:.3f} |" if "ci" in r else " | |"))
        for r in results:
            L.append(f"## {r['variant']['name']} · overlay `{json.dumps(r['variant']['overlay'])}` · p_holm(primary) {r['p_holm']:.3f}\n")
            for title, stats in (("eval slice", r["all"]), ("all cases", r["full"])):
                L += [f"**{title}** (oriented CI: < 0 = variant better)\n", "| metric | base | variant | Δ | 95% CI | p |",
                      "|---|---|---|---|---|---|"]
                L += [f"| {m} " + fmt(stats[m]) for m in metrics if not stats[m].get("missing")]
                L.append("")
            L += ["**per dataset (eval slice)**\n", "| dataset | " + " | ".join(f"{m} base → var (CI)" for m in metrics[:4]) + " |",
                  "|---|" + "---|" * len(metrics[:4])]
            for d, stats in r["per_dataset"].items():
                cells = []
                for m in metrics[:4]:
                    x = stats[m]
                    cells.append("–" if x.get("missing") else
                                 f"{x['base']:.4f} → {x['var']:.4f}" + (f" [{x['ci'][0]:+.4f}, {x['ci'][1]:+.4f}]" if "ci" in x else ""))
                L.append(f"| {d} | " + " | ".join(cells) + " |")
            L.append("")
        path.write_text("\n".join(L) + "\n")

    # ---- logging
    def record(self, st, exp, rnd, vname, decision, best, note, extra=None):
        entry = {"time": now(), "id": exp["id"], "round": rnd, "variant": vname, "decision": decision, "note": note}
        row = f"| {entry['time']} | {exp['id']} | {rnd} | {vname} | **{decision}** | {exp.get('primary', '')} |"
        if best:
            pr = best["primary"]
            entry.update({"primary": pr, "p_holm": best.get("p_holm"),
                          "all": {m: {k: v for k, v in s.items()} for m, s in best["all"].items()}})
            row += f" {pr['odelta']:+.5f} | [{pr['ci'][0]:+.5f}, {pr['ci'][1]:+.5f}] | {best.get('p_holm', float('nan')):.3f} |"
            if extra:
                entry.update(extra)
        else:
            row += " | | |"
        row += f" {note} |\n"
        st["decisions"].append(entry)
        self.save_state(st)
        self.log(row)
        print(f"    -> {decision} {('(' + note + ')') if note else ''}", flush=True)

    def log(self, text, mode="a"):
        with open(self.log_path, mode) as f:
            f.write(text)

    # ---- commands
    def cmd_run(self, only=None):
        st = self.load_state()
        done = {d["id"] for d in st["decisions"] if d["decision"] != "RETRY"}
        queue = sorted(self.exps, key=lambda e: e["priority"])
        # settings keys let two runners split the queue (each with its own workdir/state.json)
        only = set(only or self.s.get("only_experiments") or [])
        skip = set(self.s.get("skip_experiments") or [])
        try:
            for exp in queue:
                if (only and exp["id"] not in only) or exp["id"] in skip:
                    continue
                if exp["id"] in done or exp.get("enabled", True) is False:
                    continue
                if any(a not in done for a in exp.get("after", []) if any(e["id"] == a and e.get("enabled", True) for e in self.exps)):
                    print(f"\n=== {exp['id']}: waiting for {exp['after']}")
                    continue
                self.run_experiment(exp, st)
                done.add(exp["id"])
        except BudgetExceeded:
            print("\nbudget (max_harness_calls) reached; rerun `run` to continue")
        self.cmd_status()

    def cmd_status(self):
        st = self.load_state()
        print("\nadopted globally:", json.dumps(st["global"]))
        for d, ov in st["gated"].items():
            print(f"adopted for {d}:", json.dumps(ov))
        for e in st["decisions"]:
            print(f"  {e['id']:<5} round {e['round']}  {e['variant']:<22} {e['decision']:<12} {e['note']}")

    def cmd_confirm(self, force=False):
        st = self.load_state()
        if st.get("confirm_done") and not force:
            raise SystemExit("confirmation already run once; use --force only if you accept a spent confirm set")
        base = self.run_config(st["confirm"], {}, {}, tag="v3.1")
        final = self.run_config(st["confirm"], st["global"], st["gated"], tag="final")
        stats = paired_bootstrap(base, final, self.levels, int(self.s.get("bootstrap", 2000)), 7)
        lines = ["# Confirmation on the frozen image set\n", f"{now()} · {len(st['confirm'])} images\n",
                 "| metric | v3.1 | final | Δ | 95% CI (oriented, < 0 = better) | p |", "|---|---|---|---|---|---|"]
        for m in REPORT_METRICS:
            r = stats[m]
            if r.get("missing"):
                continue
            ci = f"[{r['ci'][0]:+.5f}, {r['ci'][1]:+.5f}]" if "ci" in r else ""
            p = f"{r['p']:.3f}" if "p" in r else ""
            lines.append(f"| {m} | {r['base']:.5f} | {r['var']:.5f} | {r['delta']:+.5f} | {ci} | {p} |")
        (self.work / "CONFIRM.md").write_text("\n".join(lines) + "\n")
        st["confirm_done"] = True
        self.save_state(st)
        print("\n".join(lines))


class BudgetExceeded(Exception):
    pass


def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def cmd_compare(a, b, primary, levels, B):
    ta, tb = Table.from_csv(a, levels), Table.from_csv(b, levels)
    stats = paired_bootstrap(ta, tb, levels, B, 0)
    print(f"{'metric':<14}{'baseline':>11}{'variant':>11}{'rel Δ':>9}   oriented 95% CI      p")
    for m in REPORT_METRICS:
        r = stats[m]
        if r.get("missing"):
            continue
        ci = f"[{r['ci'][0]:+.5f}, {r['ci'][1]:+.5f}]" if "ci" in r else " " * 22
        p = f"{r['p']:.3f}" if "p" in r else ""
        star = " <- primary" if m == primary else ""
        print(f"{m:<14}{r['base']:>11.5f}{r['var']:>11.5f}{100 * r['rel']:>8.2f}%   {ci}  {p}{star}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["init", "run", "status", "confirm", "compare"])
    ap.add_argument("--settings", default=str(HERE / "runner_settings.json"))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", nargs="*", help="run only these experiment ids")
    ap.add_argument("--baseline")
    ap.add_argument("--variant")
    ap.add_argument("--primary", default="crps")
    ap.add_argument("--levels", default="0.5,0.8,0.9,0.95")
    ap.add_argument("--bootstrap", type=int, default=2000)
    a = ap.parse_args()
    if a.command == "compare":
        cmd_compare(a.baseline, a.variant, a.primary, [float(x) for x in a.levels.split(",")], a.bootstrap)
        return
    r = Runner(a.settings)
    {"init": lambda: r.cmd_init(a.force), "run": lambda: r.cmd_run(a.only),
     "status": r.cmd_status, "confirm": lambda: r.cmd_confirm(a.force)}[a.command]()


if __name__ == "__main__":
    main()
