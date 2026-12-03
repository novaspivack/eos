# Quick start

Run the setup commands in README.md. Inspect the clean example without changing it:

```sh
python framework/epic.py ready --epic examples/EPIC_001_DEM
python framework/epic.py brief S2-01 --epic examples/EPIC_001_DEM
python framework/audit_state.py lookup --epic examples/EPIC_001_DEM --query example
```

Create a disposable instance, complete its draft, then inspect the newly ready review:

```sh
python scripts/create_example.py --output scratch/EPIC_001_DEM
python framework/epic.py status S1-01 done --epic scratch/EPIC_001_DEM --note "Synthetic draft checked locally"
python framework/epic.py ready --epic scratch/EPIC_001_DEM
python framework/epic.py checkpoint --epic scratch/EPIC_001_DEM
```

The review card and claim remain open. Completing a card does not establish a claim
or authorize release. Edit the finding text in `evidence/example.md`, then validate:

```sh
python framework/epic.py validate --strict --epic scratch/EPIC_001_DEM
```

This should fail on the stale section binding. Review the change before recording a
new evidence hash; do not simply refresh hashes to regain a green result.

Install into another project only after reviewing its existing instructions:

```sh
python scripts/install.py --destination /path/to/your-project
```

The installer creates `eos/` and `AGENTS.eos.example.md`; it never overwrites existing
files or `AGENTS.md`. Review the example and merge relevant guidance yourself. See
[installation details](docs/INSTALLATION.md).
