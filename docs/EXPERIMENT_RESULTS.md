# Reproducible experimental results

Input data are synthetic academic assumptions. Every value below comes from a new run of the application engine.

## Demonstration operating day

Base seed 392. The restaurant stopped accepting orders after 840 minutes and closed the simulation at minute 1047.12.

| Measure | Result |
|---|---:|
| Arrivals | 278 |
| Completed | 197 |
| Abandoned | 81 |
| Rejected | 0 |
| Pending | 0 |
| Mean waiting time, min | 61.56 |
| Mean outbound delivery, min | 15.51 |
| Revenue, EGP | 31272 |
| Cost, EGP | 19,562.73 |
| Net profit, EGP | 11,709.27 |
| Profit margin, % | 37.44 |

## Analytical queue verification

Seed 392, duration 90,000 minutes, warm-up 18,000 minutes. Arrival and service rates are jobs/hour.

| λ | μ | Servers | Theory Wq (min) | Observed Wq (min) | Observed Lq | Observed λWq |
|---:|---:|---:|---:|---:|---:|---:|
| 12 | 20 | 1 | 4.500 | 4.337 | 0.873 | 0.873 |
| 18 | 12 | 2 | 6.429 | 6.182 | 1.863 | 1.858 |

At λ = 24, μ = 12 and c = 2 the benchmark flags an unstable system and suppresses stationary means.

## Scenario comparison

Ten independent replicates per scenario, with a matched seed list across scenarios. Ranking uses mean profit.

| Scenario | Net profit mean (EGP) | Profit SD | Profit 95% CI (EGP) | Completed | Mean wait (min) | Stockout exposure |
|---|---:|---:|---:|---:|---:|---:|
| High Capacity | 15,919.21 | 1,403.19 | 14,915.49 to 16,922.92 | 236.4 | 30.97 | 2.1% |
| Medium Restaurant | 13,142.21 | 1,015.59 | 12,415.75 to 13,868.66 | 201.0 | 69.23 | 1.2% |
| Supplier Delay | 12,518.13 | 927.13 | 11,854.94 to 13,181.31 | 187.5 | 46.69 | 28.8% |
| Peak Hours | 12,107.22 | 1,537.14 | 11,007.69 to 13,206.75 | 203.7 | 111.33 | 1.1% |
| Basic Restaurant | 3,095.60 | 674.80 | 2,612.91 to 3,578.30 | 79.2 | 88.06 | 0.0% |
| Understaffed | 2,283.35 | 884.79 | 1,650.45 to 2,916.24 | 75.8 | 118.04 | 0.0% |

Replication seeds: 1337813408, 1535224973, 3676912827, 308961273, 185342519, 4220346544, 3217981636, 424363660, 889652001, 981144509.

## Resource search and production LP

The balanced search evaluated the 12 combinations of 2–4 chefs and 2–5 drivers. Each used eight paired-seed replications. The constraints were at least 65% mean completion and at most EGP 28,000 mean operating cost.

The highest-scoring feasible combination used **4 chefs and 5 drivers**. It had a mean net profit of EGP 16,546.62, a mean wait of 31.64 minutes, and a mean completion rate of 82.6%. The profit 95% interval was EGP 15,291.56 to 17,801.68.

The separate Simplex production problem gave EGP **11,769.84** continuous contribution after 7 pivots. Component-wise floor rounding produced a validated feasible plan worth EGP **11,663.31**.

| Meal | Continuous quantity | Feasible whole quantity |
|---|---:|---:|
| Burger | 0.0000 | 0 |
| Pizza | 16.2500 | 16 |
| Chicken Meal | 7.0455 | 7 |
| Pasta | 37.5000 | 37 |
| Sandwich | 55.0000 | 55 |
| Salad | 0.0000 | 0 |

## Interpretation

Scenario means are sampling estimates. Waiting statistics use completed orders, so capacity choices should also be assessed against service rate and abandonment. Confidence intervals here are marginal intervals for means. A formal comparison of two alternatives would use confidence intervals on their paired replication differences.
