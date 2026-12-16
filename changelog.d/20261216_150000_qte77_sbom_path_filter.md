### Changed

- The SBOM workflow runs on a push to `main` only when `pyproject.toml` or `uv.lock` changed. Before,
  almost every push opened a new SBOM PR. Other changes, such as action pins, reach the SBOM with the
  weekly run. The manual start stays.
