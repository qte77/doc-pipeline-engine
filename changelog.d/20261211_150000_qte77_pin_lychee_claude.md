### Changed

- `make setup` should run serially: under `-j`, two global npm installs (Claude Code and
  `markdownlint-cli2`) would run at once, which is untested. CONTRIBUTING says so
- The setup tests run with a sandbox PATH that links only the system tools the recipes need, so a
  real uv, npm, claude or lychee in `/usr/bin` or `/bin` is never reached

### Fixed

- A failed checksum check in `setup_uv` or `setup_lychee` now says why: a digest mismatch, or a
  missing or non-GNU `sha256sum`. It still stops before anything runs

### Security

- `setup_lychee` installs a pinned lychee (`LYCHEE_VERSION`, 0.24.2) instead of the latest release,
  and checks the tarball against `LYCHEE_SHA256` before unpacking it; a mismatch stops the setup
- `setup_claude_code` installs an exact npm version of Claude Code (`CLAUDE_CODE_VERSION`, 2.1.341,
  the `latest` dist-tag) instead of piping the vendor's install script to bash. This pin is weaker
  than the uv and lychee pins: no digest is kept in the repo, so integrity comes from the npm
  registry only, and the package's postinstall script runs at install
- Both pins apply only when the tool is missing. Claude Code's own updater may move it to a newer
  version later
