#!/usr/bin/env bash
# Run only after the agreed #69 handoff. No fetch, checkout, training or upload.
set -euo pipefail
if (( $# != 6 )); then
  echo 'usage: bash research/finalists_finalmix.sh ROOT SOURCE QUICK STANDARD FULL COMMIT' >&2
  exit 2
fi
root=$(realpath -e "$1")
source_dir=$(realpath -e "$2")
quick=$(realpath -e "$3")
standard=$(realpath -e "$4")
full=$(realpath -e "$5")
[[ "$6" =~ ^[0-9a-f]{7,40}$ ]] || { echo "Expected a local Git commit" >&2; exit 2; }
commit=$(git rev-parse --verify "$6^{commit}")
git merge-base --is-ancestor a322eccd204364200b1be4d7d95cbbf214a947d7 "$commit"
for run in "$quick" "$standard" "$full"; do
  [[ -f "$run/run.json" && "$(dirname "$run")" != "$root" ]]
done
[[ "$(<"$root/dataset/manifest.sha256")" == a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615 ]]
[[ -f "$root/comparison/summary.json" && -f "$root/comparison-strongweight/summary.json" ]]
[[ ! -e "$root/comparison-finalmix" ]] || { echo "Existing finalmix comparison" >&2; exit 2; }
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export BLIS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1
# Retain a small, isolated source snapshot next to its receipts for reproduction.
stage=$(mktemp -d "$root/finalmix-${commit:0:12}.XXXXXX")
git archive "$commit" -- configs 'examples/*.py' 'research/*.py' 'trustfill/*.py' \
  challenge/scoring_client.py | tar -xf - -C "$stage"
cp configs/finalists.json configs/finalists-requirements.txt "$stage/configs/"
cp research/finalists*.py "$stage/research/"
git rev-parse HEAD > "$stage/integration-commit.txt"
cd "$stage"
"${PY:-python}" -m research.finalists_add finalmix --root "$root" --source "$source_dir" \
  --runs "$quick" "$standard" "$full" --commit "$commit"
"${PY:-python}" -m research.finalists_package finalmix --root "$root" --standard "$standard"
