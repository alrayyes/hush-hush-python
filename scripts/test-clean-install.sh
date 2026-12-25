#!/usr/bin/env sh
set -eu

# Installs the built wheel with its declared dependencies only, then imports
# every module in it. The dev group pulls in packages the SDK needs at run time,
# so no test run from the project environment can see one missing from
# [project].dependencies (alrayyes/hush-hush-python#436).

cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

uv build --quiet --wheel --out-dir "$work/dist"
uv venv --quiet "$work/venv"
uv pip install --quiet --python "$work/venv/bin/python" "$work"/dist/*.whl

cd "$work"
"$work/venv/bin/python" -I - <<'PY'
import importlib
import pkgutil

import hush_hush

for module in pkgutil.walk_packages(hush_hush.__path__, "hush_hush."):
    importlib.import_module(module.name)
PY
