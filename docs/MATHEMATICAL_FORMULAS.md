# Mathematical model

## Probability

- Uniform `U(a,b)` gives bounded, equally likely time values. Use it when only credible lower and upper limits are known.
- Exponential with mean `a` models independent memoryless gaps or service. Piecewise Poisson arrivals use rate `lambda / 60` per minute, independently within each demand period.
- Normal with mean `a` and standard deviation `b` is clipped at zero. This creates a point mass at zero and changes the mean. The LP uses the mean of the clipped normal.
- Poisson with mean `a` gives integer event counts, such as group-size inputs. It is distinct from exponential gaps in a Poisson process.
- Triangular `(a,b,c)` uses minimum, mode and maximum. Its mean is `(a+b+c)/3`.
- Discrete weights are normalized before choosing a value. Menu and channel selection are also discrete draws.
- Fixed inputs are useful for hand-checking event timelines. A renewal multiplier divides a draw by its expected value before scaling it to the period mean gap. A 0.01-minute minimum prevents zero-gap loops.

Draws are keyed by seed, order ID, and activity. Supplier draws use ingredient and purchase index. Comparisons reuse a generated replication seed list. Equal-rate cases therefore share arrival and customer profiles across resource configurations. Different demand policies can change the arrival-to-order indexing and weaken the common-random-number pairing.

## Queues

```mermaid
flowchart LR
  A[Arrivals] --> Q[FCFS buffer]
  Q --> S1[Server 1]
  Q --> S2[Server 2]
  Q --> SC[Server c]
  S1 --> D[Departures]
  S2 --> D
  SC --> D
```

For observation span T, integrate Q(t) and U(t), where Q counts waiting jobs and U counts jobs holding a resource. Then:

- Lq = integral Q(t) dt / T. Ls = integral [Q(t) + U(t)] dt / T.
- Utilization = integral busy servers dt / integral staffed-or-busy servers dt.
- λ = arrivals to stage / observation hours. μ = 60 / mean observed service minutes. Throughput = stage departures / observation hours.
- Wq uses admitted service starts, excluding queue abandonments. Ws uses stage departures. Whole-order wait totals the waits of completed orders. Table service includes its full occupied period. Driver service includes return travel.

Controlled benchmark: let a = λ/μ and ρ = a/c. If ρ ≥ 1, the stationary M/M/c mean formulas are undefined. Otherwise:

- P0 = 1 / [ sum(a^k/k!, k=0…c−1) + a^c/(c!·(1−ρ)) ].
- P(wait) = P0·a^c/(c!·(1−ρ)).
- Wq = P(wait)/(cμ−λ). Ws = Wq + 1/μ. Lq = λWq. Ls = λWs.
- For c = 1 this reduces to Wq = λ/[μ(μ−λ)] and Ws = 1/(μ−λ).

These formulas apply to the isolated, stable benchmark with stationary Poisson input, exponential service, identical servers, FCFS and an unlimited buffer. Minute conversion is explicit in the application. Compare observed L with λW using a long benchmark, where boundary censoring is small. Restaurant queues have time-varying demand and nonexponential times, so these steady-state formulas do not describe them directly.

## Inventory and finance

- Available stock plus outstanding receipts is inventory position. Reserved quantities have already been removed from availability.
- For continuous review, issue Q-lots while position is at or below s. For periodic review, issue max(0, S − position) at each review.
- Mean inventory = area under physical available stock / measured time. Holding cost = unit-hour rate × stock-area hours.
- Stockout exposure = orders that encountered insufficient stock / measured arrivals. Supplier cash purchases are recorded when received.
- Fixed cost = daily fixed amount × simulated minutes / daily reference minutes. Operating cost = prorated fixed cost + variable costs.
- Net profit = revenue − operating cost. Gross profit = revenue − ingredients, prep-related costs, and fuel. Profit margin = 100 × net profit / recognized revenue, undefined at zero revenue.
- Lost sales are estimated using the requested meal price plus any delivery fee. They are tracked separately from recognized revenue and cost.

## Replication and optimization

For independent replication values xᵢ, the mean is sum(xᵢ)/n, the sample standard deviation uses denominator n−1, and the two-sided 95% interval is mean ± t(0.975,n−1)·s/√n. The implementation uses tabulated critical values through 30 degrees of freedom and an asymptotic approximation above 30. Percentiles use linear interpolation across the sorted sample. No interval is shown for n = 1.

Feasibility constraints use replication means. The balanced score in EGP-equivalent units is profit − 0.15·operating cost − 35·wait minutes − 4500·(1−service ratio) − 2500·stockout ratio. Its weights are explicit model assumptions. An exhaustive grid result ranks measured point estimates over that grid. A sampled grid only ranks tested configurations. Neither establishes a global optimum of expected restaurant performance.

## Simplex

For each meal j, xⱼ ≥ 0 and contribution cⱼ = selling price − recipe cost − direct prep cost − expected prep electricity. Maximize sum(cⱼxⱼ) under ingredient, kitchen time, cost budget and demand inequalities. Add slack to create the initial basis. The entering choice is the first negative reduced cost, and leaving uses the nonnegative minimum ratio test with a basis-index tie break. The separate feasible whole-meal plan is rounded down and checked against each nonnegative packing constraint. Integer optimality is not claimed.
