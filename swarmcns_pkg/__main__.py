"""Allow running SwarmCNS via ``python -m swarmcns_pkg ...``."""

from __future__ import annotations

from swarmcns_pkg import main

if __name__ == "__main__":
    raise SystemExit(main())
