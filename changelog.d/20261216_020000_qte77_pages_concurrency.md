### Fixed

- The Pages workflow runs one deploy at a time, so an older build can no longer finish last and
  replace a newer site. ADR-0002 and the roadmap describe the current two-job deploy on push to
  `main`.
