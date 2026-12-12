# Smart Restaurant Simulation and Resource Optimization System

**Simulation of Engineering Systems · Academic project report**

## 1. Abstract

This project models a restaurant with stochastic arrivals, limited employees, cooking stations, seating, drivers, and a replenishing ingredient inventory. A discrete-event engine computes operational and financial outcomes. Two optimization modules evaluate staffing and inventory alternatives through repeated simulations and solve a separate menu-production linear program. The demonstration uses synthetic Egyptian-pound inputs and provides reproducible evidence against queueing benchmarks, invariants, and reference LP exercises.

## 2. Introduction

Restaurant demand varies by time of day. Staffing changes waiting time and service capacity, while inventory, wages and travel determine the economics of filling an order. A simulation lets a planner evaluate these decisions on the same demand assumptions across scenarios.

## 3. Problem statement

Select staffing, table capacity, inventory rules and shifts under a budget while controlling waiting, delivery delays and stockouts. Multiple stages share resources, and satisfying one service objective may cause another stage to become the bottleneck.

## 4. Project objectives

Model complete order lifecycles, instrument the relevant queues and costs, verify the event engine, compare multi-run scenario results, and expose both resource search and Simplex decisions through a local web interface.

## 5. Scope

A run covers a single operating window and optionally clears outstanding work after intake closes. A dine-in group occupies one table, a chef needs one cooking station, and a driver finishes a single delivery and required return before taking another. Each order contains one modeled meal.

## 6. System description

Customers place orders through cashiers. Dine-in parties then wait for seating. Both order types enter recipe checks and production. Waiters serve the dining room. Drivers collect ready delivery orders and remain assigned until return. Suppliers carry ingredient purchase orders independently of food service. See the [system flowchart](SIMULATION_MODEL.md#workflow).

## 7. Simulation methodology

Following the course study stages, the work defines the boundary and assumptions, implements the event calendar, verifies invariants and a hand-solvable benchmark, conducts repeated experiments, and reports results and limitations. The [simulation model](SIMULATION_MODEL.md) specifies event ordering and closing behavior.

## 8. Mathematical model

State consists of order stages, queue contents, employee and station assignments, physical and ordered inventory, and the financial ledger. Each timestamped event updates state. Time-weighted measures integrate the state over each interval between changes. [Mathematical formulas](MATHEMATICAL_FORMULAS.md) documents all performance relationships.

## 9. Probability distributions

Piecewise exponential interarrivals form a nonhomogeneous arrival process with constant intensity within each operating period. Weighted draws form the menu and channel mix. Triangular service defaults encode minimum, most likely and maximum values. Configurable fixed, uniform, normal, exponential, Poisson and discrete draws support controlled experiments. Stable activity-specific seeds preserve reproducibility.

## 10. Queuing systems

Resource pools use FCFS waiting. Cashiers, chefs, waiters, tables, stations and drivers have finite capacities. Where a job requires two resources, chef and station are seized together. The isolated M/M/c benchmark provides controlled comparison with M/M/1 and M/M/c theory. See the [queue diagram and formulas](MATHEMATICAL_FORMULAS.md#queues).

## 11. Inventory model

Recipes and delivery packaging are reserved atomically. Pre-production cancellations put unused quantities back into stock. Continuous review follows a fixed-lot rule. Periodic review orders up to a target. Outstanding supplier orders enter inventory position, while the configured shortage response determines customer-facing behavior.

## 12. Financial model

Revenue is recognized on completed service. Costs account for fixed expenses, ingredients, labor, prep costs, delivery fuel, holding and shortage penalties. Purchases are visible as separate receipts cash flow. Lost sales remain a counterfactual measure. Total net profit is recognized revenue less operating cost.

## 13. Simplex optimization

The LP maximizes expected meal contribution subject to initial ingredients, time, budget and per-meal demand. The Simplex solver records the full tableau sequence for inspection through the Python interface. Flooring the continuous solution gives a distinct feasible whole-meal plan after testing all constraints. The simulation optimizer evaluates stochastic operations and has a different objective and feasible set.

## 14. System architecture

The browser runs an event-trace viewer and analysis dashboards. A local Python service handles runs and exports and stores configuration and experiment archives in SQLite. [Architecture, event flow, ERD and class diagrams](ARCHITECTURE.md) describe the implementation boundary.

## 15. Implementation

A binary heap orders events by simulated timestamp and insertion sequence. Queue resources integrate waiting and staffing time at state changes. The server returns state transitions to an HTML/CSS/JavaScript client. JSON configuration editing exposes every supported parameter. PDF and workbook output use optional Python packages.

## 16. Verification and validation

Tests check queue integrals, fulfillment and return ordering, capacity concurrency, stock conservation, terminal outcome reconciliation, financial consistency and reproducibility. Long stationary queue simulations compare observed measurements with queueing theory. Browser tests exercise all 10 routes and validate playback and export interactions. Operational predictive validation would require restaurant measurements. [Verification guide](TESTING_GUIDE.md)

## 17. Simulation experiments

Experiments include a demonstration day, two controlled analytical queue benchmarks, six staffing/demand/supplier scenarios, a constrained 12-candidate grid, and a production LP. [Experimental results](EXPERIMENT_RESULTS.md) lists actual output, confidence intervals and the precise run settings.

## 18. Results and discussion

The simulated M/M/1 mean wait was 4.337 minutes versus 4.500 analytically. The M/M/2 mean was 6.182 minutes versus 6.429 analytically. The baseline restaurant completed 197 of 278 orders and returned EGP 11,709.27 net profit on synthetic inputs. The constrained balanced search selected four chefs and five drivers among 12 evaluated combinations, with an estimated mean profit of EGP 16,546.62. In the restaurant model, driver return creates a capacity requirement beyond outbound delivery. Measuring only mean wait for completed orders can make high-abandonment scenarios look deceptively fast. The report therefore compares waiting alongside profit, completions, and stockout exposure.

## 19. Scenario comparison

Basic, Medium, High Capacity, Peak Hours, Understaffed and Supplier Delay have distinct outcomes under matched replication seeds. The app ranks scenarios by the chosen objective and displays the mean, dispersion and profit confidence interval. The [results tables](EXPERIMENT_RESULTS.md#scenario-comparison) record the actual ranking.

## 20. Limitations

Parameters are synthetic. The modeled unit is a one-meal transaction, menu substitutions are accepted deterministically when offered, tables have uniform capacity, and expense and arrival profiles simplify real behavior. Spoilage, random failures, priority order queues, back-to-back operating days, and exact integer programming are beyond this implementation. Search comparisons estimate performance over a finite parameter grid.

## 21. Future work

Calibrate demand and service distributions with timestamped field observations, estimate uncertainty with paired differences, add a multiday model with inventory aging, and compare continuous, rounded and exact integer production choices.

## 22. Conclusion

The simulator makes the relationships among demand, shared resource capacity, inventory, delays, and profit observable and reproducible. It supports both exploratory simulation and a structured Simplex exercise, with mathematical conditions and assumptions visible to the evaluator.

## 23. References

1. Omar, Walaa. *Simulation of Engineering Systems*, lectures 1–7, supplied course PDFs. [Lecture-by-lecture evidence and page references](LECTURE_MAPPING.md)
2. Egyptian Chinese University, Faculty of Engineering. *Simulation of Engineering Systems*, Sheets 1–3, supplied course worksheets.
