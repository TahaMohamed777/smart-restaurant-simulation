from copy import deepcopy
from math import isfinite
from secrets import randbits

def tri(a,b,c):
    return dict(kind="triangular",a=a,b=b,c=c)

def stock(unit,initial,cost,reorder,quantity):
    return dict(unit=unit,initial=initial,cost=cost,reorder=reorder,quantity=quantity,
                safety=reorder/2,target=reorder+quantity,lead=tri(24,42,84),
                holding=cost*.002,shortage=cost*2)

def meal(name,price,prep,weight,recipe):
    return dict(name=name,price=price,prep=tri(.65*prep,prep,1.35*prep),
                weight=weight,recipe=recipe,direct=3,max_demand=90)

DEFAULT=dict(
    duration=840,opening="10:00",closing="00:00",drain=True,drain_limit=240,warmup=0,
    seed=392,random_seed=False,replications=5,demand_factor=1,arrival_mode="poisson",
    arrival_gap=dict(kind="exponential",a=1),
    system=dict(cashier=2,chef=3,station=4,waiter=2,driver=3,table=10),shifts=[],
    periods=[dict(name=n,end=e,rate=r,traffic=t) for n,e,r,t in [
        ("Morning",120,8,1),("Lunch",300,25,1.2),("Afternoon",480,12,1),
        ("Dinner",720,35,1.4),("Closing",840,6,1)]],
    delivery_share=.43,cashier_time=tri(.5,1.1,2.3),patience=tri(9,26,63),
    waiter_time=tri(1,2,3.5),party=dict(kind="discrete",values=[1,2,3,4,5,6],weights=[20,32,19,18,7,4]),
    table_capacity=6,dining_time=tri(18,33,55),delivery_distance=tri(1,3,8),
    delivery_time=tri(2,3,4.5),driver_pickup=tri(.5,1,2),driver_return_factor=.8,
    late_minutes=68,supplier_delay=1,stock_policy="continuous",review_every=60,
    stock_response="alternative",delivery_packaging="Packaging",
    costs=dict(rent=540,utilities=150,depreciation=90,other_fixed=65,cashier=32,chef=51,
               waiter=30,driver=37,station=2,table=0,fuel_per_km=4,delivery_fee=24,
               extra_revenue=0,electricity_per_prep_min=.26,overtime_multiplier=1.5,
               other_per_order=1.5,days_minutes=840),
    ingredients={
        "Meat":stock("g",6000,.22,2400,4500),"Chicken":stock("g",6500,.13,2500,4500),
        "Bread":stock("pc",55,4,18,55),"Cheese":stock("pc",70,6,20,50),
        "Vegetables":stock("g",9000,.027,3000,8000),"Pasta":stock("g",6000,.04,1700,4000),
        "Flour":stock("g",9000,.031,3000,7000),"Sauce":stock("g",6000,.055,1600,4500),
        "Packaging":stock("pc",65,5,20,55)},
    menu=[
        meal("Burger",150,8,24,{"Meat":150,"Bread":1,"Cheese":1,"Vegetables":50,"Sauce":20}),
        meal("Pizza",220,15,19,{"Flour":275,"Cheese":2,"Sauce":95,"Vegetables":65}),
        meal("Chicken Meal",180,12,21,{"Chicken":220,"Vegetables":130,"Sauce":45}),
        meal("Pasta",130,10,15,{"Pasta":160,"Cheese":1,"Sauce":80}),
        meal("Sandwich",90,5,13,{"Bread":1,"Chicken":90,"Vegetables":35,"Sauce":20}),
        meal("Salad",70,4,8,{"Vegetables":170,"Cheese":1,"Sauce":20})])

def presets():
    out={}
    for name,chefs,drivers,factor,delay in [
        ("Basic Restaurant",1,1,1,1),("Medium Restaurant",3,3,1,1),
        ("High Capacity",5,5,1,1),("Peak Hours",3,3,1.45,1),
        ("Understaffed",1,1,1.45,1),("Supplier Delay",3,3,1,2.8),
        ("Weekend",3,3,1.25,1),("Ramadan",3,3,1,1),
        ("Public Holiday",3,3,1.33,1.25),("Promotion",3,3,1.55,1),("Demand Surge",3,3,1.9,1)]:
        c=deepcopy(DEFAULT)
        c["system"].update(chef=chefs,driver=drivers)
        c.update(demand_factor=factor,supplier_delay=delay)
        if name=="Ramadan":
            for p,r in zip(c["periods"],[2,4,7,53,22]):
                p["rate"]=r
        out[name]=c
    return out

def number(x,name,lo=0,hi=1e9,integer=False):
    if type(x) not in (int,float) or not isfinite(x) or not lo<=x<=hi or (integer and x!=int(x)):
        raise ValueError(f"{name} must be {'a whole number' if integer else 'a number'} in [{lo}, {hi}].")
    return int(x) if integer else x

def clock(x):
    if not isinstance(x,str) or len(x)!=5 or x[2]!=":":
        raise ValueError("Use HH:MM for operating hours.")
    h,m=map(int,x.split(":"))
    return 60*number(h,"hour",0,23,True)+number(m,"minute",0,59,True)

def distribution(d,name):
    k=d["kind"]
    if k=="discrete":
        values,weights=d["values"],d["weights"]
        if not 0<len(values)==len(weights)<=100 or not sum(number(w,name) for w in weights):
            raise ValueError(f"Invalid discrete distribution for {name}.")
        for x in values:
            number(x,name)
        return
    if k not in ("fixed","exponential","normal","uniform","triangular","poisson"):
        raise ValueError(f"Unknown distribution for {name}.")
    a=number(d["a"],name,.0001 if k=="exponential" else 0,1000 if k=="poisson" else 10000)
    if k in ("normal","uniform","triangular"):
        b=number(d["b"],name,0 if k=="normal" else a,10000)
        if k=="triangular":
            number(d["c"],name,b,10000)

def checked(raw):
    if not isinstance(raw,dict):
        raise ValueError("Configuration must be a JSON object.")
    c=deepcopy(DEFAULT)
    c.update(deepcopy(raw))
    for k,lo,hi in [("duration",1,7200),("drain_limit",0,1440),("warmup",0,7199),
                     ("seed",0,2**32-1),("replications",1,60),("table_capacity",1,30)]:
        c[k]=number(c[k],k,lo,hi,True)
    if c["warmup"]>=c["duration"]:
        raise ValueError("Warm-up must precede the end of the run.")
    for k in ("drain","random_seed"):
        if type(c[k]) is not bool:
            raise ValueError(f"{k} must be true or false.")
    for k in ("opening","closing"):
        clock(c[k])
    for k in DEFAULT["system"]:
        c["system"][k]=number(c["system"][k],k,0,40,True)
    if set(c["system"])!=set(DEFAULT["system"]):
        raise ValueError("Unknown resource pool.")
    for k,lo,hi in [("demand_factor",0,8),("delivery_share",0,1),("supplier_delay",.05,30),
                    ("review_every",1,7200),("driver_return_factor",0,10),("late_minutes",0,7200)]:
        number(c[k],k,lo,hi)
    for k,allowed in [("arrival_mode",("poisson","renewal")),("stock_policy",("continuous","periodic")),
                      ("stock_response",("reject","wait","alternative"))]:
        if c[k] not in allowed:
            raise ValueError(f"Invalid {k}.")
    for k in ("arrival_gap","cashier_time","patience","waiter_time","party","dining_time",
              "delivery_distance","delivery_time","driver_pickup"):
        distribution(c[k],k)
    from .probability import expected
    if expected(c["arrival_gap"])<=0:
        raise ValueError("Arrival-gap mean must be strictly positive.")
    for k in DEFAULT["costs"]:
        number(c["costs"][k],k,1 if k=="days_minutes" else 0)
    last=0
    if not 1<=len(c["periods"])<=32:
        raise ValueError("Use 1–32 demand periods.")
    for p in c["periods"]:
        last=number(p["end"],"period end",last+.01,7200)
        number(p["rate"],"orders per hour",0,300)
        number(p["traffic"],"traffic multiplier",.01,10)
    if not isinstance(c["ingredients"],dict) or not 1<=len(c["ingredients"])<=35:
        raise ValueError("Use 1–35 ingredients.")
    for name,i in c["ingredients"].items():
        for k in ("initial","cost","reorder","quantity","safety","target","holding","shortage"):
            number(i[k],f"{name} {k}",.0001 if k=="quantity" else 0)
        distribution(i["lead"],name+" lead")
    if c["delivery_packaging"] and c["delivery_packaging"] not in c["ingredients"]:
        raise ValueError("Delivery packaging must name an ingredient or be empty.")
    if not 1<=len(c["menu"])<=25:
        raise ValueError("Use 1–25 meals.")
    names=[m["name"] for m in c["menu"]]
    if len(set(names))!=len(names) or any(not isinstance(n,str) or not n.strip() for n in names):
        raise ValueError("Meal names must be distinct and non-empty.")
    for m in c["menu"]:
        distribution(m["prep"],m["name"])
        for k in ("price","direct","weight","max_demand"):
            number(m[k],m["name"]+" "+k)
        for k,v in m["recipe"].items():
            if k not in c["ingredients"]:
                raise ValueError(f"Unknown ingredient {k}.")
            number(v,k)
    if not sum(m["weight"] for m in c["menu"]):
        raise ValueError("At least one meal needs a positive demand weight.")
    if len(c["shifts"])>100:
        raise ValueError("Use at most 100 shift changes.")
    for s in c["shifts"]:
        number(s["at"],"shift minute",0,7200)
        number(s["count"],"active resources",0,c["system"][s["resource"]],True)
    if c["random_seed"]:
        c.update(seed=randbits(32),random_seed=False)
    return c
