#!/bin/zsh
cd -- "$(dirname "$0")" || exit 1
exec python3 transit/transit_connectivity/serve_heatmap.py
