#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

fail() { echo "init: $*" >&2; exit 1; }

py=""
for candidate in ${PYTHON:-python3.13 python3.12 python3.11 python3 python}; do
    if "$candidate" -c "" >/dev/null 2>&1; then
        py="$candidate"
        break
    fi
done
[ -n "$py" ] || fail "Python not found; install Python 3.11-3.13 or set PYTHON"

"$py" -c "import sys; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 13))" \
    || fail "Python 3.11-3.13 required (gensim has no wheel for newer versions), found $("$py" -V 2>&1)"

if [ ! -d .venv ]; then
    echo "Creating .venv with $("$py" -V 2>&1)"
    "$py" -m venv .venv
fi

if [ -x .venv/bin/python ]; then
    venv_py=.venv/bin/python
elif [ -x .venv/Scripts/python.exe ]; then
    venv_py=.venv/Scripts/python.exe
else
    fail ".venv has no Python interpreter; delete .venv and run again"
fi

"$venv_py" -m pip install --upgrade pip

# With an NVIDIA GPU, install a CUDA build of torch first (PyPI has only CPU torch for Windows);
# TORCH_CUDA overrides the build (e.g. cu128) and TORCH_CUDA=cpu keeps the PyPI one.
if [ -z "${TORCH_CUDA:-}" ] && command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
    TORCH_CUDA=cu130
fi
if [ -n "${TORCH_CUDA:-}" ] && [ "$TORCH_CUDA" != cpu ] \
    && ! "$venv_py" -c "import sys, torch; sys.exit(torch.version.cuda is None)" >/dev/null 2>&1; then
    index="https://download.pytorch.org/whl/$TORCH_CUDA"
    echo "Installing CUDA torch from $index"
    "$venv_py" -m pip uninstall -y torch
    "$venv_py" -m pip install torch --index-url "$index"
fi

"$venv_py" -m pip install -r requirements.txt

if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env; set GITHUB_TOKEN in it before crawling."
fi

for example in config/*.toml.example; do
    target="${example%.example}"
    if [ ! -f "$target" ]; then
        cp "$example" "$target"
        echo "Created $target from its example."
    fi
done

cat <<EOF

Setup complete. Next:
  $venv_py -m crawler check
  $venv_py -m crawler fill        (or: run --hours 2)
  $venv_py -m sbs corpus all
  $venv_py -m pytest
  $venv_py -m jupyter lab notebooks/corpus_review.ipynb
EOF
