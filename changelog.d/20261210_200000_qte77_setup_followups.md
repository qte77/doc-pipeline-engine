### Changed

- `setup_dev` now only lists prerequisites (`setup_uv`, `setup_claude_code`, `setup_npm_tools`,
  `setup_lychee`) and has no recipe of its own. Its plain `uv sync` is gone, so `setup_uv`'s
  `uv sync --frozen` is the one sync, and `uv.lock` is no longer rewritten when it drifts from
  `pyproject.toml`

### Fixed

- `make -n setup` no longer runs part of the setup: `setup_dev` called `$(MAKE)`, which make runs
  even under `-n`, and with `.ONESHELL` that ran its `uv sync`
- `make -j setup` no longer races: `setup_dev` depends on `setup_uv`, so uv is installed before
  anything uses it
- `setup_lychee` removes its temp directory when the download or unpacking fails. The steps run as
  separate lines with an `EXIT` trap, instead of one `&&` chain that `set -e` did not stop

### Security

- `setup_uv` installs a pinned uv (`UV_VERSION`, 0.13.7) from the GitHub release asset and checks
  the installer against `UV_INSTALLER_SHA256` before running it; a mismatch stops the setup
- `setup_npm_tools` installs a pinned `markdownlint-cli2` (`MARKDOWNLINT_CLI2_VERSION`, 0.22.0, the
  version CI's lint workflow runs). The pin covers that package, not its dependencies
- Both pins apply only when the tool is missing; an installed uv or `markdownlint-cli2` of any
  version is kept
