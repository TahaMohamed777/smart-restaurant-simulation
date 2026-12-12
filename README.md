# Smart Restaurant Simulation and Resource Optimization System

**Mise** is a local discrete-event simulation and decision-support application for the Simulation of Engineering Systems course. Use it to study how restaurant capacity, demand, queues, supplier lead times, and costs affect service and profitability.

## GitHub Pages dashboard

The hosted dashboard runs the same Python engine in a Web Worker through Pyodide. The first run downloads the browser runtime. Scenario configurations are stored in this browser for the site. The separately available local Python service retains its SQLite archive.

To build the static site, run `python scripts/build_pages.py path/to/site`. Publish the resulting directory as the root of the `gh-pages` branch and select that branch under **Settings → Pages**.

## Run locally

Prerequisites are Python 3.10 or later and a modern browser. The core application and backend tests use only Python's standard library. Install the optional dependencies for PDF and Excel exports. SQLite initializes automatically under `data/` on the first request.

### Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend.server
```

### macOS and Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m backend.server
```

Open [localhost:8000](http://127.0.0.1:8000/). The UI immediately runs the seeded demonstration. Use `--port 8001` if port 8000 is occupied. Frontend files are served by the same process, so they need no build or separate installation. Leave the terminal running while using the app.

Optional Docker startup:

```bash
docker compose up --build
```

### Verification

```bash
python -m unittest discover -s tests -v
```

Run that command with the same Python executable you used to start the server. For the browser test and report reproduction, see the [testing guide](docs/TESTING_GUIDE.md).

## Demonstration path

1. Review the baseline results on **Overview**.
2. Open **Live simulation**, press **Step**, then resume at a higher speed. Filter the event log by resource or event type.
3. Open **Queuing analysis** and run the controlled M/M/2 benchmark. Change servers and rates to see a stable M/M/1 case and an overload warning.
4. Read the queue timeline by cashier in **Queuing analysis**.
5. Choose an ingredient in **Inventory simulation** to inspect demand, stock levels, and purchases chronologically.
6. Export evidence from **Reports & documentation**. The notebook covers the separate optimization and replication analyses.

## Coursework and design decisions

- [Academic report](docs/PROJECT_REPORT.md)
- [Verified lecture mapping](docs/LECTURE_MAPPING.md)
- [Reproducible experimental results](docs/EXPERIMENT_RESULTS.md)
- [Architecture](docs/ARCHITECTURE.md) and [model](docs/SIMULATION_MODEL.md)
- [Mathematical formulas](docs/MATHEMATICAL_FORMULAS.md)
- [User guide](docs/USER_GUIDE.md)
- [Jupyter notebook](notebooks/simulation_analysis.ipynb)

This edition uses a Python event calendar, a local REST server, SQLite, and browser-native ES modules and SVG charts. FastAPI, SimPy, React, Vite, and SciPy were unavailable in the build environment. The chosen implementation runs without a package registry for the core functionality. Live controls replay the recorded backend event trace. Optional spoilage, random failures, and priority queues are outside this implementation. Employee breaks and temporary unavailability can be planned with shifts.
