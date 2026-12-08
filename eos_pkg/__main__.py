"""Allow running EOS via ``python -m eos_pkg ...``."""

from __future__ import annotations

from eos_pkg import main

if __name__ == "__main__":
    raise SystemExit(main())
