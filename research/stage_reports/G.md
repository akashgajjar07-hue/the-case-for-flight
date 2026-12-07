# Gate G: publication, deployment and live verification

- Pre-publication audit passed: allow list, secrets scan of tree and history, no local paths, no private or raw files, size limits.
- GitHub account checked before publication: the login contains both parts of the author's name.
- Public repository created; main pushed after the audit.
- CI (Python, web, browsers) and the Pages deployment succeeded.
- Live check: pages, assets, fonts and data load; live data hashes equal the local export.
- Live browser tests pass in Chromium and WebKit, including the accessibility scan, narrow screens and the interactive tools.
- Live Lighthouse mobile scores recorded for both routes.
- Completion report: research/COMPLETION_REPORT.md.
