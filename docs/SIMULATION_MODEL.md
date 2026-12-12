# Simulation model and assumptions

## Workflow

```mermaid
flowchart LR
  A[Arrival and menu selection] --> B[FCFS cashier queue]
  B --> C{Dine-in?}
  C -->|Yes| T[FCFS table queue and seating]
  C -->|No| I[Atomic ingredient reservation]
  T --> I
  I --> J{Recipe available?}
  J -->|Yes| K[FCFS chef queue + station]
  J -->|No| P[Wait, reject, or substitute]
  P -->|Receipt or alternative| I
  K --> R[Meal ready]
  R -->|Dine-in| W[Waiter service and dining]
  R -->|Delivery| D[Driver pickup and outbound trip]
  W --> Z[Recognize revenue and release table]
  D --> F[Recognize revenue at delivery]
  F --> G[Driver return and release]
```

The modeled boundary begins at customer arrival and includes the restaurant, the inventory supplier, and driver return. An order is one meal transaction and, for dine-in, one group. Party size determines whether the party fits a table and contributes to guest counts. A table cannot be shared by separate parties. All tables use the same capacity. Every preparation requires a chef and a cooking station at the same time. Shift reductions leave current jobs in service and affect new assignments.

Cashier, table, kitchen, waiter and driver resource queues are FCFS. The patience clock begins on arrival. It applies before food preparation and may expire during order placement. Once preparation begins the customer is committed. Oversized groups are recorded as lost. If a pre-preparation customer abandons after ingredients were reserved, the unused recipe is restored to inventory and consumption cost is reversed.

## Inventory

A recipe is checked as a single transaction. Packaging is included for delivery. If stock is insufficient, the order can reject, join the stock queue, or accept the first available alternative in menu order. A stockout counter increments at first exposure for an order, while ingredient incident counters increment for each ingredient missing at that exposure. Waitlisted orders are considered in insertion order on restocking and can be bypassed when an earlier recipe still cannot be met.

Purchasing is based on inventory position. The continuous policy groups enough fixed lots into one supplier purchase to restore position above the threshold. The periodic policy replenishes to its configured target. Safety stock is a monitoring threshold. Lead time is drawn per purchase and multiplied by the configured supplier delay factor. Ingredients have independent supplier calendars. A recipe whose requirement exceeds stock while its ingredients all remain above the reorder thresholds may wait until other consumption or a periodic review triggers purchasing.

## Event calendar and demand

Events are ordered by time, then insertion sequence. Simulation clock units are minutes. Orders are generated over the smaller of duration and opening-to-closing interval, which may cross midnight. Equal opening and closing imply 24 hours. Period endpoints are elapsed minutes. If the last demand period ends early, its conditions continue through intake closing. Piecewise Poisson mode draws new exponential gaps in each period. Renewal mode scales a selected gap distribution in each period and restarts its clock on a boundary.

With drain enabled, existing orders may continue after the selected horizon, up to the drain limit. The last delivery may return after recognizing revenue. Unresolved orders at the hard end remain pending. Shift schedule and fixed costs continue through the effective run window. Waiting means include completed orders, so report service and pending rates alongside them.

## Accounting and operating limits

Revenue is recognized once at a dine-in completion or delivery drop-off. Delivery cost in the delivery view is driver wages, fuel, and reserved or consumed delivery recipes. Total financials include the complete run. Warm-up removes pre-cutoff orders from order-based service statistics and clips observation integrals. Fixed expense is prorated over all simulated minutes. Purchase receipts are cash flow. Inventory value enters financial cost through recipe consumption. Holding and configured shortage penalties also enter accrual costs.

Default prices, recipes, salaries, service distributions and demand periods are synthetic. Spoilage, discounts, refunds, mixed table sizes, random staff/equipment failures, priority discipline and order batching on delivery routes are outside this model. Shifts can simulate a scheduled reduction in availability. The experiments support academic what-if analysis. Real-world predictive validation would require observations from a restaurant.
