#!/bin/zsh
set -eu
cd "${0:A:h}"
exec .venv/bin/python -m scripts.hazel_model_free
