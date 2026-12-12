"""Replication summary, bounded search, and controlled M/M/c validation."""
from copy import deepcopy
from itertools import count
from math import prod,sqrt
from statistics import mean,median,stdev,quantiles
from .config import checked,number
from .engine import Simulation
from .probability import stream
from .queueing import Pool,mmc
from heapq import heappop,heappush

T95=(0,12.706,4.303,3.182,2.776,2.571,2.447,2.365,2.306,2.262,2.228,
     2.201,2.179,2.160,2.145,2.131,2.120,2.110,2.101,2.093,2.086,2.080,
     2.074,2.069,2.064,2.060,2.056,2.052,2.048,2.045,2.042)

def describe(xs):
    n=len(xs)
    if not n:
        return dict(n=0,mean=None,median=None,sd=None,min=None,max=None,p05=None,p95=None,ci95=None)
    center=mean(xs)
    low,high=(xs[0],xs[0]) if n==1 else (quantiles(xs,n=20,method="inclusive")[0],
                                           quantiles(xs,n=20,method="inclusive")[-1])
    sd=stdev(xs) if n>1 else None
    df=n-1
    critical=T95[df] if df<=30 else 1.959964+2.3723/df+2.8225/(df*df)
    perimeter=critical*sd/sqrt(n) if sd is not None else None
    return dict(n=n,mean=center,median=median(xs),sd=sd,min=min(xs),max=max(xs),
                p05=low,p95=high,ci95=[center-perimeter,center+perimeter] if perimeter is not None else None)

METRICS=("net_profit","avg_wait","avg_delivery","delivery_total","service_rate","stockout_rate",
         "total_cost","revenue","completed","lost","arrivals","pending")

def seed_list(seed,n):
    return [stream(seed,"replication",i).randrange(2**32) for i in range(n)]

def experiments(config,seeds=None):
    c=checked(config)
    seeds=seeds or seed_list(c["seed"],c["replications"])
    rows=[]
    for seed in seeds:
        r=Simulation(dict(c,seed=seed),trace=False).run()
        rows.append({k:r["metrics"][k] for k in METRICS}
                    | {"Lq":sum(q["Lq"] for k,q in r["queues"].items() if k!="station"),
                       "chef_utilization":r["queues"]["chef"]["utilization"],
                       "driver_utilization":r["queues"]["driver"]["utilization"],"seed":seed})
    return dict(seeds=seeds,runs=rows,statistics={k:describe([r[k] for r in rows]) for k in rows[0] if k!="seed"})

def compare(items,config,objective="profit"):
    if not 1<=len(items)<=12:
        raise ValueError("Select between 1 and 12 scenarios.")
    c=checked(config)
    seeds=seed_list(c["seed"],c["replications"])
    out=[dict(name=name,**experiments(scenario,seeds)) for name,scenario in items.items()]
    out.sort(key=lambda r: score(r["statistics"],objective),reverse=True)
    return out

def score(statistics,objective):
    point={k:v["mean"] for k,v in statistics.items()}
    service=point["service_rate"]
    if objective=="waiting":
        return -point["avg_wait"] if point["completed"] else -1e12
    if objective=="balanced":
        return (point["net_profit"]-.15*point["total_cost"]-35*point["avg_wait"]
                -4500*(1-service)-2500*point["stockout_rate"])
    if objective=="profit":
        return point["net_profit"]
    raise ValueError("Unknown objective.")

def optimize(config,request):
    c=checked(config)
    ranges=request.get("ranges",{})
    fields=list(ranges)
    axes=[]
    for k,bounds in ranges.items():
        if k in c["system"]:
            lo,hi=(number(x,k,0,40,True) for x in bounds)
            values=list(range(lo,hi+1))
        elif k in ("initial","reorder","quantity"):
            lo,hi=(number(x,k,.05,10) for x in bounds)
            values=list(dict.fromkeys(round(lo+(hi-lo)*i/4,8) for i in range(5)))
        elif k=="shift":
            lo,hi=(number(x,"Dinner chefs",0,40,True) for x in bounds)
            values=list(range(lo,hi+1))
        else:
            raise ValueError(f"Unknown optimization dimension {k}.")
        if lo>hi:
            raise ValueError(f"Minimum exceeds maximum for {k}.")
        axes.append(values)
    population=prod(map(len,axes))
    cap=number(request.get("limit",24),"Candidate limit",1,120,True)
    n=number(request.get("replications",c["replications"]),"Replications",2,30,True)
    if cap*n>720:
        raise ValueError("Use at most 720 candidate replications in one search.")
    seeds=seed_list(c["seed"],n)
    if population<=cap:
        indices=range(population)
    else:
        rng=stream(c["seed"],"optimization grid")
        indices=sorted(rng.sample(range(population),cap))
    objective=request.get("objective","profit")
    constraints=request.get("constraints",{})
    bounds={"budget":("total_cost",1),"wait":("avg_wait",1),"delivery":("delivery_total",1),
            "min_service":("service_rate",-1),"stockouts":("stockout_rate",1)}
    for key,value in constraints.items():
        if key not in bounds and key not in ("employees","tables"):
            raise ValueError(f"Unknown constraint {key}.")
        number(value,key,0,1 if key in ("min_service","stockouts") else 1e9)
    rows=[]
    skipped=0
    for index in indices:
        values={}
        for k,axis in reversed(list(zip(fields,axes))):
            index,offset=divmod(index,len(axis))
            values[k]=axis[offset]
        candidate=deepcopy(c)
        for k,value in values.items():
            if k in c["system"]:
                candidate["system"][k]=value
            elif k!="shift":
                for ingredient in candidate["ingredients"].values():
                    ingredient[k]*=value
        for shift in candidate["shifts"]:
            shift["count"]=min(shift["count"],candidate["system"][shift["resource"]])
        if "shift" in values:
            if values["shift"]>candidate["system"]["chef"]:
                skipped+=1
                continue
            start=next((c["periods"][i-1]["end"] if i else 0 for i,p in enumerate(c["periods"])
                        if p["name"].casefold()=="dinner"),c["duration"]*4/7)
            candidate["shifts"].append(dict(at=start,resource="chef",count=values["shift"]))
        capacity=candidate["system"]
        if (sum(capacity[k] for k in ("cashier","chef","waiter","driver"))>constraints.get("employees",1e9)
                or capacity["table"]>constraints.get("tables",1e9)):
            skipped+=1
            continue
        statistics=experiments(candidate,seeds)["statistics"]
        mean_values={k:v["mean"] for k,v in statistics.items()}
        failures=[k for k,(metric,direction) in bounds.items() if k in constraints
                  and direction*(mean_values[metric]-constraints[k])>0]
        if objective=="waiting" and not mean_values["completed"]:
            failures.append("No completed orders to measure waits")
        rows.append(dict(parameters=values,config=candidate,statistics=statistics,
                         feasible=not failures,failures=failures,score=score(statistics,objective),
                         employees=sum(capacity[k] for k in ("cashier","chef","waiter","driver"))))
    rows.sort(key=lambda r:(r["feasible"],r["score"]),reverse=True)
    best=next((row for row in rows if row["feasible"]),None)
    return dict(seeds=seeds,objective=objective,population=population,selected=len(indices),
                skipped=skipped,exhaustive=population<=cap,candidates=rows,best=best,
                reason=("Highest objective score among feasible configurations evaluated."
                        if best else "No evaluated configuration satisfied all constraints."))

def queue_validation(rate,service,c,seed,duration=30000):
    rate=number(rate,"arrival rate",0,1200)
    service=number(service,"service rate",.001,1200)
    c=number(c,"servers",1,40,True)
    duration=number(duration,"validation minutes",100,120000)
    seed=number(seed,"seed",0,2**32-1,True)
    theory=mmc(rate,service,c)
    if not theory["stable"]:
        return dict(theory=theory,simulation=None)
    if rate*duration/60>500000:
        raise ValueError("Reduce validation duration or rate.")
    pool=Pool("benchmark",c,duration*.2)
    rng=stream(seed,"benchmark-arrivals")
    server_rng=stream(seed,"benchmark-service")
    events=[]
    order_ids=count(1)
    seq=count()
    now=0
    def start(unit):
        heappush(events,(now+server_rng.expovariate(service/60),next(seq),unit))
    arrival=rng.expovariate(rate/60) if rate else float("inf")
    while min(arrival,events[0][0] if events else float("inf"))<=duration:
        if not events or arrival<=events[0][0]:
            now=arrival
            pool.add(now,next(order_ids),start)
            arrival+=rng.expovariate(rate/60)
        else:
            now,_,unit=heappop(events)
            pool.release(now,unit)
        pool.dispatch(now)
    observed=pool.metrics(duration)
    return dict(theory=theory,simulation=observed,warmup=duration*.2,
                little_lq=observed["arrival_rate"]*observed["Wq"]/60,
                little_ls=observed["arrival_rate"]*observed["Ws"]/60)
