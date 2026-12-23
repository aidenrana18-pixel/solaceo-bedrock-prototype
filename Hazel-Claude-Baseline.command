#!/bin/zsh
set -eu
cd "${0:A:h}"
echo "Hazel • 100 synthetic conversations with Claude Haiku 5.5"
echo "Local cumulative limit USD 0.50. No personal chat history is used."
.venv/bin/python -m scripts.claude_baseline --live
