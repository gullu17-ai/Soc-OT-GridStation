#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_dir"
python3 run_simulation.py --output evidence/latest
python3 -m unittest discover -s tests -v
echo "Evidence created in $project_dir/evidence/latest"
echo "Start the dashboard with: ./scripts/run_dashboard.sh"
