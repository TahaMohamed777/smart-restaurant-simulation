"""Accrual operating performance with a separate purchasing cash flow."""

def summarize(sim,inventory):
    costs=sim.config["costs"]
    fixed=sum(costs[k] for k in ("rent","utilities","depreciation","other_fixed"))
    fixed*=sim.now/costs["days_minutes"]
    ledger=dict(sim.money)
    revenue=sum(ledger.get(k,0) for k in ("dine_sales","delivery_sales","delivery_fees","extra_revenue"))
    holding=sum(i["holding"] for i in inventory.values())
    shortage=sum(i["shortage"] for i in inventory.values())
    wages=ledger.get("labor",0)
    direct=sum(ledger.get(k,0) for k in ("ingredients","preparation","fuel"))
    variable=direct+wages+ledger.get("other",0)+holding+shortage
    cost=fixed+variable
    return dict(revenue=revenue,fixed_cost=fixed,variable_cost=variable,total_cost=cost,
                net_profit=revenue-cost,gross_profit=revenue-direct,
                margin=100*(revenue-cost)/revenue if revenue else None,
                purchasing_cash=sum(i["purchasing"] for i in inventory.values()),
                lost_sales=ledger.get("lost_sales",0),inventory_holding=holding,
                inventory_shortage=shortage,**{k:v for k,v in ledger.items() if k!="lost_sales"})
