"""Checked extension of the read-only #61 index with #15, #59 and STEM #19."""

import argparse
from pathlib import Path

import numpy as np

from research import finalmix_generate as gen
from research import lookup_oof as oof
from research import strongweight_generate as original
from research import strongweight_oof as bank
from trustfill import data
from trustfill.storage import checksum, digest, environment, save_json

FOLDER = Path("finalmix/oof")
BASE = bank.SOURCES / "base"
WAVE = bank.SOURCES / "wavelet"


def link(root, key, source):
    path = root / key
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_symlink() and not path.exists():
        path.symlink_to(source.resolve(strict=True), target_is_directory=True)
    if path.resolve(strict=True) != source.resolve(strict=True):
        raise ValueError(f"{key}: changed input directory")


def wavelet_runs(full, standard, cases, software):
    cfg = oof.read("configs/wavelet.json")
    primary = dict(cfg, mode="full", methods={"wavelet": gen.method("wavelet")})
    info, rows = oof.checked_run(full, primary, cases)
    previous, overlap = oof.checked_run(standard, dict(cfg, mode="standard"), cases)
    expected = dict(software, packages=software["packages"] | {"PyWavelets": "1.10.0"})
    if info["software"] != expected or previous["software"] != expected:
        raise ValueError("Incompatible #15 software")
    return rows, overlap


def cs_available(root, proof):
    if proof["cs_estimate_s"] >= gen.CS_LIMIT:
        return False
    timing = root / bank.RAW / "cs.json"
    if not timing.exists():
        raise ValueError("Missing CS completion proof")
    return oof.read(timing)["seconds"] < gen.CS_LIMIT


def build(root, cases, source, full, standard):
    """Materialize only the new columns and bind the unchanged base by hash."""
    proof = gen.checked_pilot(root, cases)
    pilot = {r["case_id"]: r for r in proof["rows"]}
    base = bank.read_index(source)
    if base["catalog"] != oof.catalog() | original.supplement():
        raise ValueError("Changed #61 parameters or code")
    old = base["software"]
    current = environment()
    if (
        any(old[k] != current[k] for k in ("python", "platform"))
        or any(current["packages"].get(k) != v for k, v in old["packages"].items())
        or current["packages"].get("PyWavelets") != "1.10.0"
    ):
        raise ValueError("Incompatible runtime")
    rows, overlap = wavelet_runs(full, standard, cases, old)
    link(root, BASE, source)
    link(root, WAVE, full.parent)
    cs = cs_available(root, proof)
    keep = {n: v for n, v in proof["catalog"].items() if n != "cs" or cs}
    index = dict(
        base,
        catalog=base["catalog"] | keep,
        base_sha256=digest(base),
        parts={},
        wavelet_standard=len(overlap),
    )
    origins = {n: digest([v, base["manifest"], base["seed"]]) for n, v in keep.items()}
    for fold in range(data.FOLDS):
        new = {}
        for case, members in bank.evaluation_rows(
            source, cases, "full", fold, "validation"
        ):
            cid = case.case_id
            wave = oof.member_record(case, full, rows[cid]["wavelet"])
            if fold == 0:
                for key in ("wavelet", "axes", "harmonic", "patch_smooth"):
                    record = oof.member_record(case, standard, overlap[cid][key])
                    expected = wave if key == "wavelet" else members[key]
                    if record["sha256"] != expected["sha256"]:
                        raise ValueError(f"#15 Standard differs for {key} on {cid}")
            wave["path"] = str(WAVE / wave["path"])
            extra = {"wavelet": wave}
            ident = bank._identity(case, base["seed"])
            for name in ("gmrf_aniso", "cs"):
                if name == "cs" and (case.dataset != "stem" or not cs):
                    continue
                extra[name] = bank._raw_member(
                    root, case, name, ident["seed"], origins[name]
                )
            if cid in pilot and any(
                pilot[cid][n + "_hash"] != m["sha256"] for n, m in extra.items()
            ):
                raise ValueError(f"Different live pilot prediction for {cid}")
            new[cid] = dict(ident, members=extra)
        file = root / FOLDER / f"{fold}.json"
        save_json(file, new)
        index["parts"][str(fold)] = checksum(file)
        print(f"Verified fold {fold}, {len(new)} cases", flush=True)
    if cs:
        info = oof.read(root / bank.RAW / "cs.json")
        if info["origin"] != origins["cs"]:
            raise ValueError("CS timing from a different run")
        seconds = 0.0
        for c in cases:
            if c.dataset == "stem":
                with np.load(
                    root / bank.RAW / "cs" / f"{c.case_id}.npz", allow_pickle=False
                ) as archive:
                    seconds += float(archive["inference_s"])
        if not 0 < seconds < gen.CS_LIMIT:
            raise ValueError("CS time exceeded")
    save_json(root / FOLDER / "index.json", index)


def read_index(root):
    index = oof.read(root / FOLDER / "index.json")
    base = bank.read_index(root / BASE)
    extra = {
        n: gen.candidate(n) for n in gen.COMMITS if n != "cs" or n in index["catalog"]
    }
    if (
        index["base_sha256"] != digest(base)
        or index["parts"].keys() != bank.PARTS
        or any(
            index[k] != base[k] for k in ("split_id", "manifest", "seed", "software")
        )
        or base["catalog"] != oof.catalog() | original.supplement()
        or index["catalog"] != base["catalog"] | extra
    ):
        raise ValueError("Incompatible extended index")
    return index


def _rows(root, cases, mode, fold, role):
    index = read_index(root)
    base = root / BASE
    if role == "train":
        rows = bank.inner_rows(base, cases, mode, fold)
    else:
        rows = bank.evaluation_rows(base, cases, mode, fold, role)
    # #61 enforces the group split. Read a new partition only when #61 yields
    # a case from the same partition. The other roles never expose losses.
    part = None
    for case, original_members in rows:
        if case.fold != part:
            part = case.fold
            extra = bank._partition(root / FOLDER, index, part)
        row = extra[case.case_id]
        if any(row[k] != v for k, v in bank._identity(case, index["seed"]).items()):
            raise ValueError(f"Unpaired new predictions for {case.case_id}")
        members = {
            n: dict(m, path=str(BASE / m["path"])) for n, m in original_members.items()
        }
        expected = set(index["catalog"])
        if case.dataset != "stem":
            expected -= {"fourier", "cs"}
        if row["members"].keys() != expected - members.keys():
            raise ValueError(f"Unexpected additions for {case.case_id}")
        for n, m in row["members"].items():
            members[n] = m if role == "train" else {k: m[k] for k in ("path", "sha256")}
        yield case, members


def inner_rows(root, cases, mode, fold):
    yield from _rows(root, cases, mode, fold, "train")


def evaluation_rows(root, cases, mode, fold, role):
    if role not in ("calibration", "validation"):
        raise ValueError("Expected calibration or validation")
    yield from _rows(root, cases, mode, fold, role)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "source", "bank", "wavelet", "standard"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    build(
        args.root,
        oof.dataset(args.source, args.root),
        args.bank,
        args.wavelet,
        args.standard,
    )
