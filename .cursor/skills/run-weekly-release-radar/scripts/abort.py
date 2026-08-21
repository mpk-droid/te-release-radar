#!/usr/bin/env python3
"""Abort weekly release radar run with a clear error (exit 2)."""

from __future__ import annotations

import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reason", required=True, help="Why the run was aborted")
    args = parser.parse_args()
    print(f"ERROR: {args.reason}", file=sys.stderr)
    print(
        "Fix: enable productpages MCP in Settings → Tools & MCP, authenticate, then retry.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
