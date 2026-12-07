# Gate F: website

- Vite and TypeScript, two routes, self-hosted fonts, static JSON exported from result files with schema checks.
- Build passes. Web unit tests pass (5).
- Browser tests at 360, 768 and 1280 px: Chromium and WebKit all pass. Firefox does not launch on the build machine
  ("Could not find profile folder"), so Firefox is verified by the `browsers` job in CI after publication.
  In CI the accessibility scan of the home page crashes headless Firefox itself ("Page crashed"), so that one scan is
  skipped there; every other Firefox test passes, and Chromium and WebKit run the scan.
- Accessibility (axe): no serious or critical violations on either route.
- Lighthouse, mobile: performance 100, accessibility 100, best practices 100 on both routes (local preview).
- Every rendered research number equals its file and key; the claims checker passes on the rendered text.
- No simulated element refers to a fleet size outside those executed.
- Screenshots at three widths inspected; ten issues fixed (see F_critique.md).
