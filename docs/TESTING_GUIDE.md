# Testing and verification

Run the automated unit suite from the project root:

```sh
python -m unittest discover -s tests -v
```

The suite checks low and high demand, simultaneous capacity and cooking-station limits, zero drivers, driver return, shortage handling, stock conservation, both reorder policies, supplier delays, abandonment with recipe recovery, demand periods, no arrivals, revenue reconciliation, time-weighted measures, fixed-seed equivalence, shifts, dining duration, distributions and input ranges. The decision tests verify M/M/1 and M/M/2 against simulation, unstable detection, Little's Law, Student t intervals, feasibility-constrained resource search and Simplex feasible/infeasible/unbounded outcomes.

## Browser smoke test

The test starts a real Chromium browser and expects the application server on port 8000. Install Playwright in your local test environment, install its Chromium build, start the Python server, and then run:

```sh
npm install --no-save --no-package-lock playwright
npx playwright install chromium
node tests/browser_smoke.cjs
```

Set `RESTAURANT_URL` for a nondefault address and optionally `RESTAURANT_BROWSER` for an existing Chromium executable. PDF and Excel export checks require the Python dependencies. The test creates one named configuration. Point `RESTAURANT_DB` at an isolated test database when starting the server if you wish to keep that test configuration out of the main library.

The test verifies all 10 navigation routes, replay pause/resume/reset, financial event reconciliation, configuration saving, the benchmark, the queue and inventory tables, export file signatures, theme, and mobile overflow.

## Reproduce the written evidence

```sh
python -m notebooks.generate_evidence
```

This regenerates `docs/EXPERIMENT_RESULTS.md` from deterministic simulation runs. Use `--pdf path/to/demo.pdf` to generate the accompanying demonstration report. The notebook provides a second server-independent path to the queue formulas, experiments and LP.
