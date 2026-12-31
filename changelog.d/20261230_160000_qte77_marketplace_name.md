### Fixed

- `.claude/settings.json` names the plugin marketplace `qte77-claude-code-plugins`, the `name`
  in qte77/claude-code-plugins' `marketplace.json`, and adds it under
  `extraKnownMarketplaces`. The plugins were listed as `@qte77/claude-code-plugins`, the repo
  path, which Claude Code does not resolve, so `python-dev`, `commit-helper` and
  `docs-governance` did not install. `CONTRIBUTING.md` names the marketplace the same way
