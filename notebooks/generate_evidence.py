"""Reproduce the submitted evaluation with the runtime model."""
import argparse
from pathlib import Path
from backend.config import DEFAULT,presets
from backend.engine import Simulation
from backend.experiments import compare,optimize,queue_validation
from backend.exports import report_pdf
from backend.simplex import plan

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf",type=Path)
    args=parser.parse_args()
    run=Simulation(DEFAULT).run()
    m=run["metrics"]
    names=("Basic Restaurant","Medium Restaurant","High Capacity","Peak Hours","Understaffed","Supplier Delay")
    library=presets()
    scenarios=compare({k:library[k] for k in names},dict(DEFAULT,replications=10))
    search=optimize(DEFAULT,dict(ranges=dict(chef=[2,4],driver=[2,5]),replications=8,limit=12,
                                 objective="balanced",constraints=dict(min_service=.65,budget=28000)))
    lp=plan(DEFAULT)
    lines=["# Reproducible experimental results","",
           "Input data are synthetic academic assumptions. Every value below comes from a new run of the application engine.",
           "", "## Demonstration operating day","",
           f"Base seed 392. The restaurant stopped accepting orders after 840 minutes and closed the simulation at minute {run['end']:.2f}.",
           "", "| Measure | Result |", "|---|---:|"]
    for title,key in [("Arrivals","arrivals"),("Completed","completed"),("Abandoned","abandoned"),("Rejected","rejected"),
                      ("Pending","pending"),("Mean waiting time, min","avg_wait"),("Mean outbound delivery, min","avg_delivery"),
                      ("Revenue, EGP","revenue"),("Cost, EGP","total_cost"),("Net profit, EGP","net_profit"),
                      ("Profit margin, %","margin")]:
        value=m[key]
        lines.append(f"| {title} | {value:,.2f} |" if isinstance(value,float) else f"| {title} | {value} |")
    lines.extend(["","## Analytical queue verification","",
                  "Seed 392, duration 90,000 minutes, warm-up 18,000 minutes. Arrival and service rates are jobs/hour.",
                  "", "| λ | μ | Servers | Theory Wq (min) | Observed Wq (min) | Observed Lq | Observed λWq |",
                  "|---:|---:|---:|---:|---:|---:|---:|"])
    for rate,service,servers in [(12,20,1),(18,12,2)]:
        r=queue_validation(rate,service,servers,392,90000)
        lines.append(f"| {rate} | {service} | {servers} | {r['theory']['Wq']:.3f} | {r['simulation']['Wq']:.3f} | "
                     f"{r['simulation']['Lq']:.3f} | {r['little_lq']:.3f} |")
    lines.extend(["","At λ = 24, μ = 12 and c = 2 the benchmark flags an unstable system and suppresses stationary means.",
                  "", "## Scenario comparison", "",
                  "Ten independent replicates per scenario, with a matched seed list across scenarios. Ranking uses mean profit.",
                  "", "| Scenario | Net profit mean (EGP) | Profit SD | Profit 95% CI (EGP) | Completed | Mean wait (min) | Stockout exposure |",
                  "|---|---:|---:|---:|---:|---:|---:|"])
    for row in scenarios:
        s=row["statistics"]
        profit=s["net_profit"]
        lo,hi=profit["ci95"]
        lines.append(f"| {row['name']} | {profit['mean']:,.2f} | {profit['sd']:,.2f} | {lo:,.2f} to {hi:,.2f} | "
                     f"{s['completed']['mean']:.1f} | {s['avg_wait']['mean']:.2f} | {s['stockout_rate']['mean']:.1%} |")
    lines.extend(["","Replication seeds: "+", ".join(map(str,scenarios[0]["seeds"]))+".",
                  "", "## Resource search and production LP", "",
                  "The balanced search evaluated the 12 combinations of 2–4 chefs and 2–5 drivers. Each used eight paired-seed replications. "
                  "The constraints were at least 65% mean completion and at most EGP 28,000 mean operating cost."])
    if search["best"]:
        b=search["best"]
        s=b["statistics"]
        lines.extend(["",f"The highest-scoring feasible combination used **{b['parameters']['chef']} chefs and "
                      f"{b['parameters']['driver']} drivers**. It had a mean net profit of EGP {s['net_profit']['mean']:,.2f}, "
                      f"a mean wait of {s['avg_wait']['mean']:.2f} minutes, and a mean completion rate of {s['service_rate']['mean']:.1%}. "
                      f"The profit 95% interval was EGP {s['net_profit']['ci95'][0]:,.2f} to {s['net_profit']['ci95'][1]:,.2f}."])
    else:
        lines.extend(["","No tested configuration met both constraints."])
    lines.extend(["",f"The separate Simplex production problem gave EGP **{lp['objective']:,.2f}** continuous contribution "
                  f"after {len(lp['iterations'])-1} pivots. Component-wise floor rounding produced a validated feasible "
                  f"plan worth EGP **{lp['whole_contribution']:,.2f}**.", "",
                  "| Meal | Continuous quantity | Feasible whole quantity |","|---|---:|---:|"])
    for name,amount,integer in zip(lp["names"],lp["solution"],lp["feasible_whole_meals"]):
        lines.append(f"| {name} | {amount:.4f} | {integer} |")
    lines.extend(["","## Interpretation","",
                  "Scenario means are sampling estimates. Waiting statistics use completed orders, so capacity choices should also be assessed "
                  "against service rate and abandonment. Confidence intervals here are marginal intervals for means. A formal comparison of "
                  "two alternatives would use confidence intervals on their paired replication differences.",
                  ""])
    target=Path(__file__).resolve().parents[1]/"docs"/"EXPERIMENT_RESULTS.md"
    target.write_text("\n".join(lines),encoding="utf-8")
    if args.pdf:
        args.pdf.write_bytes(report_pdf(run,scenarios,search))
    print(target)

if __name__=="__main__":
    main()
