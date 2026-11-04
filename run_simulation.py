#!/usr/bin/env python3
"""Run the complete safe smart-grid SOC laboratory simulation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from smartgrid_soc.config import DEFAULT_CONFIG, load_config
from smartgrid_soc.simulator import run


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    result.add_argument("--output", type=Path, default=Path("evidence/latest"))
    return result


def main() -> int:
    args = parser().parse_args()
    metrics = run(load_config(args.config), args.output)
    print(json.dumps({"output": str(args.output.resolve()), "metrics": metrics}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
