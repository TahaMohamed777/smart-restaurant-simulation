# System architecture

```mermaid
flowchart LR
  UI[Browser views and charts] -->|REST JSON| API[Python REST server]
  API --> DB[(SQLite archive)]
  API --> DES[Discrete-event calendar]
  DES --> R[FCFS resource pools]
  DES --> I[Inventory and suppliers]
  DES --> P[Random streams]
  DES --> F[Financial ledger]
  DES --> T[Event timeline and summaries]
  API --> E[Replications and resource search]
  E --> DES
  API --> LP[Simplex tableau]
  API --> X[CSV, Excel, PDF export]
  T --> UI
```

- `backend/config.py` defines editable defaults, presets and validation.
- `backend/engine.py` runs the arrival, cashier, production, dining and driver event paths.
- `queueing.py` integrates queue lengths and resource time and supplies the analytical benchmark.
- `probability.py`, `inventory.py` and `finance.py` handle sampling, supplier and recipe ledgers, and accounting.
- `experiments.py` runs replication statistics, comparisons and the bounded resource search. `simplex.py` solves the independent production model.
- `server.py`, `storage.py` and `exports.py` supply the REST interface, SQLite archive and downloads.
- `frontend/` contains HTML and CSS, reusable chart and form modules, analysis views and event playback. The same server hosts the UI and API.

## Event and request boundary

`POST /api/run` computes a run on the backend and returns its configuration, KPI summary, resource and ingredient summaries, sampled chart history and full event trace. The browser applies trace events in order. Playback can pause, resume, stop or step without starting another stochastic experiment.

`POST /api/validate`, `/api/replications`, `/api/compare`, `/api/optimize`, `/api/simplex`, `/api/queue-validation`, and `/api/export` expose the remaining actions. `GET /api/defaults` loads presets. `GET /api/saved?kind=configuration` and `POST /api/saved` read and write the scenario library. The server also archives run summaries, replication analyses, comparisons and searches.

## Storage ERD

```mermaid
erDiagram
  ARTIFACT {
    INTEGER id PK
    TEXT kind
    TEXT name
    TEXT payload
    TEXT saved_at
  }
```

A unique database constraint on `(kind, name)` distinguishes the editable configuration library from the run and analysis archives. Each archive stores JSON snapshots. Detailed event traces are returned to the browser and can be exported.

## Runtime class diagram

```mermaid
classDiagram
  class Simulation {
    calendar
    config
    orders
    run()
    at()
    results()
  }
  class Pool {
    units
    waiting
    integrate()
    dispatch()
    metrics()
  }
  class Inventory {
    level
    on_order
    reserve()
    review()
    receive()
  }
  class Handler {
    do_GET()
    do_POST()
  }
  Handler ..> Simulation : invokes
  Simulation "1" *-- "6" Pool : owns
  Simulation "1" *-- "1" Inventory : owns
  Inventory ..> Simulation : schedules receipts
```

The server is intended for local coursework. The default bind address is loopback. A configuration write uses a short SQLite transaction. Independent run requests have isolated simulation states and independent database connections.
