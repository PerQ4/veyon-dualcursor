"""Builds the Rust core into the active virtualenv.

Usage:
    python scripts/build_native.py
    python scripts/build_native.py --wheel
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CRATE = ROOT / "rust" / "veyon-core"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--wheel", action="store_true", help="Build a wheel instead of installing")
    args = parser.parse_args()

    maturin = shutil.which("maturin")
    if not maturin:
        print("maturin not found. Install it with: pip install maturin", file=sys.stderr)
        return 1
    if not shutil.which("cargo"):
        print(
            "cargo not found. Install Rust: https://rustup.rs/",
            file=sys.stderr,
        )
        return 1

    command = [maturin, "build" if args.wheel else "develop", "--release"]
    print("+", " ".join(command), f"(cwd={CRATE})")
    return subprocess.call(command, cwd=CRATE)


if __name__ == "__main__":
    raise SystemExit(main())
