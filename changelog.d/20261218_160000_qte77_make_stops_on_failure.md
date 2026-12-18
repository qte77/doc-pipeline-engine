### Fixed

- `make` recipes stop at the first failing command (`.SHELLFLAGS := -ec`). Before, `make docs_contracts`,
  which CI runs, passed when the generator failed and left `docs/contracts.md` unchanged.
